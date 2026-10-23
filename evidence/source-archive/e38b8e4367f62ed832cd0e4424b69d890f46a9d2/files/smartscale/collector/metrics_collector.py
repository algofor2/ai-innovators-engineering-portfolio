"""
collector/metrics_collector.py — SmartScale Metrics Collector

Takes a measurement every COLLECT_INTERVAL_SECONDS using psutil.
Measurements are accumulated in an in-memory buffer; when BUFFER_FLUSH_COUNT
is reached, average/max values are calculated and written to the DB,
and the anomaly flag is updated.
"""

import json
import logging
import time
from collections import deque
from threading import Event, Thread
from typing import Dict, List, Optional

import psutil

import config
from database import db_manager
from collector.noise_filter import check_thresholds, get_action_required

logger = logging.getLogger(__name__)

# Status history (for debounce): list of strings ('high', 'low', 'normal')
_status_history: deque = deque(maxlen=50)
# Historical metric data (for anomaly detection and analysis)
_cpu_history: deque = deque(maxlen=1440)  # Last 24 hours (minute-based)
_ram_history: deque = deque(maxlen=1440)
_anomaly_flag_history: deque = deque(maxlen=1440)
# Previous disk I/O counters (for rate calculation)
_prev_disk_io = None
_prev_net_io = None
_prev_sample_time = None


def _collect_single_sample() -> Dict:
    """
    Takes a single instantaneous system metric sample.

    CPU measurement uses non-blocking (interval=None); therefore
    it may return 0.0 on the first call — this is expected behavior.

    Returns:
        dict: An instantaneous measurement containing keys
              cpu, ram, disk_read_mb, disk_write_mb, net_sent_mb, net_recv_mb,
              top_processes.
    """
    cpu = psutil.cpu_percent(interval=None)
    ram = psutil.virtual_memory().percent

    # Disk I/O (MB/s) — calculate rate by diff with previous sample
    global _prev_disk_io, _prev_net_io, _prev_sample_time
    now = time.time()

    disk = psutil.disk_io_counters()
    net = psutil.net_io_counters()

    if _prev_disk_io is not None and _prev_sample_time is not None:
        elapsed = now - _prev_sample_time
        if elapsed > 0:
            disk_read_delta = (disk.read_bytes - _prev_disk_io.read_bytes) / (1024 ** 2)
            disk_write_delta = (disk.write_bytes - _prev_disk_io.write_bytes) / (1024 ** 2)
            disk_mb = (disk_read_delta + disk_write_delta) / elapsed

            net_sent_delta = (net.bytes_sent - _prev_net_io.bytes_sent) / (1024 ** 2)
            net_recv_delta = (net.bytes_recv - _prev_net_io.bytes_recv) / (1024 ** 2)
            net_mb = (net_sent_delta + net_recv_delta) / elapsed
        else:
            disk_mb = 0.0
            net_mb = 0.0
    else:
        # First sample — rate cannot be calculated
        disk_mb = 0.0
        net_mb = 0.0

    # Store current counters
    _prev_disk_io = disk
    _prev_net_io = net
    _prev_sample_time = now

    # Top 3 processes (by CPU)
    top_procs = []
    try:
        procs = sorted(
            psutil.process_iter(["name", "cpu_percent", "memory_percent"]),
            key=lambda p: p.info.get("cpu_percent") or 0,
            reverse=True,
        )[:3]
        top_procs = [
            {
                "name": p.info.get("name", "?"),
                "cpu": round(p.info.get("cpu_percent") or 0, 1),
                "mem": round(p.info.get("memory_percent") or 0, 1),
            }
            for p in procs
        ]
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        pass

    return {
        "cpu": cpu,
        "ram": ram,
        "disk_mb": disk_mb,
        "net_mb": net_mb,
        "top_processes": top_procs,
    }


def _flush_buffer(buffer: List[Dict]) -> Optional[Dict]:
    """
    Summarizes the samples in the buffer, writes to DB, and checks for anomalies.

    Args:
        buffer: List of dicts returned by _collect_single_sample().

    Returns:
        Generated summary dict (logged for CPU/RAM anomalies) or None.
    """
    if not buffer:
        return None

    cpu_vals = [s["cpu"] for s in buffer]
    ram_vals = [s["ram"] for s in buffer]
    disk_vals = [s["disk_mb"] for s in buffer]
    net_vals = [s["net_mb"] for s in buffer]

    cpu_avg = sum(cpu_vals) / len(cpu_vals)
    cpu_max = max(cpu_vals)
    ram_avg = sum(ram_vals) / len(ram_vals)
    ram_max = max(ram_vals)
    disk_io = sum(disk_vals) / len(disk_vals)
    net_io = sum(net_vals) / len(net_vals)
    top_process = buffer[-1]["top_processes"]  # Use top processes from the last sample

    # Write to DB
    db_manager.insert_raw_metric(
        cpu_avg=round(cpu_avg, 2),
        cpu_max=round(cpu_max, 2),
        ram_avg=round(ram_avg, 2),
        ram_max=round(ram_max, 2),
        disk_io=round(disk_io, 4),
        net_io=round(net_io, 4),
        top_process=top_process,
    )

    # Threshold check
    current_status = check_thresholds(cpu_avg, ram_avg)
    _status_history.append(current_status)
    action_required = get_action_required(list(_status_history))

    # Add to historical data (for anomaly detection)
    _cpu_history.append(cpu_avg)
    _ram_history.append(ram_avg)
    is_anomaly = current_status in ("high", "low")
    _anomaly_flag_history.append(is_anomaly)

    # Real anomaly detection: anomaly in the last 3 consecutive measurements
    recent_flags = list(_anomaly_flag_history)[-3:] if len(_anomaly_flag_history) >= 3 else list(_anomaly_flag_history)
    is_real_anomaly = len(recent_flags) >= 3 and all(recent_flags)

    summary = {
        "cpu_avg": cpu_avg,
        "cpu_max": cpu_max,
        "ram_avg": ram_avg,
        "ram_max": ram_max,
        "disk_io": disk_io,
        "net_io": net_io,
        "top_processes": top_process,
        "status": current_status,
        "action_required": action_required,
        "is_anomaly": is_anomaly,
        "is_real_anomaly": is_real_anomaly,
    }

    logger.info(
        "Flush: cpu_avg=%.1f%% ram_avg=%.1f%% status=%s action_required=%s",
        cpu_avg, ram_avg, current_status, action_required,
    )
    return summary


class MetricsCollector:
    """
    Thread-based class that collects metrics in the background.

    Usage:
        collector = MetricsCollector(on_flush=callback_fn)
        collector.start()
        ...
        collector.stop()

    The on_flush callback is called on every flush period
    and receives the summary dict as a parameter.
    """

    def __init__(self, on_flush=None):
        """
        Args:
            on_flush: Optional callback to call after each flush cycle.
                      Signature: on_flush(summary: dict) -> None
        """
        self._on_flush = on_flush
        self._stop_event = Event()
        self._thread: Optional[Thread] = None

    def start(self) -> None:
        """Starts the metric collection thread."""
        if self._thread and self._thread.is_alive():
            logger.warning("MetricsCollector is already running.")
            return
        self._stop_event.clear()
        self._thread = Thread(target=self._run, name="MetricsCollector", daemon=True)
        self._thread.start()
        logger.info(
            "MetricsCollector started (interval=%ds, flush_at=%d)",
            config.COLLECT_INTERVAL_SECONDS,
            config.BUFFER_FLUSH_COUNT,
        )

    def stop(self) -> None:
        """Stops the metric collection thread and waits for it to finish."""
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=10)
        logger.info("MetricsCollector stopped.")

    def _run(self) -> None:
        """Main collection loop; runs inside a thread."""
        buffer: List[Dict] = []

        # Warm up the first CPU measurement (psutil returns 0 on first call)
        psutil.cpu_percent(interval=1)

        while not self._stop_event.is_set():
            try:
                sample = _collect_single_sample()
                buffer.append(sample)

                if len(buffer) >= config.BUFFER_FLUSH_COUNT:
                    summary = _flush_buffer(buffer)
                    buffer = []
                    if summary and self._on_flush:
                        try:
                            self._on_flush(summary)
                        except Exception as cb_exc:
                            logger.error("on_flush callback error: %s", cb_exc, exc_info=True)

            except Exception as exc:
                logger.error("Metric collection error: %s", exc, exc_info=True)

            # Wait until the next sampling time
            self._stop_event.wait(timeout=config.COLLECT_INTERVAL_SECONDS)

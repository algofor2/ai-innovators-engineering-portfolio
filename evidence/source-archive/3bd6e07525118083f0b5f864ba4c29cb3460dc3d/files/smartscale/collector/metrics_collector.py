"""
collector/metrics_collector.py — SmartScale Metrik Toplayıcı

psutil ile her COLLECT_INTERVAL_SECONDS saniyede bir ölçüm alır.
Ölçümler bellekteki bir buffer'da biriktirilir; BUFFER_FLUSH_COUNT
ölçüme ulaşıldığında ortalama/max değerler hesaplanıp DB'ye yazılır
ve anomali bayrağı güncellenir.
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
from collector.noise_filter import is_anomaly, is_real_anomaly, moving_average

logger = logging.getLogger(__name__)

# Anomali geçmişi (debounce için): bool listesi (her flush periyoduna bir değer)
_anomaly_flag_history: deque = deque(maxlen=50)
# CPU tarihsel ortalamaları (z-score referansı için)
_cpu_history: deque = deque(maxlen=200)
# RAM tarihsel ortalamaları
_ram_history: deque = deque(maxlen=200)
# Önceki disk I/O sayaçları (rate hesaplama için)
_prev_disk_io = None
_prev_net_io = None
_prev_sample_time = None


def _collect_single_sample() -> Dict:
    """
    Tek bir anlık sistem metriği örneği alır.

    CPU ölçümü non-blocking (interval=None) kullanır; bu nedenle ilk çağrıda
    0.0 dönebilir — bu beklenen davranıştır.

    Returns:
        dict: cpu, ram, disk_read_mb, disk_write_mb, net_sent_mb, net_recv_mb,
              top_processes anahtarlarını içeren anlık ölçüm.
    """
    cpu = psutil.cpu_percent(interval=None)
    ram = psutil.virtual_memory().percent

    # Disk I/O (MB/s) — rate hesaplamak için önceki örnekle fark al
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
        # İlk örnekleme — rate hesaplanamaz
        disk_mb = 0.0
        net_mb = 0.0

    # Mevcut sayaçları kaydet
    _prev_disk_io = disk
    _prev_net_io = net
    _prev_sample_time = now

    # En yoğun 3 process (CPU'ya göre)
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
    Buffer'daki örnekleri özetler, DB'ye yazar ve anomali kontrolü yapar.

    Args:
        buffer: _collect_single_sample() döndürdüğü dict'lerin listesi.

    Returns:
        Oluşturulan özet dict (CPU/RAM anomalisi için log'lanır) veya None.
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
    top_process = buffer[-1]["top_processes"]  # Son örnekteki top process'leri kullan

    # DB'ye yaz
    db_manager.insert_raw_metric(
        cpu_avg=round(cpu_avg, 2),
        cpu_max=round(cpu_max, 2),
        ram_avg=round(ram_avg, 2),
        ram_max=round(ram_max, 2),
        disk_io=round(disk_io, 4),
        net_io=round(net_io, 4),
        top_process=top_process,
    )

    # Tarihsel listeye ekle (moving average & z-score için)
    _cpu_history.append(cpu_avg)
    _ram_history.append(ram_avg)

    # Anomali tespiti
    cpu_is_anomaly = is_anomaly(cpu_avg, list(_cpu_history)[:-1])  # Kendi değerini dışarda tut
    ram_is_anomaly = is_anomaly(ram_avg, list(_ram_history)[:-1])
    either_anomaly = cpu_is_anomaly or ram_is_anomaly

    _anomaly_flag_history.append(either_anomaly)

    summary = {
        "cpu_avg": cpu_avg,
        "cpu_max": cpu_max,
        "ram_avg": ram_avg,
        "ram_max": ram_max,
        "disk_io": disk_io,
        "net_io": net_io,
        "top_processes": top_process,
        "is_anomaly": either_anomaly,
        "is_real_anomaly": is_real_anomaly(_anomaly_flag_history),
    }

    logger.info(
        "Flush: cpu_avg=%.1f%% ram_avg=%.1f%% anomaly=%s real=%s",
        cpu_avg, ram_avg, either_anomaly, summary["is_real_anomaly"],
    )
    return summary


class MetricsCollector:
    """
    Arka planda metrik toplayan thread tabanlı sınıf.

    Kullanım:
        collector = MetricsCollector(on_flush=callback_fn)
        collector.start()
        ...
        collector.stop()

    on_flush callback'i her flush periyodunda çağrılır ve
    özet dict'i parametre olarak alır.
    """

    def __init__(self, on_flush=None):
        """
        Args:
            on_flush: Her flush döngüsünden sonra çağrılacak opsiyonel callback.
                      İmza: on_flush(summary: dict) -> None
        """
        self._on_flush = on_flush
        self._stop_event = Event()
        self._thread: Optional[Thread] = None

    def start(self) -> None:
        """Metrik toplama thread'ini başlatır."""
        if self._thread and self._thread.is_alive():
            logger.warning("MetricsCollector zaten çalışıyor.")
            return
        self._stop_event.clear()
        self._thread = Thread(target=self._run, name="MetricsCollector", daemon=True)
        self._thread.start()
        logger.info(
            "MetricsCollector başlatıldı (interval=%ds, flush_at=%d)",
            config.COLLECT_INTERVAL_SECONDS,
            config.BUFFER_FLUSH_COUNT,
        )

    def stop(self) -> None:
        """Metrik toplama thread'ini durdurur ve bitmesini bekler."""
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=10)
        logger.info("MetricsCollector durduruldu.")

    def _run(self) -> None:
        """Ana toplama döngüsü; thread içinde çalışır."""
        buffer: List[Dict] = []

        # İlk CPU ölçümünü ısındırma amaçlı at (psutil ilk çağrıda 0 döner)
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
                            logger.error("on_flush callback hatası: %s", cb_exc, exc_info=True)

            except Exception as exc:
                logger.error("Metrik toplama hatası: %s", exc, exc_info=True)

            # Bir sonraki örnekleme zamanına kadar bekle
            self._stop_event.wait(timeout=config.COLLECT_INTERVAL_SECONDS)

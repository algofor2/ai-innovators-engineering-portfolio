"""
database/db_manager.py — SmartScale Database Manager

Manages the SQLite connection; applies the schema and provides
consistent insert/query functions for all modules.
"""

import json
import logging
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Generator, List, Optional

import config

logger = logging.getLogger(__name__)

# Path to schema file
_SCHEMA_PATH = Path(__file__).parent / "schema.sql"

# -- Connection Pool ---------------------------------------------------------------
# Thread-local SQLite connections: each thread holds its own connection.
_pool_lock = threading.Lock()
_thread_local = threading.local()


def _get_pooled_conn() -> sqlite3.Connection:
    """
    Returns a thread-safe SQLite connection.

    Each thread holds its own connection; this avoids the
    check_same_thread issue and provides serialized access via locks.

    Returns:
        sqlite3.Connection object.
    """
    conn = getattr(_thread_local, "conn", None)
    if conn is None:
        conn = sqlite3.connect(config.DB_PATH)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        _thread_local.conn = conn
        logger.info("SQLite thread connection created: %s", config.DB_PATH)
    return conn


@contextmanager
def _get_conn() -> Generator[sqlite3.Connection, None, None]:
    """
    Context manager that provides a thread-safe SQLite connection.

    Uses the connection pool to avoid the overhead of opening
    a new connection for every operation.

    Yields:
        sqlite3.Connection: Open database connection.
    """
    conn = _get_pooled_conn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def init_db() -> None:
    """
    Initializes the database: runs all CREATE TABLE and
    CREATE INDEX statements in schema.sql. Does not touch existing tables.
    Automatically adds the default Master Node server.
    """
    try:
        schema_sql = _SCHEMA_PATH.read_text(encoding="utf-8")
        with _get_conn() as conn:
            conn.executescript(schema_sql)
            # Add Master Node server if it doesn't exist
            server = conn.execute("SELECT id FROM servers WHERE id = 1").fetchone()
            if not server:
                conn.execute(
                    "INSERT INTO servers (id, server_key, name, provider, ip_address, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (1, "master-local-key", "Master Node (Local)", "local", "127.0.0.1", int(time.time()))
                )
        logger.info("Database initialized successfully: %s", config.DB_PATH)
    except Exception as exc:
        logger.error("Database initialization error: %s", exc, exc_info=True)
        raise


# -- Servers (servers) ---------------------------------------------------------------

def register_server(name: str, server_key: str, provider: str = "digitalocean", ip_address: Optional[str] = None) -> int:
    """
    Registers a new server in the system. If a server with this key already exists, returns its ID.
    """
    try:
        with _get_conn() as conn:
            existing = conn.execute("SELECT id FROM servers WHERE server_key = ?", (server_key,)).fetchone()
            if existing:
                return existing["id"]
            cursor = conn.execute(
                "INSERT INTO servers (server_key, name, provider, ip_address, created_at) VALUES (?, ?, ?, ?, ?)",
                (server_key, name, provider, ip_address or "127.0.0.1", int(time.time()))
            )
            return cursor.lastrowid
    except Exception as exc:
        logger.error("register_server error: %s", exc, exc_info=True)
        return 1

def get_all_servers() -> List[sqlite3.Row]:
    """Returns the list of all active and inactive servers."""
    try:
        with _get_conn() as conn:
            return conn.execute("SELECT * FROM servers ORDER BY id ASC").fetchall()
    except Exception as exc:
        logger.error("get_all_servers error: %s", exc, exc_info=True)
        return []

def get_server_by_id(server_id: int) -> Optional[sqlite3.Row]:
    """Returns server information by ID."""
    try:
        with _get_conn() as conn:
            return conn.execute("SELECT * FROM servers WHERE id = ?", (server_id,)).fetchone()
    except Exception as exc:
        logger.error("get_server_by_id error: %s", exc, exc_info=True)
        return None


# -- raw_metrics ----------------------------------------------------------------------

def insert_raw_metric(
    cpu_avg: float,
    cpu_max: float,
    ram_avg: float,
    ram_max: float,
    disk_io: float,
    net_io: float,
    top_process: list,
    timestamp: Optional[int] = None,
    server_id: int = 1,
) -> None:
    """
    Adds a one-minute raw metric summary to the raw_metrics table.
    """
    ts = timestamp if timestamp is not None else int(time.time())
    top_json = json.dumps(top_process, ensure_ascii=False)
    try:
        with _get_conn() as conn:
            conn.execute(
                """
                INSERT INTO raw_metrics
                    (server_id, timestamp, cpu_avg, cpu_max, ram_avg, ram_max, disk_io, net_io, top_process)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (server_id, ts, cpu_avg, cpu_max, ram_avg, ram_max, disk_io, net_io, top_json),
            )
        logger.debug("raw_metric inserted: server_id=%d, cpu_avg=%.1f%%, ram_avg=%.1f%%", server_id, cpu_avg, ram_avg)
    except Exception as exc:
        logger.error("raw_metric insert error: %s", exc, exc_info=True)


def get_raw_metrics(since_ts: int = 0, until_ts: Optional[int] = None, server_id: Optional[int] = None) -> List[sqlite3.Row]:
    """
    Returns raw metrics within the specified time range. Optional server_id filter can be applied.
    """
    until = until_ts or int(time.time())
    try:
        with _get_conn() as conn:
            if server_id is not None:
                rows = conn.execute(
                    "SELECT * FROM raw_metrics WHERE server_id = ? AND timestamp >= ? AND timestamp <= ? ORDER BY timestamp",
                    (server_id, since_ts, until),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM raw_metrics WHERE timestamp >= ? AND timestamp <= ? ORDER BY timestamp",
                    (since_ts, until),
                ).fetchall()
        return rows
    except Exception as exc:
        logger.error("get_raw_metrics error: %s", exc, exc_info=True)
        return []


def delete_raw_metrics_before(ts: int) -> int:
    """
    Deletes raw metrics older than the specified timestamp.
    """
    try:
        with _get_conn() as conn:
            cursor = conn.execute("DELETE FROM raw_metrics WHERE timestamp < ?", (ts,))
            count = cursor.rowcount
        logger.info("Deleted %d old records from raw_metrics.", count)
        return count
    except Exception as exc:
        logger.error("delete_raw_metrics_before error: %s", exc, exc_info=True)
        return 0


# -- hourly_summary ---------------------------------------------------------------------

def insert_hourly_summary(
    hour_start: int,
    cpu_avg: float,
    cpu_p95: float,
    cpu_max: float,
    ram_avg: float,
    ram_p95: float,
    ram_max: float,
    server_id: int = 1,
) -> None:
    """
    Adds a one-hour summary record to the hourly_summary table.
    """
    try:
        with _get_conn() as conn:
            conn.execute(
                """
                INSERT INTO hourly_summary
                    (server_id, hour_start, cpu_avg, cpu_p95, cpu_max, ram_avg, ram_p95, ram_max)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (server_id, hour_start, cpu_avg, cpu_p95, cpu_max, ram_avg, ram_p95, ram_max),
            )
        logger.debug("hourly_summary inserted: server_id=%d, hour_start=%d", server_id, hour_start)
    except Exception as exc:
        logger.error("insert_hourly_summary error: %s", exc, exc_info=True)


def get_hourly_summaries(since_ts: int, until_ts: Optional[int] = None, server_id: Optional[int] = None) -> List[sqlite3.Row]:
    """
    Returns hourly summaries within the specified range. Optional server_id filter can be applied.
    """
    until = until_ts or int(time.time())
    try:
        with _get_conn() as conn:
            if server_id is not None:
                rows = conn.execute(
                    "SELECT * FROM hourly_summary WHERE server_id = ? AND hour_start >= ? AND hour_start <= ? ORDER BY hour_start",
                    (server_id, since_ts, until),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM hourly_summary WHERE hour_start >= ? AND hour_start <= ? ORDER BY hour_start",
                    (since_ts, until),
                ).fetchall()
        return rows
    except Exception as exc:
        logger.error("get_hourly_summaries error: %s", exc, exc_info=True)
        return []


def delete_hourly_summaries_before(ts: int) -> int:
    """
    Deletes hourly summaries older than the specified timestamp.
    """
    try:
        with _get_conn() as conn:
            cursor = conn.execute("DELETE FROM hourly_summary WHERE hour_start < ?", (ts,))
            count = cursor.rowcount
        logger.info("Deleted %d old records from hourly_summary.", count)
        return count
    except Exception as exc:
        logger.error("delete_hourly_summaries_before error: %s", exc, exc_info=True)
        return 0


# -- daily_summary ----------------------------------------------------------------------

def insert_daily_summary(
    day_start: int,
    cpu_avg: float,
    cpu_max: float,
    ram_avg: float,
    ram_max: float,
    server_id: int = 1,
) -> None:
    """
    Adds a one-day summary record to the daily_summary table.
    """
    try:
        with _get_conn() as conn:
            conn.execute(
                """
                INSERT INTO daily_summary (server_id, day_start, cpu_avg, cpu_max, ram_avg, ram_max)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (server_id, day_start, cpu_avg, cpu_max, ram_avg, ram_max),
            )
        logger.debug("daily_summary inserted: server_id=%d, day_start=%d", server_id, day_start)
    except Exception as exc:
        logger.error("insert_daily_summary error: %s", exc, exc_info=True)


def delete_daily_summaries_before(ts: int) -> int:
    """
    Deletes daily summaries older than the specified timestamp.
    """
    try:
        with _get_conn() as conn:
            cursor = conn.execute("DELETE FROM daily_summary WHERE day_start < ?", (ts,))
            count = cursor.rowcount
        logger.info("Deleted %d old records from daily_summary.", count)
        return count
    except Exception as exc:
        logger.error("delete_daily_summaries_before error: %s", exc, exc_info=True)
        return 0


# -- events -----------------------------------------------------------------------------

def insert_event(
    event_type: str,
    severity: str,
    raw_snapshot: Any,
    ai_comment: Any = None,
    action_taken: Optional[str] = None,
    timestamp: Optional[int] = None,
    server_id: int = 1,
) -> None:
    """
    Adds a new record to the events table.
    """
    ts = timestamp if timestamp is not None else int(time.time())
    snap = json.dumps(raw_snapshot, ensure_ascii=False) if isinstance(raw_snapshot, dict) else raw_snapshot
    ai_str = json.dumps(ai_comment, ensure_ascii=False) if isinstance(ai_comment, dict) else ai_comment
    try:
        with _get_conn() as conn:
            conn.execute(
                """
                INSERT INTO events (server_id, timestamp, event_type, severity, raw_snapshot, ai_comment, action_taken)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (server_id, ts, event_type, severity, snap, ai_str, action_taken),
            )
        logger.debug("Event inserted: server_id=%d, type=%s severity=%s", server_id, event_type, severity)
    except Exception as exc:
        logger.error("insert_event error: %s", exc, exc_info=True)


def get_recent_events(limit: int = 10, server_id: Optional[int] = None) -> List[sqlite3.Row]:
    """
    Returns the N most recent event records. Optional server_id filter can be applied.
    """
    try:
        with _get_conn() as conn:
            if server_id is not None:
                rows = conn.execute(
                    "SELECT * FROM events WHERE server_id = ? ORDER BY timestamp DESC LIMIT ?",
                    (server_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM events ORDER BY timestamp DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return rows
    except Exception as exc:
        logger.error("get_recent_events error: %s", exc, exc_info=True)
        return []


def seed_mock_data_if_empty() -> None:
    """
    If the database is empty or has few records, populates it with
    24 hours of realistic metric and AI event data for demo purposes.
    """
    try:
        raw_count = len(get_raw_metrics())
        if raw_count >= 10:
            return

        logger.info("Database is empty or has low data, adding demo metrics...")
        now = int(time.time())
        # Simulate 24-hour data at 30-minute intervals (48 points)
        import random
        
        sample_processes = [
            [{"name": "nginx: worker process", "cpu": 18.2, "ram": 4.5}, {"name": "python3 main.py", "cpu": 12.4, "ram": 8.1}, {"name": "postgres: writer", "cpu": 7.8, "ram": 14.2}],
            [{"name": "nginx: worker process", "cpu": 24.5, "ram": 4.8}, {"name": "python3 main.py", "cpu": 15.6, "ram": 8.4}, {"name": "redis-server", "cpu": 5.2, "ram": 3.1}],
            [{"name": "python3 main.py", "cpu": 45.1, "ram": 18.4}, {"name": "nginx: worker process", "cpu": 32.0, "ram": 5.1}, {"name": "postgres: pooler", "cpu": 12.8, "ram": 16.0}],
            [{"name": "gunicorn: master", "cpu": 8.1, "ram": 6.2}, {"name": "nginx: worker process", "cpu": 11.4, "ram": 4.1}, {"name": "node /app/server.js", "cpu": 6.3, "ram": 9.5}]
        ]

        # Trend simulation (low at night, high during day, peak at 14:00)
        for i in range(48, 0, -1):
            ts = now - (i * 1800)  # 30 min intervals
            hour = (time.localtime(ts).tm_hour)
            
            # Daytime load pattern
            if 9 <= hour <= 18:
                base_cpu = 45.0 + random.uniform(-10.0, 30.0)
                base_ram = 55.0 + random.uniform(-5.0, 20.0)
            elif 19 <= hour <= 23:
                base_cpu = 30.0 + random.uniform(-8.0, 15.0)
                base_ram = 45.0 + random.uniform(-5.0, 10.0)
            else: # Night
                base_cpu = 15.0 + random.uniform(-5.0, 8.0)
                base_ram = 35.0 + random.uniform(-3.0, 5.0)

            # Anomaly peak around 14:00
            if hour == 14 and i in (18, 19, 20):
                base_cpu = random.uniform(84.0, 92.0)
                base_ram = random.uniform(78.0, 86.0)

            cpu_avg = round(min(max(base_cpu, 8.0), 96.0), 1)
            cpu_max = round(min(cpu_avg + random.uniform(3.0, 12.0), 99.9), 1)
            ram_avg = round(min(max(base_ram, 20.0), 92.0), 1)
            ram_max = round(min(ram_avg + random.uniform(2.0, 6.0), 98.0), 1)
            disk_io = round(random.uniform(0.4, 4.8), 2)
            net_io = round(random.uniform(1.2, 18.5), 2)
            proc = random.choice(sample_processes)

            insert_raw_metric(
                cpu_avg=cpu_avg,
                cpu_max=cpu_max,
                ram_avg=ram_avg,
                ram_max=ram_max,
                disk_io=disk_io,
                net_io=net_io,
                top_process=proc,
                timestamp=ts,
                server_id=1
            )

        # Add AI Event simulations
        insert_event(
            event_type="scale_up",
            severity="warning",
            raw_snapshot={"cpu_avg": 88.4, "ram_avg": 82.1, "z_score": 2.89},
            ai_comment="CPU usage exceeded the 85% threshold in the last 3 consecutive measurements. Moving average z-score=2.89 (anomaly confirmed). Server resource bottleneck detected, vertical scaling recommended.",
            action_taken="[DRY RUN] SCALE UP -> Basic-2vCPU-4GB (Approved via Telegram)",
            timestamp=now - (4 * 3600),
            server_id=1
        )

        insert_event(
            event_type="noise_filtered",
            severity="info",
            raw_snapshot={"cpu_avg": 91.2, "debounce_count": 1},
            ai_comment="Instantaneous CPU spike (91.2%) detected. Anomaly filter (Debounce: 1/3) was triggered. Evaluated as a temporary load fluctuation, no action taken.",
            action_taken="Filtered (No Action Taken)",
            timestamp=now - (9 * 3600),
            server_id=1
        )

        insert_event(
            event_type="scale_down",
            severity="info",
            raw_snapshot={"cpu_avg": 14.5, "ram_avg": 32.0},
            ai_comment="Average CPU has been below 15% for the last 6 hours. Recommended switching to a lower configuration for 34% cost savings.",
            action_taken="[DRY RUN] SCALE DOWN -> Basic-1vCPU-2GB (Approved via Telegram)",
            timestamp=now - (16 * 3600),
            server_id=1
        )

        insert_event(
            event_type="system_health",
            severity="info",
            raw_snapshot={"status": "optimal"},
            ai_comment="System is stable and running at optimal levels across all metrics. Uptime is 99.98%.",
            action_taken="System Stable",
            timestamp=now - (22 * 3600),
            server_id=1
        )

        logger.info("Demo data loaded successfully!")
    except Exception as exc:
        logger.error("seed_mock_data_if_empty error: %s", exc, exc_info=True)


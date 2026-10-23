"""
database/db_manager.py — SmartScale Veritabanı Yöneticisi

SQLite bağlantısını yönetir; şemayı uygular ve tüm modüller
için tutarlı insert/query fonksiyonları sağlar.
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

# Schema dosyasının yolu
_SCHEMA_PATH = Path(__file__).parent / "schema.sql"

# ── Connection Pool ────────────────────────────────────────────────────────────
# Tek bir bağlantıyı tüm uygulama boyunca paylaş (thread-safe lock ile)
_pool_conn: Optional[sqlite3.Connection] = None
_pool_lock = threading.Lock()


def _get_pooled_conn() -> sqlite3.Connection:
    """
    Paylaşılan SQLite bağlantısını döndürür (connection pool mantığı).

    İlk çağrıldığında bağlantı oluşturur; sonraki çağrılarda mevcut olanı kullanır.
    Thread-safe: Lock ile korunur.

    Returns:
        sqlite3.Connection nesnesi.
    """
    global _pool_conn
    with _pool_lock:
        if _pool_conn is None:
            _pool_conn = sqlite3.connect(config.DB_PATH, check_same_thread=False)
            _pool_conn.row_factory = sqlite3.Row
            _pool_conn.execute("PRAGMA journal_mode=WAL")
            _pool_conn.execute("PRAGMA busy_timeout=5000")
            logger.info("SQLite bağlantı havuzu oluşturuldu: %s", config.DB_PATH)
        return _pool_conn


@contextmanager
def _get_conn() -> Generator[sqlite3.Connection, None, None]:
    """
    Thread-safe SQLite bağlantısı sağlayan context manager.

    Connection pool kullanarak her işlemde yeni bağlantı açma overhead'ini önler.

    Yields:
        sqlite3.Connection: Açık veritabanı bağlantısı.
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
    Veritabanını başlatır: schema.sql içindeki tüm CREATE TABLE ve
    CREATE INDEX ifadelerini çalıştırır.

    Zaten mevcut tablolara dokunmaz (IF NOT EXISTS).
    """
    try:
        schema_sql = _SCHEMA_PATH.read_text(encoding="utf-8")
        with _get_conn() as conn:
            conn.executescript(schema_sql)
        logger.info("Veritabanı başarıyla başlatıldı: %s", config.DB_PATH)
    except Exception as exc:
        logger.error("Veritabanı başlatma hatası: %s", exc, exc_info=True)
        raise


# ── raw_metrics ───────────────────────────────────────────────────────────────

def insert_raw_metric(
    cpu_avg: float,
    cpu_max: float,
    ram_avg: float,
    ram_max: float,
    disk_io: float,
    net_io: float,
    top_process: list,
    timestamp: Optional[int] = None,
) -> None:
    """
    Bir dakikalık ham metrik özetini raw_metrics tablosuna ekler.

    Args:
        cpu_avg: CPU kullanım yüzdesi ortalaması.
        cpu_max: CPU kullanım yüzdesi maksimumu.
        ram_avg: RAM kullanım yüzdesi ortalaması.
        ram_max: RAM kullanım yüzdesi maksimumu.
        disk_io: Disk I/O (MB/s) ortalaması.
        net_io: Network I/O (MB/s) ortalaması.
        top_process: En yoğun 3 process listesi [{"name", "cpu", "mem"}].
        timestamp: Unix epoch; verilmezse şimdiki zaman kullanılır.
    """
    ts = timestamp if timestamp is not None else int(time.time())
    top_json = json.dumps(top_process, ensure_ascii=False)
    try:
        with _get_conn() as conn:
            conn.execute(
                """
                INSERT INTO raw_metrics
                    (timestamp, cpu_avg, cpu_max, ram_avg, ram_max, disk_io, net_io, top_process)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (ts, cpu_avg, cpu_max, ram_avg, ram_max, disk_io, net_io, top_json),
            )
        logger.debug("raw_metric eklendi: cpu_avg=%.1f%%, ram_avg=%.1f%%", cpu_avg, ram_avg)
    except Exception as exc:
        logger.error("raw_metric insert hatası: %s", exc, exc_info=True)


def get_raw_metrics(since_ts: int, until_ts: Optional[int] = None) -> List[sqlite3.Row]:
    """
    Belirtilen zaman aralığındaki ham metrikleri döndürür.

    Args:
        since_ts: Başlangıç zamanı (Unix epoch, dahil).
        until_ts: Bitiş zamanı (Unix epoch, dahil). None ise şimdiki zaman.

    Returns:
        sqlite3.Row listesi.
    """
    until = until_ts or int(time.time())
    try:
        with _get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM raw_metrics WHERE timestamp >= ? AND timestamp <= ? ORDER BY timestamp",
                (since_ts, until),
            ).fetchall()
        return rows
    except Exception as exc:
        logger.error("get_raw_metrics hatası: %s", exc, exc_info=True)
        return []


def delete_raw_metrics_before(ts: int) -> int:
    """
    Belirtilen timestamp'ten eski ham metrikleri siler.

    Args:
        ts: Bu değerden eski kayıtlar silinir (Unix epoch).

    Returns:
        Silinen satır sayısı.
    """
    try:
        with _get_conn() as conn:
            cursor = conn.execute("DELETE FROM raw_metrics WHERE timestamp < ?", (ts,))
            count = cursor.rowcount
        logger.info("raw_metrics'ten %d eski kayıt silindi.", count)
        return count
    except Exception as exc:
        logger.error("delete_raw_metrics_before hatası: %s", exc, exc_info=True)
        return 0


# ── hourly_summary ────────────────────────────────────────────────────────────

def insert_hourly_summary(
    hour_start: int,
    cpu_avg: float,
    cpu_p95: float,
    cpu_max: float,
    ram_avg: float,
    ram_p95: float,
    ram_max: float,
) -> None:
    """
    Bir saatlik özet verisini hourly_summary tablosuna ekler.

    Args:
        hour_start: Saatin başlangıç Unix epoch değeri.
        cpu_avg, cpu_p95, cpu_max: CPU metrikleri.
        ram_avg, ram_p95, ram_max: RAM metrikleri.
    """
    try:
        with _get_conn() as conn:
            conn.execute(
                """
                INSERT INTO hourly_summary
                    (hour_start, cpu_avg, cpu_p95, cpu_max, ram_avg, ram_p95, ram_max)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (hour_start, cpu_avg, cpu_p95, cpu_max, ram_avg, ram_p95, ram_max),
            )
        logger.debug("hourly_summary eklendi: hour_start=%d", hour_start)
    except Exception as exc:
        logger.error("insert_hourly_summary hatası: %s", exc, exc_info=True)


def get_hourly_summaries(since_ts: int, until_ts: Optional[int] = None) -> List[sqlite3.Row]:
    """
    Belirtilen aralıktaki saatlik özetleri döndürür.

    Args:
        since_ts: Başlangıç zamanı (Unix epoch).
        until_ts: Bitiş zamanı (Unix epoch). None ise şimdiki zaman.

    Returns:
        sqlite3.Row listesi.
    """
    until = until_ts or int(time.time())
    try:
        with _get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM hourly_summary WHERE hour_start >= ? AND hour_start <= ? ORDER BY hour_start",
                (since_ts, until),
            ).fetchall()
        return rows
    except Exception as exc:
        logger.error("get_hourly_summaries hatası: %s", exc, exc_info=True)
        return []


def delete_hourly_summaries_before(ts: int) -> int:
    """
    Belirtilen timestamp'ten eski saatlik özetleri siler.

    Args:
        ts: Bu değerden eski kayıtlar silinir (Unix epoch).

    Returns:
        Silinen satır sayısı.
    """
    try:
        with _get_conn() as conn:
            cursor = conn.execute("DELETE FROM hourly_summary WHERE hour_start < ?", (ts,))
            count = cursor.rowcount
        logger.info("hourly_summary'den %d eski kayıt silindi.", count)
        return count
    except Exception as exc:
        logger.error("delete_hourly_summaries_before hatası: %s", exc, exc_info=True)
        return 0


# ── daily_summary ─────────────────────────────────────────────────────────────

def insert_daily_summary(
    day_start: int,
    cpu_avg: float,
    cpu_max: float,
    ram_avg: float,
    ram_max: float,
) -> None:
    """
    Bir günlük özet verisini daily_summary tablosuna ekler.

    Args:
        day_start: Günün başlangıç Unix epoch değeri (UTC 00:00).
        cpu_avg, cpu_max: CPU metrikleri.
        ram_avg, ram_max: RAM metrikleri.
    """
    try:
        with _get_conn() as conn:
            conn.execute(
                """
                INSERT INTO daily_summary (day_start, cpu_avg, cpu_max, ram_avg, ram_max)
                VALUES (?, ?, ?, ?, ?)
                """,
                (day_start, cpu_avg, cpu_max, ram_avg, ram_max),
            )
        logger.debug("daily_summary eklendi: day_start=%d", day_start)
    except Exception as exc:
        logger.error("insert_daily_summary hatası: %s", exc, exc_info=True)


def delete_daily_summaries_before(ts: int) -> int:
    """
    Belirtilen timestamp'ten eski günlük özetleri siler.

    Args:
        ts: Bu değerden eski kayıtlar silinir (Unix epoch).

    Returns:
        Silinen satır sayısı.
    """
    try:
        with _get_conn() as conn:
            cursor = conn.execute("DELETE FROM daily_summary WHERE day_start < ?", (ts,))
            count = cursor.rowcount
        logger.info("daily_summary'den %d eski kayıt silindi.", count)
        return count
    except Exception as exc:
        logger.error("delete_daily_summaries_before hatası: %s", exc, exc_info=True)
        return 0


# ── events ────────────────────────────────────────────────────────────────────

def insert_event(
    event_type: str,
    severity: str,
    raw_snapshot: Any,
    ai_comment: Any = None,
    action_taken: Optional[str] = None,
    timestamp: Optional[int] = None,
) -> None:
    """
    events tablosuna yeni bir kayıt ekler.

    Args:
        event_type: Olay türü ("ai_analysis", "user_approved", "action_taken", "alert").
        severity: Önem derecesi ("info", "warning", "critical").
        raw_snapshot: O anki metrik özeti (dict veya string).
        ai_comment: AI'ın tam JSON çıktısı (dict veya string).
        action_taken: Gerçekten yapılan aksiyon açıklaması.
        timestamp: Unix epoch; verilmezse şimdiki zaman.
    """
    ts = timestamp if timestamp is not None else int(time.time())
    snap = json.dumps(raw_snapshot, ensure_ascii=False) if isinstance(raw_snapshot, dict) else raw_snapshot
    ai_str = json.dumps(ai_comment, ensure_ascii=False) if isinstance(ai_comment, dict) else ai_comment
    try:
        with _get_conn() as conn:
            conn.execute(
                """
                INSERT INTO events (timestamp, event_type, severity, raw_snapshot, ai_comment, action_taken)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (ts, event_type, severity, snap, ai_str, action_taken),
            )
        logger.debug("Event eklendi: type=%s severity=%s", event_type, severity)
    except Exception as exc:
        logger.error("insert_event hatası: %s", exc, exc_info=True)


def get_recent_events(limit: int = 10) -> List[sqlite3.Row]:
    """
    En son N adet event kaydını döndürür.

    Args:
        limit: Döndürülecek maksimum kayıt sayısı.

    Returns:
        sqlite3.Row listesi (en yeniden eskiye).
    """
    try:
        with _get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM events ORDER BY timestamp DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return rows
    except Exception as exc:
        logger.error("get_recent_events hatası: %s", exc, exc_info=True)
        return []

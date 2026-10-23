"""
housekeeping/cleanup_job.py — SmartScale Veri Temizleme İşi

Her gece bir kez çalışır ve eski ham veriyi özetleyerek sıkıştırır:
  • raw_metrics    → 48 saatten eski kayıtlar → hourly_summary'ye özetlenir, sonra silinir.
  • hourly_summary → 90 günden eski kayıtlar  → daily_summary'ye özetlenir, sonra silinir.
  • events tablosuna dokunulmaz.

main.py'den schedule kütüphanesi aracılığıyla tetiklenir.
"""

import logging
import time
from typing import List

from database import db_manager

logger = logging.getLogger(__name__)

# Eşik süreler (saniye cinsinden)
_48_HOURS = 48 * 3600
_90_DAYS  = 90 * 24 * 3600


# ── Yardımcı: Persentil ───────────────────────────────────────────────────────

def _percentile(values: List[float], pct: float) -> float:
    """
    Bir listenin istenen persentilini döndürür (nearest rank yöntemi).

    Args:
        values: Sıralanmamış float listesi.
        pct: İstenen persentil (0–100).

    Returns:
        Persentil değeri. Boş liste için 0.0.
    """
    if not values:
        return 0.0
    sorted_vals = sorted(values)
    idx = max(0, int(len(sorted_vals) * pct / 100) - 1)
    return sorted_vals[idx]


# ── Adım 1: raw_metrics → hourly_summary ─────────────────────────────────────

def _aggregate_raw_to_hourly(cutoff_ts: int) -> int:
    """
    cutoff_ts'den eski raw_metrics kayıtlarını tam saatlere gruplar,
    her saat için istatistik hesaplar ve hourly_summary'ye ekler.

    Args:
        cutoff_ts: Bu Unix epoch'tan eski kayıtlar işlenir.

    Returns:
        Oluşturulan hourly_summary satır sayısı.
    """
    rows = db_manager.get_raw_metrics(since_ts=0, until_ts=cutoff_ts)
    if not rows:
        logger.info("Özetlenecek eski raw_metric bulunamadı.")
        return 0

    # Saate göre grupla
    hourly_buckets: dict = {}
    for row in rows:
        hour_start = (row["timestamp"] // 3600) * 3600
        if hour_start not in hourly_buckets:
            hourly_buckets[hour_start] = {"cpu": [], "ram": []}
        if row["cpu_avg"] is not None:
            hourly_buckets[hour_start]["cpu"].append(row["cpu_avg"])
        if row["ram_avg"] is not None:
            hourly_buckets[hour_start]["ram"].append(row["ram_avg"])

    created = 0
    for hour_start, data in sorted(hourly_buckets.items()):
        cpu = data["cpu"]
        ram = data["ram"]
        if not cpu:
            continue

        db_manager.insert_hourly_summary(
            hour_start=hour_start,
            cpu_avg=sum(cpu) / len(cpu),
            cpu_p95=_percentile(cpu, 95),
            cpu_max=max(cpu),
            ram_avg=sum(ram) / len(ram) if ram else 0.0,
            ram_p95=_percentile(ram, 95),
            ram_max=max(ram) if ram else 0.0,
        )
        created += 1

    logger.info(
        "%d saatlik özet oluşturuldu (%d raw satır işlendi).",
        created, len(rows),
    )
    return created


# ── Adım 2: hourly_summary → daily_summary ───────────────────────────────────

def _aggregate_hourly_to_daily(cutoff_ts: int) -> int:
    """
    cutoff_ts'den eski hourly_summary kayıtlarını tam günlere gruplar,
    her gün için istatistik hesaplar ve daily_summary'ye ekler.

    Args:
        cutoff_ts: Bu Unix epoch'tan eski kayıtlar işlenir.

    Returns:
        Oluşturulan daily_summary satır sayısı.
    """
    rows = db_manager.get_hourly_summaries(since_ts=0, until_ts=cutoff_ts)
    if not rows:
        logger.info("Özetlenecek eski hourly_summary bulunamadı.")
        return 0

    # Güne göre grupla (UTC 00:00)
    daily_buckets: dict = {}
    for row in rows:
        day_start = (row["hour_start"] // 86400) * 86400
        if day_start not in daily_buckets:
            daily_buckets[day_start] = {"cpu_avg": [], "cpu_max": [], "ram_avg": [], "ram_max": []}
        if row["cpu_avg"] is not None:
            daily_buckets[day_start]["cpu_avg"].append(row["cpu_avg"])
        if row["cpu_max"] is not None:
            daily_buckets[day_start]["cpu_max"].append(row["cpu_max"])
        if row["ram_avg"] is not None:
            daily_buckets[day_start]["ram_avg"].append(row["ram_avg"])
        if row["ram_max"] is not None:
            daily_buckets[day_start]["ram_max"].append(row["ram_max"])

    created = 0
    for day_start, data in sorted(daily_buckets.items()):
        cpu_avgs = data["cpu_avg"]
        cpu_maxs = data["cpu_max"]
        ram_avgs = data["ram_avg"]
        ram_maxs = data["ram_max"]
        if not cpu_avgs:
            continue

        db_manager.insert_daily_summary(
            day_start=day_start,
            cpu_avg=sum(cpu_avgs) / len(cpu_avgs),
            cpu_max=max(cpu_maxs) if cpu_maxs else 0.0,
            ram_avg=sum(ram_avgs) / len(ram_avgs) if ram_avgs else 0.0,
            ram_max=max(ram_maxs) if ram_maxs else 0.0,
        )
        created += 1

    logger.info(
        "%d günlük özet oluşturuldu (%d saatlik satır işlendi).",
        created, len(rows),
    )
    return created


# ── Ana Temizlik Fonksiyonu ───────────────────────────────────────────────────

def run_cleanup() -> None:
    """
    Tam temizlik döngüsünü çalıştırır:
      1. 48 saatten eski raw_metrics → hourly_summary'ye özetle, sil.
      2. 90 günden eski hourly_summary → daily_summary'ye özetle, sil.
      3. events tablosuna dokunma.

    main.py'den her gece bir kez zamanlanarak çağrılır.
    """
    now = int(time.time())
    logger.info("=== Housekeeping başladı ===")

    # ── Adım 1: raw → hourly ────────────────────────────────────────────
    raw_cutoff = now - _48_HOURS
    try:
        _aggregate_raw_to_hourly(cutoff_ts=raw_cutoff)
        deleted_raw = db_manager.delete_raw_metrics_before(ts=raw_cutoff)
        logger.info("raw_metrics: %d eski kayıt silindi.", deleted_raw)
    except Exception as exc:
        logger.error("raw→hourly adımında hata: %s", exc, exc_info=True)

    # ── Adım 2: hourly → daily ──────────────────────────────────────────
    hourly_cutoff = now - _90_DAYS
    try:
        _aggregate_hourly_to_daily(cutoff_ts=hourly_cutoff)
        deleted_hourly = db_manager.delete_hourly_summaries_before(ts=hourly_cutoff)
        logger.info("hourly_summary: %d eski kayıt silindi.", deleted_hourly)
    except Exception as exc:
        logger.error("hourly→daily adımında hata: %s", exc, exc_info=True)

    logger.info("=== Housekeeping tamamlandı ===")

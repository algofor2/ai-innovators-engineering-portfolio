"""
housekeeping/cleanup_job.py — SmartScale Data Cleanup Job (Pandas)

Compresses old raw data by summarizing using pandas:
  • raw_metrics    -> Records older than 48 hours are summarized into hourly_summary, then deleted.
  • hourly_summary -> Records older than 90 days are summarized into daily_summary, then deleted.
  • The events table is not touched.

Triggered from main.py via the schedule library.
"""

import logging
import time

import pandas as pd

from database import db_manager

logger = logging.getLogger(__name__)

# Threshold durations (in seconds)
_48_HOURS = 48 * 3600
_90_DAYS = 90 * 24 * 3600


# -- Step 1: raw_metrics -> hourly_summary (Pandas) -----------------------------------

def _aggregate_raw_to_hourly(cutoff_ts: int) -> int:
    """
    Groups raw_metrics records older than cutoff_ts into hourly buckets using pandas,
    calculates statistics for each hour, and adds them to hourly_summary.

    Args:
        cutoff_ts: Records older than this Unix epoch are processed.

    Returns:
        Number of hourly_summary records created.
    """
    rows = db_manager.get_raw_metrics(since_ts=0, until_ts=cutoff_ts)
    if not rows:
        logger.info("No old raw_metrics found to summarize.")
        return 0

    # Create DataFrame
    data = []
    for row in rows:
        data.append({
            "timestamp": row["timestamp"],
            "cpu_avg": row["cpu_avg"],
            "ram_avg": row["ram_avg"],
        })

    df = pd.DataFrame(data)
    if df.empty:
        return 0

    # Group by hour
    df["hour_start"] = (df["timestamp"] // 3600) * 3600
    grouped = df.groupby("hour_start")

    created = 0
    for hour_start, group in grouped:
        cpu_vals = group["cpu_avg"].dropna()
        ram_vals = group["ram_avg"].dropna()

        if cpu_vals.empty:
            continue

        db_manager.insert_hourly_summary(
            hour_start=int(hour_start),
            cpu_avg=float(cpu_vals.mean()),
            cpu_p95=float(cpu_vals.quantile(0.95)),
            cpu_max=float(cpu_vals.max()),
            ram_avg=float(ram_vals.mean()) if not ram_vals.empty else 0.0,
            ram_p95=float(ram_vals.quantile(0.95)) if not ram_vals.empty else 0.0,
            ram_max=float(ram_vals.max()) if not ram_vals.empty else 0.0,
        )
        created += 1

    logger.info(
        "Created %d hourly summaries (%d raw rows processed).",
        created, len(rows),
    )
    return created


# -- Step 2: hourly_summary -> daily_summary (Pandas) --------------------------------

def _aggregate_hourly_to_daily(cutoff_ts: int) -> int:
    """
    Groups hourly_summary records older than cutoff_ts into daily buckets using pandas,
    calculates statistics for each day, and adds them to daily_summary.

    Args:
        cutoff_ts: Records older than this Unix epoch are processed.

    Returns:
        Number of daily_summary records created.
    """
    rows = db_manager.get_hourly_summaries(since_ts=0, until_ts=cutoff_ts)
    if not rows:
        logger.info("No old hourly_summaries found to summarize.")
        return 0

    # Create DataFrame
    data = []
    for row in rows:
        data.append({
            "hour_start": row["hour_start"],
            "cpu_avg": row["cpu_avg"],
            "cpu_max": row["cpu_max"],
            "ram_avg": row["ram_avg"],
            "ram_max": row["ram_max"],
        })

    df = pd.DataFrame(data)
    if df.empty:
        return 0

    # Group by day (UTC 00:00)
    df["day_start"] = (df["hour_start"] // 86400) * 86400
    grouped = df.groupby("day_start")

    created = 0
    for day_start, group in grouped:
        cpu_avgs = group["cpu_avg"].dropna()
        cpu_maxs = group["cpu_max"].dropna()
        ram_avgs = group["ram_avg"].dropna()
        ram_maxs = group["ram_max"].dropna()

        if cpu_avgs.empty:
            continue

        db_manager.insert_daily_summary(
            day_start=int(day_start),
            cpu_avg=float(cpu_avgs.mean()),
            cpu_max=float(cpu_maxs.max()) if not cpu_maxs.empty else 0.0,
            ram_avg=float(ram_avgs.mean()) if not ram_avgs.empty else 0.0,
            ram_max=float(ram_maxs.max()) if not ram_maxs.empty else 0.0,
        )
        created += 1

    logger.info(
        "Created %d daily summaries (%d hourly rows processed).",
        created, len(rows),
    )
    return created


# -- Main Cleanup Function -----------------------------------------------------------

def run_cleanup() -> None:
    """
    Runs the full cleanup cycle:
      1. Summarize raw_metrics older than 48 hours into hourly_summary, then delete.
      2. Summarize hourly_summary older than 90 days into daily_summary, then delete.
      3. Do not touch the events table.

    Called once nightly from main.py.
    """
    now = int(time.time())
    logger.info("=== Housekeeping started ===")

    # -- Step 1: raw -> hourly ------------------------------------------------------
    raw_cutoff = now - _48_HOURS
    try:
        _aggregate_raw_to_hourly(cutoff_ts=raw_cutoff)
        deleted_raw = db_manager.delete_raw_metrics_before(ts=raw_cutoff)
        logger.info("raw_metrics: deleted %d old records.", deleted_raw)
    except Exception as exc:
        logger.error("Error in raw->hourly step: %s", exc, exc_info=True)

    # -- Step 2: hourly -> daily ----------------------------------------------------
    hourly_cutoff = now - _90_DAYS
    try:
        _aggregate_hourly_to_daily(cutoff_ts=hourly_cutoff)
        deleted_hourly = db_manager.delete_hourly_summaries_before(ts=hourly_cutoff)
        logger.info("hourly_summary: deleted %d old records.", deleted_hourly)
    except Exception as exc:
        logger.error("Error in hourly->daily step: %s", exc, exc_info=True)

    logger.info("=== Housekeeping completed ===")

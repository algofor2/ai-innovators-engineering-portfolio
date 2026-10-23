"""
main.py — SmartScale Main Entry Point

Assembles all modules and starts three parallel tasks:
  1. Metric collection  -> MetricsCollector (thread, continuous)
  2. AI analysis        -> triggered hourly via schedule
  3. Housekeeping       -> triggered nightly at 02:00 via schedule
  4. Telegram bot       -> polling loop in a separate thread

Usage:
    python main.py
"""

import logging
import signal
import sys
import threading
import time

import schedule

import config
from database import db_manager
from collector.metrics_collector import MetricsCollector
from analyzer.ai_client import get_ai_recommendation
from housekeeping.cleanup_job import run_cleanup
from notifier import notify_recommendation, create_all_notifiers

logger = logging.getLogger(__name__)

# -- Global: last metric summary (used for AI analysis) ----------------------------
_last_metrics: dict = {}
_last_metrics_lock = threading.Lock()

# -- Global: Telegram bot object ---------------------------------------------------
_bot = None  # notifier.telegram_bot.SmartScaleBot


# -- Callback: called on every flush -----------------------------------------------

def _on_metrics_flush(summary: dict) -> None:
    """
    Called every minute by MetricsCollector; stores the latest metric.

    Args:
        summary: Metric summary (cpu_avg, ram_avg, action_required, etc.).
    """
    with _last_metrics_lock:
        _last_metrics.update(summary)

    action_required = summary.get("action_required", "no_action")
    if action_required in ("scale_out", "scale_in"):
        logger.warning(f"Critical threshold exceeded! Action: {action_required.upper()}. Sending notification...")
        try:
            # Take action directly without asking AI
            rec = {
                "action": action_required,
                "confidence": "high",
                "reasoning": "Deterministic threshold exceeded.",
                "predicted_pattern": None,
                "estimated_monthly_cost_impact_usd": 0,
                "recommended_plan": config.DO_BASE_DROPLET_SIZE,
            }
            if _bot is not None:
                _bot.send_recommendation(summary, rec)
            notify_recommendation(summary, rec)
        except Exception as exc:
            logger.error("Could not send critical scaling alert: %s", exc, exc_info=True)


# -- Scheduled Task: Hourly AI Analysis --------------------------------------------

def _hourly_analysis() -> None:
    """
    Runs at the start of each hour. Gets the latest metric summary,
    sends it to AI, and forwards the result to all platforms.
    """
    with _last_metrics_lock:
        metrics = dict(_last_metrics)

    if not metrics:
        logger.info("Hourly analysis: no metric data yet, skipping.")
        return

    logger.info("Starting hourly AI analysis...")
    try:
        recommendation = get_ai_recommendation(metrics)
        if _bot is not None:
            _bot.send_recommendation(metrics, recommendation)
        notify_recommendation(metrics, recommendation)
        logger.info("Hourly analysis notification sent.")
    except Exception as exc:
        logger.error("Hourly analysis error: %s", exc, exc_info=True)


# -- Scheduled Task: Nightly Housekeeping ------------------------------------------

def _nightly_cleanup() -> None:
    """
    Runs every night at 02:00. Summarizes and cleans up old metrics.
    """
    logger.info("Nightly cleanup started...")
    try:
        run_cleanup()
    except Exception as exc:
        logger.error("Housekeeping error: %s", exc, exc_info=True)


# -- Schedule Loop (thread) --------------------------------------------------------

def _run_schedule_loop(stop_event: threading.Event) -> None:
    """
    Thread function that runs the scheduled tasks.

    Args:
        stop_event: Event object for the stop signal.
    """
    while not stop_event.is_set():
        try:
            schedule.run_pending()
        except Exception as exc:
            logger.error("Schedule loop error: %s", exc, exc_info=True)
        stop_event.wait(timeout=1)


# -- Telegram Bot Thread -----------------------------------------------------------

def _run_telegram_bot() -> None:
    """
    Thread function that runs the Telegram bot polling.
    Silently skips if no bot token is set.
    """
    if not config.TELEGRAM_BOT_TOKEN or not config.TELEGRAM_CHAT_ID:
        logger.warning(
            "TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID is not defined. "
            "Bot is disabled."
        )
        return

    try:
        from notifier.telegram_bot import SmartScaleBot
        global _bot
        _bot = SmartScaleBot()
        logger.info("Starting Telegram bot thread...")
        _bot.run()  # Infinite polling — blocks within the thread
    except Exception as exc:
        logger.error("Telegram bot could not be started: %s", exc, exc_info=True)


# -- Clean Shutdown ----------------------------------------------------------------

def _make_signal_handler(stop_event: threading.Event, collector: MetricsCollector):
    """
    Creates a handler that catches SIGINT / SIGTERM signals.

    Args:
        stop_event: To stop the schedule loop.
        collector: MetricsCollector object.

    Returns:
        signal handler function.
    """
    def handler(signum, frame):
        logger.info("Shutdown signal received (%s). Stopping...", signum)
        stop_event.set()
        collector.stop()
        sys.exit(0)
    return handler


# -- Main Function -----------------------------------------------------------------

def main() -> None:
    """
    Main entry point of the application.

    Startup sequence:
      1. Logging configuration
      2. Database initialization
      3. MetricsCollector start (thread)
      4. Register schedule tasks
      5. Start Telegram bot thread
      6. Schedule loop (infinite loop on main thread)
    """
    config.setup_logging()
    logger.info("=" * 60)
    logger.info("Starting SmartScale...")
    logger.info("=" * 60)

    # 0. Config validation
    try:
        config.validate_config()
        logger.info("Configuration validated.")
    except config.ConfigValidationError as exc:
        logger.critical("Configuration error: %s", exc)
        sys.exit(1)

    # 1. Database
    db_manager.init_db()

    # 2. MetricsCollector
    collector = MetricsCollector(on_flush=_on_metrics_flush)
    collector.start()

    # 3. Stop event for shutdown signals
    stop_event = threading.Event()
    signal.signal(signal.SIGINT,  _make_signal_handler(stop_event, collector))
    signal.signal(signal.SIGTERM, _make_signal_handler(stop_event, collector))

    # 4. Register schedule tasks
    schedule.every().hour.at(":00").do(_hourly_analysis)
    schedule.every().day.at("02:00").do(_nightly_cleanup)
    logger.info("Scheduled tasks registered: hourly analysis + nightly 02:00 cleanup.")

    # 5. Start Telegram bot in a separate thread
    bot_thread = threading.Thread(
        target=_run_telegram_bot,
        name="TelegramBot",
        daemon=True,
    )
    bot_thread.start()

    # 6. Schedule loop — runs until stop_event is set
    logger.info("SmartScale is ready. Press Ctrl+C to exit.")
    _run_schedule_loop(stop_event)


if __name__ == "__main__":
    main()

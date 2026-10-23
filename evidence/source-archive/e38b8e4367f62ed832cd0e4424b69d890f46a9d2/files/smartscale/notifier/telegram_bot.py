"""
notifier/telegram_bot.py — SmartScale Telegram Notifier

Uses python-telegram-bot v20+ (async API).
Sends AI recommendations to Telegram; adds inline
"✅ Approve" / "❌ Reject" buttons for scale_up/scale_down cases.
When the user presses Approve, actions/vps_provider.py takes over.

Usage (from main.py):
    bot = SmartScaleBot()
    asyncio.run(bot.run())          # Infinite polling loop
    # or in the background:
    bot.send_recommendation(metrics, recommendation)  # thread-safe
"""

import asyncio
import logging
import threading
from typing import Dict, List, Optional

from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    ContextTypes,
)

import config
from database import db_manager
from notifier.base import BaseNotifier

logger = logging.getLogger(__name__)

# Pending recommendation awaiting approval (for callback access)
# { "recommendation": dict, "metrics": dict }
_pending: Dict = {}
_pending_lock = threading.Lock()


# -- Message Format ----------------------------------------------------------------

def _format_message(metrics: Dict, rec: Dict) -> str:
    """
    Converts the AI recommendation into a readable Telegram message.

    Args:
        metrics: Collected metric summary (cpu_avg, ram_avg, etc.).
        rec: AI recommendation dict.

    Returns:
        Telegram message in HTML format.
    """
    action = rec.get("action", "no_action")
    confidence = rec.get("confidence", "low")
    reasoning = rec.get("reasoning", "-")
    pattern = rec.get("predicted_pattern") or "Not detected"
    cost_impact = rec.get("estimated_monthly_cost_impact_usd", 0)
    recommended = rec.get("recommended_plan", config.CURRENT_PLAN_NAME)

    # Emojis
    action_emoji = {"scale_up": "🔺", "scale_down": "🔻", "no_action": "✅"}.get(action, "❓")
    conf_emoji = {"high": "🟢", "medium": "🟡", "low": "🔴"}.get(confidence, "⚪")
    cost_sign = "+" if cost_impact > 0 else ""

    return (
        f"<b>🖥 SmartScale — Resource Analysis</b>\n\n"
        f"<b>Current Plan:</b> {config.CURRENT_PLAN_NAME}\n"
        f"  CPU avg: <code>{metrics.get('cpu_avg', 0):.1f}%</code>  "
        f"max: <code>{metrics.get('cpu_max', 0):.1f}%</code>\n"
        f"  RAM avg: <code>{metrics.get('ram_avg', 0):.1f}%</code>  "
        f"max: <code>{metrics.get('ram_max', 0):.1f}%</code>\n\n"
        f"<b>{action_emoji} Recommendation:</b> <code>{action}</code>\n"
        f"<b>{conf_emoji} Confidence:</b> {confidence}\n"
        f"<b>📋 Rationale:</b> {reasoning}\n\n"
        f"<b>🔮 Predicted Pattern:</b> {pattern}\n"
        f"<b>💰 Estimated Cost Impact:</b> {cost_sign}${cost_impact:.2f}/mo\n"
        f"<b>🎯 Recommended Plan:</b> {recommended}"
    )


# -- Callback Handler --------------------------------------------------------------

async def _handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handles inline button callbacks.

    "approve" -> vps_provider.execute_action() is called.
    "reject"  -> Only logged, no action taken.

    Args:
        update: Telegram update object.
        context: Callback context.
    """
    query = update.callback_query
    await query.answer()

    with _pending_lock:
        pending_rec = _pending.get("recommendation")
        pending_metrics = _pending.get("metrics")

    if query.data == "approve":
        if pending_rec is None:
            await query.edit_message_text("⚠️ No pending recommendation found.")
            return

        action = pending_rec.get("action", "no_action")
        recommended_plan = pending_rec.get("recommended_plan", "")

        await query.edit_message_text(
            f"⏳ Executing action: <b>{action}</b> → <code>{recommended_plan}</code>\n"
            "Please wait...",
            parse_mode="HTML",
        )

        try:
            # Lazy import — prevents circular dependency
            from actions.vps_provider import execute_action

            result_msg = execute_action(
                action=action,
                recommended_plan=recommended_plan,
                metrics=pending_metrics or {},
            )
            db_manager.insert_event(
                event_type="action_taken",
                severity="warning",
                raw_snapshot=pending_metrics or {},
                ai_comment=pending_rec,
                action_taken=result_msg,
            )
            await query.edit_message_text(
                f"✅ <b>Action completed</b>\n\n{result_msg}",
                parse_mode="HTML",
            )
            logger.info("User approved action: %s", action)
        except Exception as exc:
            logger.error("execute_action error: %s", exc, exc_info=True)
            await query.edit_message_text(
                f"❌ Error occurred during action:\n<code>{exc}</code>",
                parse_mode="HTML",
            )

    elif query.data == "reject":
        db_manager.insert_event(
            event_type="user_rejected",
            severity="info",
            raw_snapshot=pending_metrics or {},
            ai_comment=pending_rec,
            action_taken="User rejected.",
        )
        await query.edit_message_text("❌ <b>Recommendation rejected.</b> No action was taken.", parse_mode="HTML")
        logger.info("User rejected action.")

    # Clear the approved/rejected recommendation
    with _pending_lock:
        _pending.clear()


# -- Bot Class ---------------------------------------------------------------------

class SmartScaleBot:
    """
    Wrapper class for the Telegram bot.

    main.py runs this class in a background thread;
    the metric/analysis loop runs in another thread.
    For thread-safe communication, the `send_recommendation` method
    safely adds a coroutine to the asyncio event loop.
    """

    def __init__(self):
        """Sets up the bot application and asyncio loop."""
        if not config.TELEGRAM_BOT_TOKEN:
            raise ValueError("TELEGRAM_BOT_TOKEN is not defined in the .env file.")
        if not config.TELEGRAM_CHAT_ID:
            raise ValueError("TELEGRAM_CHAT_ID is not defined in the .env file.")

        self._app: Optional[Application] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def _build_app(self) -> Application:
        """Creates the Application object and registers handlers."""
        app = ApplicationBuilder().token(config.TELEGRAM_BOT_TOKEN).build()
        app.add_handler(CallbackQueryHandler(_handle_callback))
        return app

    # -- Public: Send Recommendation ------------------------------------------------

    def send_recommendation(self, metrics: Dict, recommendation: Dict) -> None:
        """
        Sends the AI recommendation to Telegram.

        If the action is scale_up or scale_down, inline
        "✅ Approve" / "❌ Reject" buttons are added to the message.

        This method can be safely called from any thread.

        Args:
            metrics: Collected metric summary.
            recommendation: Output of ai_client.get_ai_recommendation().
        """
        if self._loop is None or not self._loop.is_running():
            logger.warning("Bot loop is not ready; message could not be sent.")
            return

        action = recommendation.get("action", "no_action")

        # Store the pending recommendation
        with _pending_lock:
            _pending["recommendation"] = recommendation
            _pending["metrics"] = metrics

        text = _format_message(metrics, recommendation)

        if action in ("scale_up", "scale_down"):
            keyboard = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("✅ Approve", callback_data="approve"),
                    InlineKeyboardButton("❌ Reject", callback_data="reject"),
                ]
            ])
        else:
            keyboard = None

        # Add coroutine to the event loop (thread-safe)
        asyncio.run_coroutine_threadsafe(
            self._send_message(text, keyboard),
            self._loop,
        )

    async def _send_message(
        self,
        text: str,
        reply_markup: Optional[InlineKeyboardMarkup] = None,
    ) -> None:
        """
        Coroutine that sends a message to Telegram.

        Args:
            text: Text to send in HTML format.
            reply_markup: Optional inline keyboard.
        """
        try:
            bot: Bot = self._app.bot
            await bot.send_message(
                chat_id=config.TELEGRAM_CHAT_ID,
                text=text,
                parse_mode="HTML",
                reply_markup=reply_markup,
            )
            logger.info("Telegram message sent.")
        except Exception as exc:
            logger.error("Telegram message send error: %s", exc, exc_info=True)

    # -- Run ------------------------------------------------------------------------

    def run(self) -> None:
        """
        Starts the bot and runs the polling loop.

        This method blocks; it must be called within a Thread.
        """
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)

        self._app = self._build_app()
        logger.info("Starting Telegram bot (polling mode)...")

        try:
            self._app.run_polling(
                allowed_updates=Update.ALL_TYPES,
                close_loop=False,
            )
        except Exception as exc:
            logger.error("Telegram bot crashed: %s", exc, exc_info=True)
        finally:
            logger.info("Telegram bot stopped.")
            if self._loop and not self._loop.is_closed():
                self._loop.close()


# -- BaseNotifier Compatibility Layer -----------------------------------------------

class TelegramNotifier(BaseNotifier):
    """
    Telegram notifier compatible with the BaseNotifier interface.

    Wraps SmartScaleBot to provide the BaseNotifier.send() interface.
    The notify_recommendation() factory function in main.py uses this class.
    """

    def __init__(self, bot_token: Optional[str] = None, chat_id: Optional[str] = None):
        """
        Args:
            bot_token: Telegram bot token (if None, reads from config).
            chat_id: Telegram chat ID (if None, reads from config).
        """
        super().__init__(name="telegram")
        self._bot_token = bot_token or config.TELEGRAM_BOT_TOKEN
        self._chat_id = chat_id or config.TELEGRAM_CHAT_ID
        self._bot: Optional[SmartScaleBot] = None

    def _ensure_bot(self) -> bool:
        """Creates SmartScaleBot if not yet created, and starts the event loop."""
        if self._bot is not None and self._bot._loop and self._bot._loop.is_running():
            return True
        try:
            self._bot = SmartScaleBot()
            # Create and start event loop in the background
            loop = asyncio.new_event_loop()
            self._bot._loop = loop
            self._bot._app = self._bot._build_app()
            threading.Thread(target=loop.run_forever, daemon=True, name="TelegramBotLoop").start()
            logger.info("TelegramNotifier: bot event loop started.")
            return True
        except Exception as exc:
            logger.error("Telegram bot could not be started: %s", exc)
            return False

    def send(self, message: str, buttons: Optional[List[Dict[str, str]]] = None) -> bool:
        """
        Sends the message to Telegram.

        Args:
            message: Message to send (HTML format).
            buttons: Optional button list (Telegram inline keyboard).

        Returns:
            True -> send successful, False -> error occurred.
        """
        if not self._enabled:
            logger.info("Telegram notifier is inactive, message not sent.")
            return False

        if not self._bot_token or not self._chat_id:
            logger.error("Telegram bot token or chat ID is not defined.")
            return False

        # If bot thread is running, send the message directly (no double formatting)
        if self._bot and self._bot._loop and self._bot._loop.is_running():
            try:
                asyncio.run_coroutine_threadsafe(
                    self._bot._send_message(message),
                    self._bot._loop,
                )
                return True
            except Exception as exc:
                logger.error("Telegram send error: %s", exc)
                return False

        logger.warning("Telegram bot event loop is not active, message could not be sent.")
        return False

    def format_metrics(self, metrics: Dict, recommendation: Dict) -> str:
        """
        Converts metric and recommendation data to Telegram HTML format.

        Args:
            metrics: Metric data.
            recommendation: AI recommendation response.

        Returns:
            Message string in HTML format.
        """
        return _format_message(metrics, recommendation)

"""
notifier/telegram_bot.py — SmartScale Telegram Bildirici

python-telegram-bot v20+ (async API) kullanır.
AI önerisini Telegram'a gönderir; scale_up/scale_down durumunda
inline "✅ Onayla" / "❌ Reddet" butonları ekler.
Kullanıcı Onayla'ya bastığında actions/vps_provider.py devreye girer.

Kullanım (main.py'den):
    bot = SmartScaleBot()
    asyncio.run(bot.run())          # Sonsuz polling döngüsü
    # veya arka planda:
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

# Onay bekleyen öneri (callback sırasında erişmek için)
# { "recommendation": dict, "metrics": dict }
_pending: Dict = {}
_pending_lock = threading.Lock()


# ── Mesaj Formatı ─────────────────────────────────────────────────────────────

def _format_message(metrics: Dict, rec: Dict) -> str:
    """
    AI önerisini okunabilir bir Telegram mesajına dönüştürür.

    Args:
        metrics: Toplanan metrik özeti (cpu_avg, ram_avg vb.).
        rec: AI'dan dönen öneri dict'i.

    Returns:
        HTML formatında Telegram mesajı.
    """
    action = rec.get("action", "no_action")
    confidence = rec.get("confidence", "low")
    reasoning = rec.get("reasoning", "-")
    pattern = rec.get("predicted_pattern") or "Tespit edilmedi"
    cost_impact = rec.get("estimated_monthly_cost_impact_usd", 0)
    recommended = rec.get("recommended_plan", config.CURRENT_PLAN_NAME)

    # Emoji'ler
    action_emoji = {"scale_up": "🔺", "scale_down": "🔻", "no_action": "✅"}.get(action, "❓")
    conf_emoji = {"high": "🟢", "medium": "🟡", "low": "🔴"}.get(confidence, "⚪")
    cost_sign = "+" if cost_impact > 0 else ""

    return (
        f"<b>🖥 SmartScale — Kaynak Analizi</b>\n\n"
        f"<b>Mevcut Plan:</b> {config.CURRENT_PLAN_NAME}\n"
        f"  CPU ort: <code>{metrics.get('cpu_avg', 0):.1f}%</code>  "
        f"maks: <code>{metrics.get('cpu_max', 0):.1f}%</code>\n"
        f"  RAM ort: <code>{metrics.get('ram_avg', 0):.1f}%</code>  "
        f"maks: <code>{metrics.get('ram_max', 0):.1f}%</code>\n\n"
        f"<b>{action_emoji} Öneri:</b> <code>{action}</code>\n"
        f"<b>{conf_emoji} Güven:</b> {confidence}\n"
        f"<b>📋 Gerekçe:</b> {reasoning}\n\n"
        f"<b>🔮 Öngörülen Pattern:</b> {pattern}\n"
        f"<b>💰 Tahmini Maliyet Etkisi:</b> {cost_sign}${cost_impact:.2f}/ay\n"
        f"<b>🎯 Önerilen Plan:</b> {recommended}"
    )


# ── Callback Handler ──────────────────────────────────────────────────────────

async def _handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Inline buton callback'lerini işler.

    "approve" → vps_provider.execute_action() çağrılır.
    "reject"  → Yalnızca log'lanır, işlem yapılmaz.

    Args:
        update: Telegram güncelleme nesnesi.
        context: Callback context.
    """
    query = update.callback_query
    await query.answer()

    with _pending_lock:
        pending_rec = _pending.get("recommendation")
        pending_metrics = _pending.get("metrics")

    if query.data == "approve":
        if pending_rec is None:
            await query.edit_message_text("⚠️ Onay bekleyen öneri bulunamadı.")
            return

        action = pending_rec.get("action", "no_action")
        recommended_plan = pending_rec.get("recommended_plan", "")

        await query.edit_message_text(
            f"⏳ Aksiyon uygulanıyor: <b>{action}</b> → <code>{recommended_plan}</code>\n"
            "Lütfen bekleyin...",
            parse_mode="HTML",
        )

        try:
            # Lazy import — döngüsel bağımlılığı önler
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
                f"✅ <b>Aksiyon tamamlandı</b>\n\n{result_msg}",
                parse_mode="HTML",
            )
            logger.info("Kullanıcı aksiyonu onayladı: %s", action)
        except Exception as exc:
            logger.error("execute_action hatası: %s", exc, exc_info=True)
            await query.edit_message_text(
                f"❌ Aksiyon sırasında hata oluştu:\n<code>{exc}</code>",
                parse_mode="HTML",
            )

    elif query.data == "reject":
        db_manager.insert_event(
            event_type="user_rejected",
            severity="info",
            raw_snapshot=pending_metrics or {},
            ai_comment=pending_rec,
            action_taken="Kullanıcı reddetti.",
        )
        await query.edit_message_text("❌ <b>Öneri reddedildi.</b> Herhangi bir işlem yapılmadı.", parse_mode="HTML")
        logger.info("Kullanıcı aksiyonu reddetti.")

    # Onaylanan/reddedilen öneriyi temizle
    with _pending_lock:
        _pending.clear()


# ── Bot Sınıfı ────────────────────────────────────────────────────────────────

class SmartScaleBot:
    """
    Telegram bot'unu kapsayan sınıf.

    main.py bu sınıfı bir arka plan thread'inde çalıştırır;
    metrik/analiz döngüsü ise başka bir thread'de yürür.
    Thread-safe iletişim için `send_recommendation` metodu
    asyncio event loop'una güvenli bir şekilde coroutine ekler.
    """

    def __init__(self):
        """Bot uygulamasını ve asyncio döngüsünü kurar."""
        if not config.TELEGRAM_BOT_TOKEN:
            raise ValueError("TELEGRAM_BOT_TOKEN .env dosyasında tanımlı değil.")
        if not config.TELEGRAM_CHAT_ID:
            raise ValueError("TELEGRAM_CHAT_ID .env dosyasında tanımlı değil.")

        self._app: Optional[Application] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def _build_app(self) -> Application:
        """Application nesnesini oluşturur ve handler'ları kaydeder."""
        app = ApplicationBuilder().token(config.TELEGRAM_BOT_TOKEN).build()
        app.add_handler(CallbackQueryHandler(_handle_callback))
        return app

    # ── Public: Öneri Gönder ──────────────────────────────────────────────────

    def send_recommendation(self, metrics: Dict, recommendation: Dict) -> None:
        """
        AI önerisini Telegram'a gönderir.

        Eğer action scale_up veya scale_down ise mesaja inline
        "✅ Onayla" / "❌ Reddet" butonları eklenir.

        Bu metod herhangi bir thread'den güvenle çağrılabilir.

        Args:
            metrics: Toplanan metrik özeti.
            recommendation: ai_client.get_ai_recommendation() çıktısı.
        """
        if self._loop is None or not self._loop.is_running():
            logger.warning("Bot döngüsü hazır değil; mesaj gönderilemedi.")
            return

        action = recommendation.get("action", "no_action")

        # Onay bekleyen öneriyi kaydet
        with _pending_lock:
            _pending["recommendation"] = recommendation
            _pending["metrics"] = metrics

        text = _format_message(metrics, recommendation)

        if action in ("scale_up", "scale_down"):
            keyboard = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("✅ Onayla", callback_data="approve"),
                    InlineKeyboardButton("❌ Reddet", callback_data="reject"),
                ]
            ])
        else:
            keyboard = None

        # Event loop'a coroutine ekle (thread-safe)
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
        Telegram'a mesaj gönderen coroutine.

        Args:
            text: HTML formatında gönderilecek metin.
            reply_markup: Opsiyonel inline klavye.
        """
        try:
            bot: Bot = self._app.bot
            await bot.send_message(
                chat_id=config.TELEGRAM_CHAT_ID,
                text=text,
                parse_mode="HTML",
                reply_markup=reply_markup,
            )
            logger.info("Telegram mesajı gönderildi.")
        except Exception as exc:
            logger.error("Telegram mesaj gönderme hatası: %s", exc, exc_info=True)

    # ── Çalıştırma ────────────────────────────────────────────────────────────

    def run(self) -> None:
        """
        Bot'u başlatır ve polling döngüsünü çalıştırır.

        Bu metod bloklar; bir Thread içinde çağrılmalıdır.
        """
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)

        self._app = self._build_app()
        logger.info("Telegram bot başlatılıyor (polling modu)...")

        try:
            self._app.run_polling(
                allowed_updates=Update.ALL_TYPES,
                close_loop=False,
            )
        except Exception as exc:
            logger.error("Telegram bot çöktü: %s", exc, exc_info=True)
        finally:
            logger.info("Telegram bot durduruldu.")
            if self._loop and not self._loop.is_closed():
                self._loop.close()


# ── BaseNotifier Uyumluluk Katmanı ──────────────────────────────────────────

class TelegramNotifier(BaseNotifier):
    """
    BaseNotifier arayüzüyle uyumlu Telegram bildiricisi.

    SmartScaleBot'u sararak BaseNotifier.send() arayüzünü sağlar.
    main.py'deki notify_recommendation() factory fonksiyonu bu sınıfı kullanır.
    """

    def __init__(self, bot_token: Optional[str] = None, chat_id: Optional[str] = None):
        """
        Args:
            bot_token: Telegram bot token (None ise config'den okunur).
            chat_id: Telegram chat ID (None ise config'den okunur).
        """
        super().__init__(name="telegram")
        self._bot_token = bot_token or config.TELEGRAM_BOT_TOKEN
        self._chat_id = chat_id or config.TELEGRAM_CHAT_ID
        self._bot: Optional[SmartScaleBot] = None

    def _ensure_bot(self) -> bool:
        """SmartScaleBot nesnesi oluşturulmamışsa oluşturur."""
        if self._bot is not None:
            return True
        try:
            self._bot = SmartScaleBot()
            return True
        except Exception as exc:
            logger.error("Telegram bot başlatılamadı: %s", exc)
            return False

    def send(self, message: str, buttons: Optional[List[Dict[str, str]]] = None) -> bool:
        """
        Mesajı Telegram'a gönderir.

        Args:
            message: Gönderilecek mesaj (HTML formatında).
            buttons: Opsiyonel buton listesi (Telegram inline keyboard).

        Returns:
            True → gönderim başarılı, False → hata oluştu.
        """
        if not self._enabled:
            logger.info("Telegram bildirici pasif, mesaj gönderilmedi.")
            return False

        if not self._bot_token or not self._chat_id:
            logger.error("Telegram bot token veya chat ID tanımlı değil.")
            return False

        # Bot thread'de çalışıyorsa send_recommendation kullan
        if self._bot and self._bot._loop and self._bot._loop.is_running():
            # SmartScaleBot zaten thread'de çalışıyor, doğrudan gönder
            try:
                recommendation = {"action": "no_action", "reasoning": message}
                self._bot.send_recommendation({}, recommendation)
                return True
            except Exception as exc:
                logger.error("Telegram gönderim hatası: %s", exc)
                return False

        # Bot thread'de çalışmıyorsa senkron gönderim dene
        logger.warning("Telegram bot event loop'u aktif değil, mesaj gönderilemedi.")
        return False

    def format_metrics(self, metrics: Dict, recommendation: Dict) -> str:
        """
        Metrik ve öneri verisini Telegram HTML formatına dönüştürür.

        Args:
            metrics: Metrik verisi.
            recommendation: AI öneri yanıtı.

        Returns:
            HTML formatında mesaj string'i.
        """
        return _format_message(metrics, recommendation)

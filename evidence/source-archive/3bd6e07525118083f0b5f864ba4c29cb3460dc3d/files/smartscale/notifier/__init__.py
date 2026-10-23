"""
notifier paketi — SmartScale Bildirim Modülleri

Bu paket birden fazla platform için bildirim gönderir:
- Telegram (varsayılan)
- Discord (webhook)
- Slack (webhook)

Kullanım:
    from notifier import create_notifier, notify_recommendation

    # Tekli bildirici
    notifier = create_notifier("discord")
    notifier.send("Merhaba!")

    # Çoklu bildirici (tümüne gönder)
    notify_recommendation(metrics, recommendation)
"""

import logging
from typing import Dict, List, Optional

import config
from notifier.base import BaseNotifier
from notifier.discord_bot import DiscordNotifier
from notifier.slack_bot import SlackNotifier

logger = logging.getLogger(__name__)


def create_notifier(provider: Optional[str] = None) -> BaseNotifier:
    """
    İstenen platform için bildirici oluşturur.

    Args:
        provider: "telegram", "discord", "slack" veya None (config'den oku).

    Returns:
        BaseNotifier alt sınıfı.

    Raises:
        ValueError: Tanınmayan provider.
    """
    if provider is None:
        provider = config.NOTIFICATION_PROVIDER.lower()

    if provider == "telegram":
        from notifier.telegram_bot import TelegramNotifier
        return TelegramNotifier(
            bot_token=config.TELEGRAM_BOT_TOKEN,
            chat_id=config.TELEGRAM_CHAT_ID,
        )

    elif provider == "discord":
        return DiscordNotifier(
            webhook_url=config.DISCORD_WEBHOOK_URL,
            bot_name=config.DISCORD_BOT_NAME,
        )

    elif provider == "slack":
        return SlackNotifier(
            webhook_url=config.SLACK_WEBHOOK_URL,
            channel=config.SLACK_CHANNEL or None,
        )

    else:
        raise ValueError(f"Bilinmeyen notification provider: '{provider}'. "
                         f"Geçerli: telegram, discord, slack")


def create_all_notifiers() -> List[BaseNotifier]:
    """
    Tüm aktif bildiricileri oluşturur.

    Returns:
        Aktif bildirici listesi (en az 1 tane).
    """
    notifiers = []

    # Telegram
    if config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID:
        from notifier.telegram_bot import TelegramNotifier
        notifiers.append(TelegramNotifier(
            bot_token=config.TELEGRAM_BOT_TOKEN,
            chat_id=config.TELEGRAM_CHAT_ID,
        ))

    # Discord
    if config.DISCORD_WEBHOOK_URL:
        notifiers.append(DiscordNotifier(
            webhook_url=config.DISCORD_WEBHOOK_URL,
            bot_name=config.DISCORD_BOT_NAME,
        ))

    # Slack
    if config.SLACK_WEBHOOK_URL:
        notifiers.append(SlackNotifier(
            webhook_url=config.SLACK_WEBHOOK_URL,
            channel=config.SLACK_CHANNEL or None,
        ))

    if not notifiers:
        logger.warning("Hiçbir bildirici yapılandırılmamış! .env dosyasını kontrol edin.")

    return notifiers


def notify_recommendation(
    metrics: Dict,
    recommendation: Dict,
    provider: Optional[str] = None,
) -> bool:
    """
    AI öneri sonucunu belirtilen platforma veya tüm platformlara gönderir.

    Args:
        metrics: Metrik verisi.
        recommendation: AI öneri yanıtı.
        provider: Tek platform ("telegram", "discord", "slack") veya None (tümüne).

    Returns:
        En az bir platforma başarıyla gönderildiyse True.
    """
    results = []

    if provider:
        # Tek platforma gönder
        try:
            notifier = create_notifier(provider)
            message = notifier.format_metrics(metrics, recommendation)
            success = notifier.send(message)
            results.append(success)
        except Exception as exc:
            logger.error("Bildirim gönderimi başarısız (%s): %s", provider, exc)
            results.append(False)
    else:
        # Tüm aktif platformlara gönder
        notifiers = create_all_notifiers()
        for notifier in notifiers:
            try:
                message = notifier.format_metrics(metrics, recommendation)
                success = notifier.send(message)
                results.append(success)
            except Exception as exc:
                logger.error("Bildirim gönderimi başarısız (%s): %s", notifier.name, exc)
                results.append(False)

    return any(results) if results else False


__all__ = [
    "BaseNotifier",
    "DiscordNotifier",
    "SlackNotifier",
    "create_notifier",
    "create_all_notifiers",
    "notify_recommendation",
]

"""
notifier/__init__.py — SmartScale Notification Modules

This package sends notifications to multiple platforms:
- Telegram (default)
- Discord (webhook)
- Slack (webhook)

Usage:
    from notifier import create_notifier, notify_recommendation

    # Single notifier
    notifier = create_notifier("discord")
    notifier.send("Hello!")

    # Multiple notifiers (send to all)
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
    Creates a notifier for the requested platform.

    Args:
        provider: "telegram", "discord", "slack" or None (read from config).

    Returns:
        BaseNotifier subclass.

    Raises:
        ValueError: Unknown provider.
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
        raise ValueError(f"Unknown notification provider: '{provider}'. "
                         f"Valid: telegram, discord, slack")


def create_all_notifiers() -> List[BaseNotifier]:
    """
    Creates all active notifiers.

    Returns:
        List of active notifiers (at least 1).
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
        logger.warning("No notifiers configured! Check your .env file.")

    return notifiers


def notify_recommendation(
    metrics: Dict,
    recommendation: Optional[Dict] = None,
    provider: Optional[str] = None,
) -> bool:
    """
    Sends the AI recommendation result to the specified platform or all platforms.

    Args:
        metrics: Metric data.
        recommendation: Pre-computed AI response (if None, expects an unformatted message).
        provider: Single platform ("telegram", "discord", "slack") or None (all).

    Returns:
        True if at least one platform was successfully sent.
    """
    results = []

    if provider:
        try:
            notifier = create_notifier(provider)
            if recommendation:
                message = notifier.format_metrics(metrics, recommendation)
            else:
                message = notifier.format_metrics(metrics, {})
            success = notifier.send(message)
            results.append(success)
        except Exception as exc:
            logger.error("Notification send failed (%s): %s", provider, exc)
            results.append(False)
    else:
        notifiers = create_all_notifiers()
        for notifier in notifiers:
            try:
                if recommendation:
                    message = notifier.format_metrics(metrics, recommendation)
                else:
                    message = notifier.format_metrics(metrics, {})
                success = notifier.send(message)
                results.append(success)
            except Exception as exc:
                logger.error("Notification send failed (%s): %s", notifier.name, exc)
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

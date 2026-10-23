"""
notifier/discord_bot.py — SmartScale Discord Notifier

Sends notifications via Discord Webhook.
Uses a webhook URL instead of a bot token (simpler setup).

Usage:
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/...")
    notifier.send("Server status changed!")
"""

import json
import logging
from typing import Any, Dict, List, Optional

import requests

from notifier.base import BaseNotifier

logger = logging.getLogger(__name__)


class DiscordNotifier(BaseNotifier):
    """
    Discord Webhook notifier.

    Sends requests to the Discord API via webhook URL.
    Supports inline buttons (interaction components).
    """

    def __init__(self, webhook_url: str, bot_name: str = "SmartScale"):
        """
        Args:
            webhook_url: Discord webhook URL.
            bot_name: Bot name (displayed name).
        """
        super().__init__(name="discord")
        self.webhook_url = webhook_url
        self.bot_name = bot_name

    def send(self, message: str, buttons: Optional[List[Dict[str, str]]] = None) -> bool:
        """
        Sends the message to Discord.

        Args:
            message: Message to send (Markdown format).
            buttons: Optional button list (Discord interaction components).

        Returns:
            True -> send successful, False -> error occurred.
        """
        if not self._enabled:
            logger.info("Discord notifier is inactive, message not sent.")
            return False

        if not self.webhook_url:
            logger.error("Discord webhook URL is not defined.")
            return False

        try:
            # Create embed
            embed = {
                "description": message,
                "color": 0x6C8EF5,  # Accent color
            }

            payload = {
                "username": self.bot_name,
                "embeds": [embed],
            }

            # Add buttons if present (Discord message components)
            if buttons:
                components = self._build_components(buttons)
                if components:
                    payload["components"] = components

            resp = requests.post(
                self.webhook_url,
                json=payload,
                timeout=10,
            )

            if resp.status_code in (200, 204):
                logger.info("Discord message sent successfully.")
                return True
            else:
                logger.error(
                    "Discord API error: HTTP %d — %s",
                    resp.status_code, resp.text[:200]
                )
                return False

        except requests.RequestException as exc:
            logger.error("Discord send error: %s", exc)
            return False
        except Exception as exc:
            logger.error("Discord unexpected error: %s", exc, exc_info=True)
            return False

    def _build_components(self, buttons: List[Dict[str, str]]) -> List[Dict]:
        """
        Builds Discord message components from a button list.

        Args:
            buttons: [{"text": "Approve", "callback_data": "approve"}, ...]

        Returns:
            List in Discord components format.
        """
        if not buttons:
            return []

        action_row = {
            "type": 1,  # ACTION_ROW
            "components": []
        }

        for btn in buttons:
            component = {
                "type": 2,  # BUTTON
                "label": btn.get("text", "Button"),
                "style": 1,  # PRIMARY (blue)
                "custom_id": btn.get("callback_data", "unknown"),
            }
            action_row["components"].append(component)

        return [action_row] if action_row["components"] else []


class DiscordWebhookTester:
    """
    Helper class to test Discord webhooks.

    Checks whether the webhook URL is valid.
    """

    @staticmethod
    def test_webhook(webhook_url: str) -> Dict[str, Any]:
        """
        Tests the webhook.

        Args:
            webhook_url: Webhook URL to test.

        Returns:
            {"success": bool, "message": str, "status_code": int}
        """
        try:
            payload = {
                "username": "SmartScale Test",
                "content": "🔧 SmartScale webhook test message — connection successful!",
            }

            resp = requests.post(
                webhook_url,
                json=payload,
                timeout=10,
            )

            if resp.status_code in (200, 204):
                return {
                    "success": True,
                    "message": "Webhook connection successful!",
                    "status_code": resp.status_code,
                }
            else:
                return {
                    "success": False,
                    "message": f"HTTP {resp.status_code}: {resp.text[:100]}",
                    "status_code": resp.status_code,
                }

        except requests.RequestException as exc:
            return {
                "success": False,
                "message": f"Connection error: {exc}",
                "status_code": 0,
            }

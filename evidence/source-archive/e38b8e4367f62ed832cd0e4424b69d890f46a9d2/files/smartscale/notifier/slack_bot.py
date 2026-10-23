"""
notifier/slack_bot.py — SmartScale Slack Notifier

Sends notifications via Slack Webhook.
Uses Incoming Webhook or Slack App Token.

Usage:
    notifier = SlackNotifier(webhook_url="https://hooks.slack.com/services/...")
    notifier.send("Server status changed!")
"""

import json
import logging
from typing import Any, Dict, List, Optional

import requests

from notifier.base import BaseNotifier

logger = logging.getLogger(__name__)


class SlackNotifier(BaseNotifier):
    """
    Slack Webhook notifier.

    Sends requests to the Slack API via webhook URL.
    Sends messages in Block Kit format.
    """

    def __init__(self, webhook_url: str, channel: Optional[str] = None):
        """
        Args:
            webhook_url: Slack webhook URL.
            channel: Channel name (optional, webhook uses its own channel).
        """
        super().__init__(name="slack")
        self.webhook_url = webhook_url
        self.channel = channel

    def send(self, message: str, buttons: Optional[List[Dict[str, str]]] = None) -> bool:
        """
        Sends the message to Slack.

        Args:
            message: Message to send (Markdown format).
            buttons: Optional button list.

        Returns:
            True -> send successful, False -> error occurred.
        """
        if not self._enabled:
            logger.info("Slack notifier is inactive, message not sent.")
            return False

        if not self.webhook_url:
            logger.error("Slack webhook URL is not defined.")
            return False

        try:
            # Build Block Kit
            blocks = self._build_blocks(message, buttons)

            payload = {
                "text": message,  # Fallback (if blocks fail to load)
                "blocks": blocks,
            }

            if self.channel:
                payload["channel"] = self.channel

            resp = requests.post(
                self.webhook_url,
                json=payload,
                timeout=10,
            )

            if resp.status_code == 200 and resp.text == "ok":
                logger.info("Slack message sent successfully.")
                return True
            else:
                logger.error(
                    "Slack API error: HTTP %d — %s",
                    resp.status_code, resp.text[:200]
                )
                return False

        except requests.RequestException as exc:
            logger.error("Slack send error: %s", exc)
            return False
        except Exception as exc:
            logger.error("Slack unexpected error: %s", exc, exc_info=True)
            return False

    def _build_blocks(self, message: str, buttons: Optional[List[Dict[str, str]]] = None) -> List[Dict]:
        """
        Builds Slack Block Kit from message and buttons.

        Args:
            message: Message content.
            buttons: Button list.

        Returns:
            List in Slack blocks format.
        """
        blocks = []

        # Main message section
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": message,
            }
        })

        # Divider
        blocks.append({"type": "divider"})

        # Add buttons if present
        if buttons:
            actions = {
                "type": "actions",
                "elements": []
            }

            for btn in buttons:
                element = {
                    "type": "button",
                    "text": {
                        "type": "plain_text",
                        "text": btn.get("text", "Button"),
                    },
                    "value": btn.get("callback_data", "unknown"),
                    "action_id": btn.get("callback_data", "unknown"),
                }
                actions["elements"].append(element)

            if actions["elements"]:
                blocks.append(actions)

        return blocks


class SlackWebhookTester:
    """
    Helper class to test Slack webhooks.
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
                "text": "🔧 SmartScale webhook test message — connection successful!",
            }

            resp = requests.post(
                webhook_url,
                json=payload,
                timeout=10,
            )

            if resp.status_code == 200 and resp.text == "ok":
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

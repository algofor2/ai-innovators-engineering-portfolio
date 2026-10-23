"""
notifier/slack_bot.py — SmartScale Slack Bildirici

Slack Webhook ile bildirim gönderir.
Incoming Webhook veya Slack App Token kullanır.

Kullanım:
    notifier = SlackNotifier(webhook_url="https://hooks.slack.com/services/...")
    notifier.send("Sunucu durumu değişti!")
"""

import json
import logging
from typing import Any, Dict, List, Optional

import requests

from notifier.base import BaseNotifier

logger = logging.getLogger(__name__)


class SlackNotifier(BaseNotifier):
    """
    Slack Webhook bildiricisi.

    Slack API'sine webhook URL'i üzerinden istek atar.
    Block Kit formatında mesaj gönderir.
    """

    def __init__(self, webhook_url: str, channel: Optional[str] = None):
        """
        Args:
            webhook_url: Slack webhook URL'i.
            channel: Kanal adı (opsiyonel, webhook'un kendi kanalını kullanır).
        """
        super().__init__(name="slack")
        self.webhook_url = webhook_url
        self.channel = channel

    def send(self, message: str, buttons: Optional[List[Dict[str, str]]] = None) -> bool:
        """
        Mesajı Slack'e gönderir.

        Args:
            message: Gönderilecek mesaj (Markdown formatında).
            buttons: Opsiyonel buton listesi.

        Returns:
            True → gönderim başarılı, False → hata oluştu.
        """
        if not self._enabled:
            logger.info("Slack bildirici pasif, mesaj gönderilmedi.")
            return False

        if not self.webhook_url:
            logger.error("Slack webhook URL'i tanımlı değil.")
            return False

        try:
            # Block Kit oluştur
            blocks = self._build_blocks(message, buttons)

            payload = {
                "text": message,  # Fallback (block yüklenemezse)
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
                logger.info("Slack mesajı başarıyla gönderildi.")
                return True
            else:
                logger.error(
                    "Slack API hatası: HTTP %d — %s",
                    resp.status_code, resp.text[:200]
                )
                return False

        except requests.RequestException as exc:
            logger.error("Slack gönderim hatası: %s", exc)
            return False
        except Exception as exc:
            logger.error("Slack beklenmedik hata: %s", exc, exc_info=True)
            return False

    def _build_blocks(self, message: str, buttons: Optional[List[Dict[str, str]]] = None) -> List[Dict]:
        """
        Mesaj ve butonlardan Slack Block Kit oluşturur.

        Args:
            message: Mesaj içeriği.
            buttons: Buton listesi.

        Returns:
            Slack blocks formatında liste.
        """
        blocks = []

        # Ana mesaj section
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": message,
            }
        })

        # Divider
        blocks.append({"type": "divider"})

        # Butonlar varsa ekle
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
    Slack webhook'unu test eden yardımcı sınıf.
    """

    @staticmethod
    def test_webhook(webhook_url: str) -> Dict[str, Any]:
        """
        Webhook'u test eder.

        Args:
            webhook_url: Test edilecek webhook URL'i.

        Returns:
            {"success": bool, "message": str, "status_code": int}
        """
        try:
            payload = {
                "text": "🔧 SmartScale webhook test mesajı — bağlantı başarılı!",
            }

            resp = requests.post(
                webhook_url,
                json=payload,
                timeout=10,
            )

            if resp.status_code == 200 and resp.text == "ok":
                return {
                    "success": True,
                    "message": "Webhook bağlantısı başarılı!",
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
                "message": f"Bağlantı hatası: {exc}",
                "status_code": 0,
            }

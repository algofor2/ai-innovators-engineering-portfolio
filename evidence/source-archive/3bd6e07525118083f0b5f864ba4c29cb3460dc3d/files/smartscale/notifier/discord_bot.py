"""
notifier/discord_bot.py — SmartScale Discord Bildirici

Discord Webhook ile bildirim gönderir.
Bot token yerine webhook URL'i kullanır (daha basit kurulum).

Kullanım:
    notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/...")
    notifier.send("Sunucu durumu değişti!")
"""

import json
import logging
from typing import Any, Dict, List, Optional

import requests

from notifier.base import BaseNotifier

logger = logging.getLogger(__name__)


class DiscordNotifier(BaseNotifier):
    """
    Discord Webhook bildiricisi.

    Discord API'sine webhook URL'i üzerinden istek atar.
    Inline buton destekler (interaction components).
    """

    def __init__(self, webhook_url: str, bot_name: str = "SmartScale"):
        """
        Args:
            webhook_url: Discord webhook URL'i.
            bot_name: Bot adı (görünür isim).
        """
        super().__init__(name="discord")
        self.webhook_url = webhook_url
        self.bot_name = bot_name

    def send(self, message: str, buttons: Optional[List[Dict[str, str]]] = None) -> bool:
        """
        Mesajı Discord'a gönderir.

        Args:
            message: Gönderilecek mesaj (Markdown formatında).
            buttons: Opsiyonel buton listesi (Discord interaction components).

        Returns:
            True → gönderim başarılı, False → hata oluştu.
        """
        if not self._enabled:
            logger.info("Discord bildirici pasif, mesaj gönderilmedi.")
            return False

        if not self.webhook_url:
            logger.error("Discord webhook URL'i tanımlı değil.")
            return False

        try:
            # Embed oluştur
            embed = {
                "description": message,
                "color": 0x6C8EF5,  # Accent rengi
            }

            payload = {
                "username": self.bot_name,
                "embeds": [embed],
            }

            # Butonlar varsa ekle (Discord message components)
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
                logger.info("Discord mesajı başarıyla gönderildi.")
                return True
            else:
                logger.error(
                    "Discord API hatası: HTTP %d — %s",
                    resp.status_code, resp.text[:200]
                )
                return False

        except requests.RequestException as exc:
            logger.error("Discord gönderim hatası: %s", exc)
            return False
        except Exception as exc:
            logger.error("Discord beklenmedik hata: %s", exc, exc_info=True)
            return False

    def _build_components(self, buttons: List[Dict[str, str]]) -> List[Dict]:
        """
        Buton listesinden Discord message components oluşturur.

        Args:
            buttons: [{"text": "Onayla", "callback_data": "approve"}, ...]

        Returns:
            Discord components formatında liste.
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
                "style": 1,  # PRIMARY (mavi)
                "custom_id": btn.get("callback_data", "unknown"),
            }
            action_row["components"].append(component)

        return [action_row] if action_row["components"] else []


class DiscordWebhookTester:
    """
    Discord webhook'unu test eden yardımcı sınıf.

    Webhook URL'inin geçerli olup olmadığını kontrol eder.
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
                "username": "SmartScale Test",
                "content": "🔧 SmartScale webhook test mesajı — bağlantı başarılı!",
            }

            resp = requests.post(
                webhook_url,
                json=payload,
                timeout=10,
            )

            if resp.status_code in (200, 204):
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

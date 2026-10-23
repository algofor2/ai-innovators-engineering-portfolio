"""
notifier/base.py — SmartScale Bildirici Soyut Sınıfı

Tüm bildirici modülleri (Telegram, Discord, Slack) için ortak arayüz tanımlar.
Yeni bir platform eklemek için bu sınıfı miras alıp `send()` metodunu implemente edin.
"""

import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class BaseNotifier(ABC):
    """
    Tüm bildiriciler için soyut temel sınıf.

    Yeni bir bildirici eklemek için:
        1. Bu sınıftan miras al
        2. `send()` metodunu implemente et
        3. `send_with_buttons()` metodunu opsiyonel olarak override et

    Example:
        class MyNotifier(BaseNotifier):
            def send(self, message, buttons=None):
                # Implement et
                pass
    """

    def __init__(self, name: str):
        """
        Args:
            name: Bildirici adı (log mesajları için kullanılır).
        """
        self.name = name
        self._enabled = True

    @property
    def enabled(self) -> bool:
        """Bildiricinin aktif olup olmadığını döndürür."""
        return self._enabled

    @enabled.setter
    def enabled(self, value: bool) -> None:
        """Bildiriciyi aktif/pasif yapar."""
        self._enabled = value
        logger.info("%s bildirici %s olarak ayarlandı.", self.name, "aktif" if value else "pasif")

    @abstractmethod
    def send(self, message: str, buttons: Optional[List[Dict[str, str]]] = None) -> bool:
        """
        Mesajı ilgili platforma gönderir.

        Args:
            message: Gönderilecek mesaj (HTML veya Markdown formatında).
            buttons: Opsiyonel buton listesi. Her buton dict'i:
                     {"text": "Buton Metni", "callback_data": "data"}

        Returns:
            True → gönderim başarılı, False → hata oluştu.
        """
        pass

    def send_with_buttons(self, message: str, buttons: List[Dict[str, str]]) -> bool:
        """
        Butonlu mesaj gönderir. Varsayılan olarak `send()`'i çağırır.

        Platform desteklemiyorsa butonları atlar, sadece mesajı gönderir.

        Args:
            message: Gönderilecek mesaj.
            buttons: Buton listesi.

        Returns:
            True → başarılı, False → hata.
        """
        return self.send(message, buttons)

    def format_metrics(self, metrics: Dict, recommendation: Dict) -> str:
        """
        Metrik ve öneri verisini platforma uygun formata dönüştürür.

        Alt sınıflar bu metodu override ederek kendi formatlarını oluşturabilir.

        Args:
            metrics: Metrik verisi.
            recommendation: AI öneri yanıtı.

        Returns:
            Formatlanmış mesaj string'i.
        """
        action = recommendation.get("action", "no_action")
        confidence = recommendation.get("confidence", "low")
        reasoning = recommendation.get("reasoning", "-")
        pattern = recommendation.get("predicted_pattern") or "Tespit edilmedi"
        cost_impact = recommendation.get("estimated_monthly_cost_impact_usd", 0)
        recommended = recommendation.get("recommended_plan", "Mevcut plan")

        action_emoji = {"scale_up": "🔺", "scale_down": "🔻", "no_action": "✅"}.get(action, "❓")
        conf_emoji = {"high": "🟢", "medium": "🟡", "low": "🔴"}.get(confidence, "⚪")
        cost_sign = "+" if cost_impact > 0 else ""

        return (
            f"**🖥 SmartScale — Kaynak Analizi**\n\n"
            f"**CPU:** {metrics.get('cpu_avg', 0):.1f}% (maks: {metrics.get('cpu_max', 0):.1f}%)\n"
            f"**RAM:** {metrics.get('ram_avg', 0):.1f}% (maks: {metrics.get('ram_max', 0):.1f}%)\n\n"
            f"{action_emoji} **Öneri:** `{action}`\n"
            f"{conf_emoji} **Güven:** {confidence}\n"
            f"**Gerekçe:** {reasoning}\n\n"
            f"**Pattern:** {pattern}\n"
            f"**Maliyet Etkisi:** {cost_sign}${cost_impact:.2f}/ay\n"
            f"**Önerilen Plan:** {recommended}"
        )

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(name='{self.name}', enabled={self._enabled})>"

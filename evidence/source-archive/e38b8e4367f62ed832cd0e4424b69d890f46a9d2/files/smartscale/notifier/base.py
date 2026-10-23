"""
notifier/base.py — SmartScale Notifier Abstract Class

Defines the common interface for all notifier modules (Telegram, Discord, Slack).
To add a new platform, inherit from this class and implement the `send()` method.
"""

import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class BaseNotifier(ABC):
    """
    Abstract base class for all notifiers.

    To add a new notifier:
        1. Inherit from this class
        2. Implement the `send()` method
        3. Optionally override the `send_with_buttons()` method

    Example:
        class MyNotifier(BaseNotifier):
            def send(self, message, buttons=None):
                # Implement
                pass
    """

    def __init__(self, name: str):
        """
        Args:
            name: Notifier name (used in log messages).
        """
        self.name = name
        self._enabled = True

    @property
    def enabled(self) -> bool:
        """Returns whether the notifier is active."""
        return self._enabled

    @enabled.setter
    def enabled(self, value: bool) -> None:
        """Enables or disables the notifier."""
        self._enabled = value
        logger.info("%s notifier set to %s.", self.name, "active" if value else "inactive")

    @abstractmethod
    def send(self, message: str, buttons: Optional[List[Dict[str, str]]] = None) -> bool:
        """
        Sends the message to the respective platform.

        Args:
            message: Message to send (HTML or Markdown format).
            buttons: Optional button list. Each button dict:
                     {"text": "Button Text", "callback_data": "data"}

        Returns:
            True -> send successful, False -> error occurred.
        """
        pass

    def send_with_buttons(self, message: str, buttons: List[Dict[str, str]]) -> bool:
        """
        Sends a message with buttons. Calls `send()` by default.

        If the platform doesn't support buttons, skips them and sends only the message.

        Args:
            message: Message to send.
            buttons: Button list.

        Returns:
            True -> successful, False -> error.
        """
        return self.send(message, buttons)

    def format_metrics(self, metrics: Dict, recommendation: Dict) -> str:
        """
        Converts metric and recommendation data to a platform-appropriate format.

        Subclasses can override this method to create their own format.

        Args:
            metrics: Metric data.
            recommendation: AI recommendation response.

        Returns:
            Formatted message string.
        """
        action = recommendation.get("action", "no_action")
        confidence = recommendation.get("confidence", "low")
        reasoning = recommendation.get("reasoning", "-")
        pattern = recommendation.get("predicted_pattern") or "Not detected"
        cost_impact = recommendation.get("estimated_monthly_cost_impact_usd", 0)
        recommended = recommendation.get("recommended_plan", "Current plan")

        action_emoji = {"scale_up": "🔺", "scale_down": "🔻", "no_action": "✅"}.get(action, "❓")
        conf_emoji = {"high": "🟢", "medium": "🟡", "low": "🔴"}.get(confidence, "⚪")
        cost_sign = "+" if cost_impact > 0 else ""

        return (
            f"**🖥 SmartScale — Resource Analysis**\n\n"
            f"**CPU:** {metrics.get('cpu_avg', 0):.1f}% (max: {metrics.get('cpu_max', 0):.1f}%)\n"
            f"**RAM:** {metrics.get('ram_avg', 0):.1f}% (max: {metrics.get('ram_max', 0):.1f}%)\n\n"
            f"{action_emoji} **Recommendation:** `{action}`\n"
            f"{conf_emoji} **Confidence:** {confidence}\n"
            f"**Rationale:** {reasoning}\n\n"
            f"**Pattern:** {pattern}\n"
            f"**Cost Impact:** {cost_sign}${cost_impact:.2f}/mo\n"
            f"**Recommended Plan:** {recommended}"
        )

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(name='{self.name}', enabled={self._enabled})>"

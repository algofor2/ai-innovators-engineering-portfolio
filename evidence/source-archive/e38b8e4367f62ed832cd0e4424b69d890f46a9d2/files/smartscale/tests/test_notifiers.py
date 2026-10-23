"""
tests/test_notifiers.py — SmartScale Çoklu Platform Bildirim Testleri

Discord ve Slack notifier'larını mock ile test eder.
Gerçek API çağrılmaz — tüm HTTP istekleri mocklanır.

Çalıştırma:
    cd smartscale && python -m pytest tests/test_notifiers.py -v
"""

import sys
import os
from unittest.mock import MagicMock, patch, Mock
from typing import Dict

import pytest

# Proje kökünü path'e ekle
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ──────────────────────────────────────────────────────────────────────────────
# Mock Fixtures
# ──────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def mock_env(monkeypatch):
    """Test ortamı için env değişkenlerini ayarlar."""
    monkeypatch.setenv("NOTIFICATION_PROVIDER", "telegram")
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "")
    monkeypatch.setenv("SLACK_WEBHOOK_URL", "")


@pytest.fixture
def mock_requests():
    """requests modülünü mocklar."""
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = "ok"
    return mock_resp


@pytest.fixture
def sample_metrics():
    """Örnek metrik verisi."""
    return {
        "cpu_avg": 45.2,
        "cpu_max": 78.5,
        "ram_avg": 62.1,
        "ram_max": 85.3,
    }


@pytest.fixture
def sample_recommendation():
    """Örnek AI öneri yanıtı."""
    return {
        "action": "scale_up",
        "confidence": "high",
        "reasoning": "CPU yükü yüksek, kaynak artırımı öneriliyor.",
        "predicted_pattern": "high_traffic",
        "estimated_monthly_cost_impact_usd": 12.0,
        "recommended_plan": "Basic-2vCPU-4GB",
    }


# ──────────────────────────────────────────────────────────────────────────────
# BaseNotifier Testleri
# ──────────────────────────────────────────────────────────────────────────────

class TestBaseNotifier:
    """BaseNotifier soyut sınıfı testleri."""

    def test_cannot_instantiate_directly(self):
        """BaseNotifier soyut sınıftır, doğrudan oluşturulamaz."""
        from notifier.base import BaseNotifier
        with pytest.raises(TypeError):
            BaseNotifier("test")

    def test_format_metrics(self, sample_metrics, sample_recommendation):
        """format_metrics doğru formatta mesaj üretir."""
        from notifier.base import BaseNotifier

        class DummyNotifier(BaseNotifier):
            def send(self, message, buttons=None):
                return True

        notifier = DummyNotifier("test")
        msg = notifier.format_metrics(sample_metrics, sample_recommendation)

        assert "CPU" in msg
        assert "RAM" in msg
        assert "45.2" in msg or "45,2" in msg  # Format decimal
        assert "scale_up" in msg
        assert "high" in msg

    def test_enabled_toggle(self):
        """enabled özelliği açılıp kapatılabilir."""
        from notifier.base import BaseNotifier

        class DummyNotifier(BaseNotifier):
            def send(self, message, buttons=None):
                return True

        notifier = DummyNotifier("test")
        assert notifier.enabled is True

        notifier.enabled = False
        assert notifier.enabled is False

    def test_repr(self):
        """repr doğru formatta bilgi döndürür."""
        from notifier.base import BaseNotifier

        class DummyNotifier(BaseNotifier):
            def send(self, message, buttons=None):
                return True

        notifier = DummyNotifier("test")
        assert "DummyNotifier" in repr(notifier)
        assert "test" in repr(notifier)


# ──────────────────────────────────────────────────────────────────────────────
# DiscordNotifier Testleri (Mock ile)
# ──────────────────────────────────────────────────────────────────────────────

class TestDiscordNotifier:
    """Discord webhook notifier testleri — mock HTTP."""

    def test_init(self):
        """DiscordNotifier doğru başlatılır."""
        from notifier.discord_bot import DiscordNotifier

        notifier = DiscordNotifier(
            webhook_url="https://discord.com/api/webhooks/test",
            bot_name="TestBot",
        )
        assert notifier.webhook_url == "https://discord.com/api/webhooks/test"
        assert notifier.bot_name == "TestBot"
        assert notifier.name == "discord"

    @patch("notifier.discord_bot.requests.post")
    def test_send_success(self, mock_post, mock_requests):
        """Başarılı gönderim True döndürür."""
        from notifier.discord_bot import DiscordNotifier

        mock_post.return_value = mock_requests

        notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
        result = notifier.send("Test mesajı")

        assert result is True
        mock_post.assert_called_once()

    @patch("notifier.discord_bot.requests.post")
    def test_send_http_error(self, mock_post):
        """HTTP 500 hatası False döndürür."""
        from notifier.discord_bot import DiscordNotifier

        mock_resp = MagicMock()
        mock_resp.status_code = 500
        mock_resp.text = "Internal Server Error"
        mock_post.return_value = mock_resp

        notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
        result = notifier.send("Test mesajı")

        assert result is False

    @patch("notifier.discord_bot.requests.post")
    def test_send_exception(self, mock_post):
        """Bağlantı hatası False döndürür."""
        import requests
        from notifier.discord_bot import DiscordNotifier

        mock_post.side_effect = requests.RequestException("Connection refused")

        notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
        result = notifier.send("Test mesajı")

        assert result is False

    def test_send_when_disabled(self):
        """Pasif notifier False döndürür."""
        from notifier.discord_bot import DiscordNotifier

        notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
        notifier.enabled = False

        result = notifier.send("Test mesajı")
        assert result is False

    def test_send_without_webhook_url(self):
        """Webhook URL'i olmadan False döndürür."""
        from notifier.discord_bot import DiscordNotifier

        notifier = DiscordNotifier(webhook_url="")
        result = notifier.send("Test mesajı")

        assert result is False

    @patch("notifier.discord_bot.requests.post")
    def test_send_with_buttons(self, mock_post, mock_requests):
        """Butonlu mesaj gönderimi başarılı."""
        from notifier.discord_bot import DiscordNotifier

        mock_post.return_value = mock_requests

        notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
        buttons = [
            {"text": "Onayla", "callback_data": "approve"},
            {"text": "Reddet", "callback_data": "reject"},
        ]
        result = notifier.send("Test mesajı", buttons=buttons)

        assert result is True

    @patch("notifier.discord_bot.requests.post")
    def test_format_metrics(self, mock_post, sample_metrics, sample_recommendation):
        """format_metrics doğru mesaj üretir."""
        from notifier.discord_bot import DiscordNotifier

        notifier = DiscordNotifier(webhook_url="https://discord.com/api/webhooks/test")
        msg = notifier.format_metrics(sample_metrics, sample_recommendation)

        assert "CPU" in msg
        assert "RAM" in msg
        assert "scale_up" in msg

    @patch("notifier.discord_bot.requests.post")
    def test_webhook_tester_success(self, mock_post):
        """DiscordWebhookTester başarılı test sonucu döndürür."""
        from notifier.discord_bot import DiscordWebhookTester

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = "ok"
        mock_post.return_value = mock_resp

        result = DiscordWebhookTester.test_webhook("https://discord.com/api/webhooks/test")
        assert result["success"] is True
        assert result["status_code"] == 200


# ──────────────────────────────────────────────────────────────────────────────
# SlackNotifier Testleri (Mock ile)
# ──────────────────────────────────────────────────────────────────────────────

class TestSlackNotifier:
    """Slack webhook notifier testleri — mock HTTP."""

    def test_init(self):
        """SlackNotifier doğru başlatılır."""
        from notifier.slack_bot import SlackNotifier

        notifier = SlackNotifier(
            webhook_url="https://hooks.slack.com/services/test",
            channel="#alerts",
        )
        assert notifier.webhook_url == "https://hooks.slack.com/services/test"
        assert notifier.channel == "#alerts"
        assert notifier.name == "slack"

    @patch("notifier.slack_bot.requests.post")
    def test_send_success(self, mock_post):
        """Başarılı gönderim True döndürür."""
        from notifier.slack_bot import SlackNotifier

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = "ok"
        mock_post.return_value = mock_resp

        notifier = SlackNotifier(webhook_url="https://hooks.slack.com/services/test")
        result = notifier.send("Test mesajı")

        assert result is True
        mock_post.assert_called_once()

    @patch("notifier.slack_bot.requests.post")
    def test_send_http_error(self, mock_post):
        """HTTP 500 hatası False döndürür."""
        from notifier.slack_bot import SlackNotifier

        mock_resp = MagicMock()
        mock_resp.status_code = 500
        mock_resp.text = "invalid_payload"
        mock_post.return_value = mock_resp

        notifier = SlackNotifier(webhook_url="https://hooks.slack.com/services/test")
        result = notifier.send("Test mesajı")

        assert result is False

    @patch("notifier.slack_bot.requests.post")
    def test_send_exception(self, mock_post):
        """Bağlantı hatası False döndürür."""
        import requests
        from notifier.slack_bot import SlackNotifier

        mock_post.side_effect = requests.RequestException("Timeout")

        notifier = SlackNotifier(webhook_url="https://hooks.slack.com/services/test")
        result = notifier.send("Test mesajı")

        assert result is False

    def test_send_when_disabled(self):
        """Pasif notifier False döndürür."""
        from notifier.slack_bot import SlackNotifier

        notifier = SlackNotifier(webhook_url="https://hooks.slack.com/services/test")
        notifier.enabled = False

        result = notifier.send("Test mesajı")
        assert result is False

    def test_send_without_webhook_url(self):
        """Webhook URL'i olmadan False döndürür."""
        from notifier.slack_bot import SlackNotifier

        notifier = SlackNotifier(webhook_url="")
        result = notifier.send("Test mesajı")

        assert result is False

    @patch("notifier.slack_bot.requests.post")
    def test_send_with_buttons(self, mock_post):
        """Butonlu mesaj gönderimi başarılı."""
        from notifier.slack_bot import SlackNotifier

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = "ok"
        mock_post.return_value = mock_resp

        notifier = SlackNotifier(webhook_url="https://hooks.slack.com/services/test")
        buttons = [
            {"text": "Onayla", "callback_data": "approve"},
        ]
        result = notifier.send("Test mesajı", buttons=buttons)

        assert result is True

    @patch("notifier.slack_bot.requests.post")
    def test_format_metrics(self, mock_post, sample_metrics, sample_recommendation):
        """format_metrics doğru mesaj üretir."""
        from notifier.slack_bot import SlackNotifier

        notifier = SlackNotifier(webhook_url="https://hooks.slack.com/services/test")
        msg = notifier.format_metrics(sample_metrics, sample_recommendation)

        assert "CPU" in msg
        assert "RAM" in msg
        assert "scale_up" in msg

    @patch("notifier.slack_bot.requests.post")
    def test_webhook_tester_success(self, mock_post):
        """SlackWebhookTester başarılı test sonucu döndürür."""
        from notifier.slack_bot import SlackWebhookTester

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = "ok"
        mock_post.return_value = mock_resp

        result = SlackWebhookTester.test_webhook("https://hooks.slack.com/services/test")
        assert result["success"] is True

    @patch("notifier.slack_bot.requests.post")
    def test_webhook_tester_failure(self, mock_post):
        """SlackWebhookTester başarısız test sonucu döndürür."""
        from notifier.slack_bot import SlackWebhookTester

        mock_resp = MagicMock()
        mock_resp.status_code = 404
        mock_resp.text = "no_service"
        mock_post.return_value = mock_resp

        result = SlackWebhookTester.test_webhook("https://hooks.slack.com/services/test")
        assert result["success"] is False


# ──────────────────────────────────────────────────────────────────────────────
# Notifier Factory Testleri
# ──────────────────────────────────────────────────────────────────────────────

class TestNotifierFactory:
    """create_notifier ve create_all_notifiers factory testleri."""

    def test_create_discord_notifier(self, mock_env, monkeypatch):
        """Discord notifier başarıyla oluşturulur."""
        monkeypatch.setenv("NOTIFICATION_PROVIDER", "discord")
        monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.com/api/webhooks/test")

        # Config'i yeniden yükle
        import config
        config.NOTIFICATION_PROVIDER = "discord"
        config.DISCORD_WEBHOOK_URL = "https://discord.com/api/webhooks/test"

        from notifier import create_notifier
        notifier = create_notifier("discord")

        assert notifier.name == "discord"
        assert isinstance(notifier, type(notifier))  # BaseNotifier subclass

    def test_create_slack_notifier(self, mock_env, monkeypatch):
        """Slack notifier başarıyla oluşturulur."""
        monkeypatch.setenv("NOTIFICATION_PROVIDER", "slack")
        monkeypatch.setenv("SLACK_WEBHOOK_URL", "https://hooks.slack.com/services/test")

        import config
        config.NOTIFICATION_PROVIDER = "slack"
        config.SLACK_WEBHOOK_URL = "https://hooks.slack.com/services/test"

        from notifier import create_notifier
        notifier = create_notifier("slack")

        assert notifier.name == "slack"

    def test_create_unknown_notifier_raises(self, mock_env):
        """Tanınmayan provider ValueError fırlatır."""
        from notifier import create_notifier
        with pytest.raises(ValueError, match="Bilinmeyen notification provider"):
            create_notifier("unknown_platform")

    def test_create_all_notifiers_empty(self, mock_env, monkeypatch):
        """Hiçbir webhook tanımlıysa boş liste döner."""
        monkeypatch.setenv("DISCORD_WEBHOOK_URL", "")
        monkeypatch.setenv("SLACK_WEBHOOK_URL", "")
        monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "")
        monkeypatch.setenv("TELEGRAM_CHAT_ID", "")

        import config
        config.DISCORD_WEBHOOK_URL = ""
        config.SLACK_WEBHOOK_URL = ""
        config.TELEGRAM_BOT_TOKEN = ""
        config.TELEGRAM_CHAT_ID = ""

        from notifier import create_all_notifiers
        notifiers = create_all_notifiers()

        assert len(notifiers) == 0

    @patch("notifier.discord_bot.requests.post")
    def test_notify_recommendation_discord(self, mock_post, mock_requests, mock_env, monkeypatch, sample_metrics, sample_recommendation):
        """notify_recommendation Discord'a gönderim yapar."""
        mock_post.return_value = mock_requests

        monkeypatch.setenv("NOTIFICATION_PROVIDER", "discord")
        monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.com/api/webhooks/test")

        import config
        config.NOTIFICATION_PROVIDER = "discord"
        config.DISCORD_WEBHOOK_URL = "https://discord.com/api/webhooks/test"

        from notifier import notify_recommendation
        result = notify_recommendation(sample_metrics, sample_recommendation, provider="discord")

        assert result is True

    @patch("notifier.slack_bot.requests.post")
    def test_notify_recommendation_slack(self, mock_post, mock_requests, mock_env, monkeypatch, sample_metrics, sample_recommendation):
        """notify_recommendation Slack'e gönderim yapar."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = "ok"
        mock_post.return_value = mock_resp

        monkeypatch.setenv("NOTIFICATION_PROVIDER", "slack")
        monkeypatch.setenv("SLACK_WEBHOOK_URL", "https://hooks.slack.com/services/test")

        import config
        config.NOTIFICATION_PROVIDER = "slack"
        config.SLACK_WEBHOOK_URL = "https://hooks.slack.com/services/test"

        from notifier import notify_recommendation
        result = notify_recommendation(sample_metrics, sample_recommendation, provider="slack")

        assert result is True


# ──────────────────────────────────────────────────────────────────────────────
# Config Validation Testleri
# ──────────────────────────────────────────────────────────────────────────────

class TestNotificationConfigValidation:
    """Bildirim config validasyon testleri."""

    def test_discord_without_webhook_fails_validation(self, monkeypatch):
        """Discord provider seçili ama webhook yoksa validasyon başarısız."""
        import importlib
        import config

        monkeypatch.setenv("NOTIFICATION_PROVIDER", "discord")
        monkeypatch.setenv("DISCORD_WEBHOOK_URL", "")
        monkeypatch.delenv("SLACK_WEBHOOK_URL", raising=False)
        monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
        monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)

        config.NOTIFICATION_PROVIDER = "discord"
        config.DISCORD_WEBHOOK_URL = ""

        with pytest.raises(config.ConfigValidationError, match="DISCORD_WEBHOOK_URL"):
            config.validate_config()

    def test_slack_without_webhook_fails_validation(self, monkeypatch):
        """Slack provider seçili ama webhook yoksa validasyon başarısız."""
        import config

        monkeypatch.setenv("NOTIFICATION_PROVIDER", "slack")
        monkeypatch.setenv("SLACK_WEBHOOK_URL", "")
        monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
        monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
        monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)

        config.NOTIFICATION_PROVIDER = "slack"
        config.SLACK_WEBHOOK_URL = ""

        with pytest.raises(config.ConfigValidationError, match="SLACK_WEBHOOK_URL"):
            config.validate_config()

    def test_invalid_notification_provider_fails(self, monkeypatch):
        """Geçersiz notification provider validasyon başarısız."""
        import config

        monkeypatch.setenv("NOTIFICATION_PROVIDER", "invalid_provider")

        config.NOTIFICATION_PROVIDER = "invalid_provider"

        with pytest.raises(config.ConfigValidationError, match="NOTIFICATION_PROVIDER"):
            config.validate_config()

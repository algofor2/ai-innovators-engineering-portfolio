"""
tests/test_security.py — Güvenlik & Hata Yönetimi Testleri

Rate limiting, exponential backoff ve log sanitizer'ı test eder.
"""

import time
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from utils import SanitizeFilter, sanitize_log_message
from analyzer import ai_client


class TestSanitizeLogMessage:
    """sanitize_log_message() fonksiyonunun testleri."""

    def test_groq_api_key(self):
        """Groq API key gizlenmeli."""
        msg = "API Key: gsk_abc123xyz789def456ghi"
        result = sanitize_log_message(msg)
        assert "gsk_abc123xyz789" not in result
        assert "***REDACTED***" in result

    def test_openai_api_key(self):
        """OpenAI API key gizlenmeli."""
        msg = "Using key: sk-abc123xyz789def456ghi"
        result = sanitize_log_message(msg)
        assert "sk-abc123xyz789" not in result
        assert "***REDACTED***" in result

    def test_anthropic_api_key(self):
        """Anthropic API key gizlenmeli."""
        msg = "Key: sk-ant-abc123xyz789"
        result = sanitize_log_message(msg)
        assert "sk-ant-abc123xyz789" not in result
        assert "***REDACTED***" in result

    def test_telegram_bot_token(self):
        """Telegram bot token gizlenmeli."""
        msg = "Token: 1234567890:ABCdefGhIjKlMnOpQrStUvWxYz12345678"
        result = sanitize_log_message(msg)
        assert "1234567890:ABCdefGhIjKlMnOpQrStUvWxYz" not in result
        assert "***REDACTED***" in result

    def test_digitalocean_token(self):
        """DigitalOcean token gizlenmeli."""
        msg = "DO token: dop_v1_abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890"
        result = sanitize_log_message(msg)
        assert "dop_v1_" not in result
        assert "***REDACTED***" in result

    def test_general_api_key_pattern(self):
        """Genel api_key= deseni gizlenmeli."""
        msg = "api_key=abc123def456ghi789"
        result = sanitize_log_message(msg)
        assert "abc123def456ghi789" not in result
        assert "***REDACTED***" in result

    def test_password_pattern(self):
        """password= deseni gizlenmeli."""
        msg = "password=mysecret123"
        result = sanitize_log_message(msg)
        assert "mysecret123" not in result
        assert "***REDACTED***" in result

    def test_empty_message(self):
        """Boş mesaj aynen döndürülmeli."""
        assert sanitize_log_message("") == ""
        assert sanitize_log_message(None) is None

    def test_no_sensitive_data(self):
        """Hassas bilgi yoksa mesaj değişmemeli."""
        msg = "CPU kullanımı %80'e çıktı, alert gönderildi."
        assert sanitize_log_message(msg) == msg

    def test_multiple_sensitive_items(self):
        """Birden fazla hassas bilgi gizlenmeli."""
        msg = "Key1: gsk_abc123, Key2: sk-def456"
        result = sanitize_log_message(msg)
        assert "gsk_abc123" not in result
        assert "sk-def456" not in result
        assert result.count("***REDACTED***") == 2


class TestSanitizeFilter:
    """SanitizeFilter logging sınıfının testleri."""

    def test_filter_returns_true(self):
        """Filter her zaman True döndürmeli."""
        f = SanitizeFilter()
        record = MagicMock()
        record.msg = "test message"
        record.args = None
        assert f.filter(record) is True

    def test_filter_sanitizes_message(self):
        """Filter mesajı gizlemeli."""
        f = SanitizeFilter()
        record = MagicMock()
        record.msg = "API key: gsk_secret123"
        record.args = None
        f.filter(record)
        assert "gsk_secret123" not in record.msg

    def test_filter_sanitizes_tuple_args(self):
        """Filter tuple args'ları gizlemeli."""
        f = SanitizeFilter()
        record = MagicMock()
        record.msg = "Connection failed"
        record.args = ("gsk_secret123", "endpoint")
        f.filter(record)
        assert "gsk_secret123" not in record.args[0]

    def test_filter_sanitizes_dict_args(self):
        """Filter dict args'ları gizlemeli."""
        f = SanitizeFilter()
        record = MagicMock()
        record.msg = "Connection failed"
        record.args = {"key": "gsk_secret123", "url": "http://api.com"}
        f.filter(record)
        assert "gsk_secret123" not in record.args["key"]


class TestRateLimiting:
    """Rate limiting mekanizmasının testleri."""

    def test_rate_limit_allows_normal_calls(self):
        """Normal çağrılar rate limit'ten geçmeli."""
        ai_client._api_call_timestamps.clear()

        # İlk 10 çağrı izin verilmeli
        for i in range(10):
            assert ai_client._check_rate_limit() is True

    def test_rate_limit_blocks_excess_calls(self):
        """Limit aşımı çağrılara izin verilmemeli."""
        ai_client._api_call_timestamps.clear()

        # 10 çağrı yap (limit)
        for _ in range(10):
            ai_client._check_rate_limit()

        # 11. çağrı engellenmeli
        assert ai_client._check_rate_limit() is False

    def test_rate_limit_resets_after_window(self):
        """Zaman penceresi geçtikten sonra rate limit sıfırlanmalı."""
        ai_client._api_call_timestamps.clear()

        # Eski zaman damgası ekle (1 dakika öncesi)
        old_timestamp = time.time() - 61
        ai_client._api_call_timestamps.append(old_timestamp)

        # Bu çağrı izin verilmeli (eski timestamp temizlenir)
        assert ai_client._check_rate_limit() is True


class TestExponentialBackoff:
    """Exponential backoff mekanizmasının testleri."""

    def test_backoff_delay_increases(self):
        """Bekleme süresi deneme sayısıyla artmalı."""
        delays = [ai_client._get_backoff_delay(i) for i in range(5)]

        # Her deneme bir öncekinden uzun olmalı
        for i in range(1, len(delays)):
            assert delays[i] >= delays[i-1]

    def test_backoff_delay_max_cap(self):
        """Bekleme süresi maksimum değeri aşmamalı."""
        for i in range(20):
            delay = ai_client._get_backoff_delay(i)
            assert delay <= ai_client._MAX_DELAY

    def test_backoff_delay_first_attempt(self):
        """İlk deneme bekleme süresi base delay olmalı."""
        delay = ai_client._get_backoff_delay(0)
        assert delay == ai_client._BASE_DELAY


class TestGetAiRecommendation:
    """get_ai_recommendation() fonksiyonunun testleri."""

    def test_fallback_on_rate_limit(self, mock_env):
        """Rate limit aşıldığında fallback yanıtı dönmeli."""
        ai_client._api_call_timestamps.clear()

        # Rate limit'i aş
        for _ in range(ai_client._MAX_CALLS_PER_MINUTE + 1):
            ai_client._api_call_timestamps.append(time.time())

        metrics = {
            "cpu_avg": 50.0, "cpu_max": 70.0,
            "ram_avg": 60.0, "ram_max": 80.0,
            "top_processes": [],
        }

        result = ai_client.get_ai_recommendation(metrics)
        assert result["action"] == "no_action"
        assert result["confidence"] == "low"
        assert "rate limit" in result["reasoning"].lower() or "alınamadı" in result["reasoning"].lower()

    def test_returns_fallback_on_all_retries_failed(self, mock_env):
        """Tüm denemeler başarısızsa fallback yanıtı dönmeli."""
        ai_client._api_call_timestamps.clear()

        metrics = {
            "cpu_avg": 50.0, "cpu_max": 70.0,
            "ram_avg": 60.0, "ram_max": 80.0,
            "top_processes": [],
        }

        # Tüm API çağrılarını başarısız yap
        with patch.object(ai_client, '_call_groq', side_effect=Exception("API error")):
            with patch.object(ai_client, '_check_rate_limit', return_value=True):
                result = ai_client.get_ai_recommendation(metrics)

        assert result["action"] == "no_action"
        assert result["confidence"] == "low"

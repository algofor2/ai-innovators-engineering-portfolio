"""
tests/test_config.py — Config Modülü Testleri

config.py modülündeki _get() helper, validate_config() ve
genel yapılandırma doğrulama fonksiyonlarını test eder.
"""

import importlib
import os
from unittest.mock import patch

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from config import ConfigValidationError


class TestGetHelper:
    """_get() helper fonksiyonunun testleri."""

    def test_get_returns_default_when_key_missing(self, monkeypatch):
        """Tanımlı olmayan değişken varsayılan değeri döndürmeli."""
        monkeypatch.delenv("NONEXISTENT_KEY", raising=False)
        result = config._get("NONEXISTENT_KEY", default="fallback")
        assert result == "fallback"

    def test_get_returns_env_value(self, monkeypatch):
        """Tanımlı değişken doğru değeri döndürmeli."""
        monkeypatch.setenv("TEST_KEY", "test_value")
        result = config._get("TEST_KEY", default="fallback")
        assert result == "test_value"

    def test_get_cast_int(self, monkeypatch):
        """Integer casting doğru çalışmalı."""
        monkeypatch.setenv("TEST_INT", "42")
        result = config._get("TEST_INT", default=0, cast=int)
        assert result == 42
        assert isinstance(result, int)

    def test_get_cast_int_invalid(self, monkeypatch):
        """Geçersiz integer'da varsayılan değere düşmeli."""
        monkeypatch.setenv("TEST_INT", "not_a_number")
        result = config._get("TEST_INT", default=99, cast=int)
        assert result == 99

    def test_get_cast_float(self, monkeypatch):
        """Float casting doğru çalışmalı."""
        monkeypatch.setenv("TEST_FLOAT", "3.14")
        result = config._get("TEST_FLOAT", default=0.0, cast=float)
        assert result == pytest.approx(3.14)

    def test_get_cast_bool_true(self, monkeypatch):
        """Bool casting 'True' değerini True olarak döndürmeli."""
        monkeypatch.setenv("TEST_BOOL", "True")
        result = config._get("TEST_BOOL", default=False, cast=bool)
        assert result is True

    def test_get_cast_bool_false(self, monkeypatch):
        """Bool casting 'False' değerini False olarak döndürmeli."""
        monkeypatch.setenv("TEST_BOOL", "False")
        result = config._get("TEST_BOOL", default=True, cast=bool)
        assert result is False

    def test_get_cast_bool_one(self, monkeypatch):
        """Bool casting '1' değerini True olarak döndürmeli."""
        monkeypatch.setenv("TEST_BOOL", "1")
        result = config._get("TEST_BOOL", default=False, cast=bool)
        assert result is True

    def test_get_cast_bool_zero(self, monkeypatch):
        """Bool casting '0' değerini False olarak döndürmeli."""
        monkeypatch.setenv("TEST_BOOL", "0")
        result = config._get("TEST_BOOL", default=True, cast=bool)
        assert result is False

    def test_get_none_when_no_default(self, monkeypatch):
        """Varsayılan verilmediğinde None döndürmeli."""
        monkeypatch.delenv("NONEXISTENT_KEY", raising=False)
        result = config._get("NONEXISTENT_KEY")
        assert result is None


class TestValidateConfig:
    """validate_config() fonksiyonunun testleri."""

    def _reload_config_with_env(self, monkeypatch, env_vars):
        """
        Ortam değişkenlerini set edip config modülünü yeniden yükler.

        Bu, config modülünün modül seviyesindeki değişkenlerinin
        doğru değerleri almasını sağlar.
        """
        for key, value in env_vars.items():
            monkeypatch.setenv(key, value)
        importlib.reload(config)

    def test_valid_config_passes(self, monkeypatch):
        """Geçerli yapılandırma hatasız geçmeli."""
        self._reload_config_with_env(monkeypatch, {
            "AI_PROVIDER": "groq",
            "GROQ_API_KEY": "test_groq_key_12345",
            "GROQ_MODEL": "llama-3.3-70b-versatile",
            "TELEGRAM_BOT_TOKEN": "test_bot_token_12345",
            "TELEGRAM_CHAT_ID": "123456789",
            "DO_API_KEY": "do_test_key_12345",
            "DO_DROPLET_ID": "12345678",
            "DO_DRY_RUN": "True",
            "CURRENT_PLAN_NAME": "Basic-1vCPU-1GB",
            "CURRENT_CPU_COUNT": "1",
            "CURRENT_RAM_GB": "1.0",
            "CURRENT_MONTHLY_COST_USD": "6.0",
            "COLLECT_INTERVAL_SECONDS": "10",
            "BUFFER_FLUSH_COUNT": "6",
            "ANOMALY_ZSCORE_THRESHOLD": "2.5",
            "DEBOUNCE_COUNT": "3",
            "DASHBOARD_PORT": "5000",
            "DASHBOARD_PASSWORD": "test_password",
        })
        config.validate_config()

    def test_missing_groq_key_raises(self, monkeypatch):
        """GROQ_API_KEY eksikse hata fırlatmalı."""
        self._reload_config_with_env(monkeypatch, {
            "AI_PROVIDER": "groq",
            "GROQ_API_KEY": "",
            "GROQ_MODEL": "llama-3.3-70b-versatile",
        })
        try:
            config.validate_config()
            raise AssertionError("ConfigValidationError fırlatılmadı")
        except config.ConfigValidationError as e:
            assert "GROQ_API_KEY" in str(e)

    def test_missing_openai_key_raises(self, monkeypatch):
        """OPENAI_API_KEY eksikse hata fırlatmalı."""
        self._reload_config_with_env(monkeypatch, {
            "AI_PROVIDER": "openai",
            "OPENAI_API_KEY": "",
            "OPENAI_MODEL": "gpt-4o-mini",
        })
        try:
            config.validate_config()
            raise AssertionError("ConfigValidationError fırlatılmadı")
        except config.ConfigValidationError as e:
            assert "OPENAI_API_KEY" in str(e)

    def test_missing_claude_key_raises(self, monkeypatch):
        """ANTHROPIC_API_KEY eksikse hata fırlatmalı."""
        self._reload_config_with_env(monkeypatch, {
            "AI_PROVIDER": "claude",
            "ANTHROPIC_API_KEY": "",
            "ANTHROPIC_MODEL": "claude-3-haiku-20240307",
        })
        try:
            config.validate_config()
            raise AssertionError("ConfigValidationError fırlatılmadı")
        except config.ConfigValidationError as e:
            assert "ANTHROPIC_API_KEY" in str(e)

    def test_invalid_provider_raises(self, monkeypatch):
        """Geçersiz AI_PROVIDER değeri hata fırlatmalı."""
        self._reload_config_with_env(monkeypatch, {
            "AI_PROVIDER": "invalid_provider",
        })
        try:
            config.validate_config()
            raise AssertionError("ConfigValidationError fırlatılmadı")
        except config.ConfigValidationError as e:
            assert "AI_PROVIDER is invalid" in str(e)

    def test_collect_interval_too_low_raises(self, monkeypatch):
        """COLLECT_INTERVAL_SECONDS 5'ten düşükse hata fırlatmalı."""
        self._reload_config_with_env(monkeypatch, {
            "AI_PROVIDER": "groq",
            "GROQ_API_KEY": "test_key",
            "COLLECT_INTERVAL_SECONDS": "2",
        })
        try:
            config.validate_config()
            raise AssertionError("ConfigValidationError fırlatılmadı")
        except config.ConfigValidationError as e:
            assert "COLLECT_INTERVAL_SECONDS too low" in str(e)

    def test_buffer_flush_count_zero_raises(self, monkeypatch):
        """BUFFER_FLUSH_COUNT 0 veya negatifse hata fırlatmalı."""
        self._reload_config_with_env(monkeypatch, {
            "AI_PROVIDER": "groq",
            "GROQ_API_KEY": "test_key",
            "BUFFER_FLUSH_COUNT": "0",
        })
        try:
            config.validate_config()
            raise AssertionError("ConfigValidationError fırlatılmadı")
        except config.ConfigValidationError as e:
            assert "BUFFER_FLUSH_COUNT is invalid" in str(e)

    def test_invalid_zscore_threshold_raises(self, monkeypatch):
        """ANOMALY_ZSCORE_THRESHOLD is invalid aralıktaysa hata fırlatmalı."""
        self._reload_config_with_env(monkeypatch, {
            "AI_PROVIDER": "groq",
            "GROQ_API_KEY": "test_key",
            "ANOMALY_ZSCORE_THRESHOLD": "15.0",
        })
        try:
            config.validate_config()
            raise AssertionError("ConfigValidationError fırlatılmadı")
        except config.ConfigValidationError as e:
            assert "ANOMALY_ZSCORE_THRESHOLD is invalid" in str(e)

    def test_invalid_debounce_count_raises(self, monkeypatch):
        """DEBOUNCE_COUNT 1'den küçükse hata fırlatmalı."""
        self._reload_config_with_env(monkeypatch, {
            "AI_PROVIDER": "groq",
            "GROQ_API_KEY": "test_key",
            "DEBOUNCE_COUNT": "0",
        })
        try:
            config.validate_config()
            raise AssertionError("ConfigValidationError fırlatılmadı")
        except config.ConfigValidationError as e:
            assert "DEBOUNCE_COUNT is invalid" in str(e)

    def test_invalid_dashboard_port_raises(self, monkeypatch):
        """DASHBOARD_PORT is invalidse hata fırlatmalı."""
        self._reload_config_with_env(monkeypatch, {
            "AI_PROVIDER": "groq",
            "GROQ_API_KEY": "test_key",
            "DASHBOARD_PORT": "99999",
        })
        try:
            config.validate_config()
            raise AssertionError("ConfigValidationError fırlatılmadı")
        except config.ConfigValidationError as e:
            assert "DASHBOARD_PORT is invalid" in str(e)

    def test_negative_cost_raises(self, monkeypatch):
        """CURRENT_MONTHLY_COST_USD negatifse hata fırlatmalı."""
        self._reload_config_with_env(monkeypatch, {
            "AI_PROVIDER": "groq",
            "GROQ_API_KEY": "test_key",
            "CURRENT_MONTHLY_COST_USD": "-5",
        })
        try:
            config.validate_config()
            raise AssertionError("ConfigValidationError fırlatılmadı")
        except config.ConfigValidationError as e:
            assert "CURRENT_MONTHLY_COST_USD is invalid" in str(e)

    def test_multiple_errors_collected(self, monkeypatch):
        """Birden fazla hata varsa hepsi raporlanmalı."""
        self._reload_config_with_env(monkeypatch, {
            "AI_PROVIDER": "invalid",
            "GROQ_API_KEY": "",
            "COLLECT_INTERVAL_SECONDS": "1",
            "BUFFER_FLUSH_COUNT": "0",
            "DASHBOARD_PORT": "0",
        })
        try:
            config.validate_config()
            raise AssertionError("ConfigValidationError fırlatılmadı")
        except config.ConfigValidationError as e:
            error_msg = str(e)
            assert "AI_PROVIDER" in error_msg
            assert "COLLECT_INTERVAL_SECONDS" in error_msg
            assert "BUFFER_FLUSH_COUNT" in error_msg
            assert "DASHBOARD_PORT" in error_msg

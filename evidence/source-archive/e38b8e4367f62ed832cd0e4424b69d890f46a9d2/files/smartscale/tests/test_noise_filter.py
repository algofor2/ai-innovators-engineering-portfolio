"""
tests/test_noise_filter.py — Gürültü Filtresi Testleri (Yeni Threshold Mantığı)

check_thresholds ve get_action_required fonksiyonlarını test eder.
"""

import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from collector.noise_filter import check_thresholds, get_action_required


class TestCheckThresholds:
    """check_thresholds() fonksiyonunun testleri."""

    def test_normal_values_return_normal(self):
        """Normal CPU ve RAM değerleri 'normal' döndürmeli."""
        with patch.object(config, "HARD_CPU_THRESHOLD", 85.0), \
             patch.object(config, "HARD_RAM_THRESHOLD", 90.0), \
             patch.object(config, "SCALE_IN_CPU_THRESHOLD", 20.0):
            result = check_thresholds(cpu_avg=50.0, ram_avg=60.0)
            assert result == "normal"

    def test_high_cpu_returns_high(self):
        """CPU eşiği aşılınca 'high' döndürmeli."""
        with patch.object(config, "HARD_CPU_THRESHOLD", 85.0), \
             patch.object(config, "HARD_RAM_THRESHOLD", 90.0), \
             patch.object(config, "SCALE_IN_CPU_THRESHOLD", 20.0):
            result = check_thresholds(cpu_avg=90.0, ram_avg=50.0)
            assert result == "high"

    def test_high_ram_returns_high(self):
        """RAM eşiği aşılınca 'high' döndürmeli."""
        with patch.object(config, "HARD_CPU_THRESHOLD", 85.0), \
             patch.object(config, "HARD_RAM_THRESHOLD", 90.0), \
             patch.object(config, "SCALE_IN_CPU_THRESHOLD", 20.0):
            result = check_thresholds(cpu_avg=40.0, ram_avg=95.0)
            assert result == "high"

    def test_both_high_returns_high(self):
        """Hem CPU hem RAM eşiği aşılınca 'high' döndürmeli."""
        with patch.object(config, "HARD_CPU_THRESHOLD", 85.0), \
             patch.object(config, "HARD_RAM_THRESHOLD", 90.0), \
             patch.object(config, "SCALE_IN_CPU_THRESHOLD", 20.0):
            result = check_thresholds(cpu_avg=88.0, ram_avg=92.0)
            assert result == "high"

    def test_exact_cpu_threshold_returns_high(self):
        """CPU değeri eşiğe tam eşit olduğunda 'high' döndürmeli (>=)."""
        with patch.object(config, "HARD_CPU_THRESHOLD", 85.0), \
             patch.object(config, "HARD_RAM_THRESHOLD", 90.0), \
             patch.object(config, "SCALE_IN_CPU_THRESHOLD", 20.0):
            result = check_thresholds(cpu_avg=85.0, ram_avg=50.0)
            assert result == "high"

    def test_low_cpu_returns_low(self):
        """CPU değeri scale-in eşiğinin altındaysa 'low' döndürmeli."""
        with patch.object(config, "HARD_CPU_THRESHOLD", 85.0), \
             patch.object(config, "HARD_RAM_THRESHOLD", 90.0), \
             patch.object(config, "SCALE_IN_CPU_THRESHOLD", 20.0):
            result = check_thresholds(cpu_avg=10.0, ram_avg=30.0)
            assert result == "low"

    def test_exact_scale_in_threshold_returns_low(self):
        """CPU değeri scale-in eşiğine tam eşit olduğunda 'low' döndürmeli (<=)."""
        with patch.object(config, "HARD_CPU_THRESHOLD", 85.0), \
             patch.object(config, "HARD_RAM_THRESHOLD", 90.0), \
             patch.object(config, "SCALE_IN_CPU_THRESHOLD", 20.0):
            result = check_thresholds(cpu_avg=20.0, ram_avg=30.0)
            assert result == "low"

    def test_zero_values_return_low(self):
        """CPU=0, RAM=0 durumunda 'low' döndürmeli."""
        with patch.object(config, "HARD_CPU_THRESHOLD", 85.0), \
             patch.object(config, "HARD_RAM_THRESHOLD", 90.0), \
             patch.object(config, "SCALE_IN_CPU_THRESHOLD", 20.0):
            result = check_thresholds(cpu_avg=0.0, ram_avg=0.0)
            assert result == "low"


class TestGetActionRequired:
    """get_action_required() fonksiyonunun testleri."""

    def test_empty_history_no_action(self):
        """Boş geçmiş 'no_action' döndürmeli."""
        result = get_action_required([], required_count=3)
        assert result == "no_action"

    def test_insufficient_history_no_action(self):
        """Yetersiz geçmiş 'no_action' döndürmeli."""
        result = get_action_required(["high", "high"], required_count=3)
        assert result == "no_action"

    def test_consecutive_high_returns_scale_out(self):
        """Ardışık 'high' değerler 'scale_out' döndürmeli."""
        history = ["normal", "normal", "high", "high", "high"]
        result = get_action_required(history, required_count=3)
        assert result == "scale_out"

    def test_interrupted_high_no_action(self):
        """Yüksek değerler arasında normal varsa 'no_action' döndürmeli (debounce)."""
        history = ["high", "high", "normal", "high", "high"]
        result = get_action_required(history, required_count=3)
        assert result == "no_action"

    def test_consecutive_low_returns_scale_in(self):
        """Ardışık 'low' değerler 'scale_in' döndürmeli."""
        history = ["normal", "low", "low", "low"]
        result = get_action_required(history, required_count=3)
        assert result == "scale_in"

    def test_interrupted_low_no_action(self):
        """Düşük değerler arasında normal varsa 'no_action' döndürmeli."""
        history = ["low", "low", "normal", "low"]
        result = get_action_required(history, required_count=3)
        assert result == "no_action"

    def test_mixed_history_no_action(self):
        """Karışık geçmiş 'no_action' döndürmeli."""
        history = ["normal", "high", "normal", "low", "normal"]
        result = get_action_required(history, required_count=3)
        assert result == "no_action"

    def test_custom_required_count_respected(self):
        """Özel required_count parametresi uygulanmalı."""
        history = ["high", "high"]
        # required_count=2 ile scale_out, required_count=3 ile no_action
        assert get_action_required(history, required_count=2) == "scale_out"
        assert get_action_required(history, required_count=3) == "no_action"

    def test_uses_config_debounce_count_by_default(self):
        """Parametre verilmezse config.DEBOUNCE_COUNT kullanılmalı."""
        with patch.object(config, "DEBOUNCE_COUNT", 3):
            history = ["high", "high", "high"]
            result = get_action_required(history)
            assert result == "scale_out"

    def test_exactly_debounce_count_consecutive_high(self):
        """Tam DEBOUNCE_COUNT ardışık 'high' varsa scale_out döndürmeli."""
        history = ["high", "high", "high"]
        result = get_action_required(history, required_count=3)
        assert result == "scale_out"

    def test_one_short_of_debounce_count(self):
        """DEBOUNCE_COUNT - 1 ardışık 'high' varsa 'no_action' döndürmeli."""
        history = ["high", "high"]
        result = get_action_required(history, required_count=3)
        assert result == "no_action"

    def test_only_last_n_values_matter(self):
        """Sadece son required_count değerleri kontrol edilmeli."""
        # Başlarda high olsa bile, son 3 değer normal ise no_action
        history = ["high", "high", "high", "normal", "normal", "normal"]
        result = get_action_required(history, required_count=3)
        assert result == "no_action"

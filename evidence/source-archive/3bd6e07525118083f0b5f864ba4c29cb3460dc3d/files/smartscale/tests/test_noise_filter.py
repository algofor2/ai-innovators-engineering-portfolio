"""
tests/test_noise_filter.py — Gürültü Filtresi Testleri

noise_filter modülündeki moving_average, z_score, is_anomaly
ve is_real_anomaly fonksiyonlarını test eder.
"""

import math
from pathlib import Path

import pytest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from collector.noise_filter import (
    is_anomaly,
    is_real_anomaly,
    moving_average,
    z_score,
    _mean,
    _std,
)


class TestMovingAverage:
    """moving_average() fonksiyonunun testleri."""

    def test_empty_list(self):
        """Boş liste 0.0 döndürmeli."""
        assert moving_average([]) == 0.0

    def test_single_value(self):
        """Tek elemanlı liste kendi değerini döndürmeli."""
        assert moving_average([42.0]) == 42.0

    def test_multiple_values(self):
        """Birden fazla elemanın ortalamasını hesaplamalı."""
        assert moving_average([10.0, 20.0, 30.0]) == 20.0

    def test_window_parameter(self):
        """Window parametresi son N elemanı kullanmalı."""
        values = [10.0, 20.0, 30.0, 40.0, 50.0]
        # Son 3 eleman: 30, 40, 50 → ortalama 40
        assert moving_average(values, window=3) == 40.0

    def test_window_larger_than_list(self):
        """Window listeden büyükse tüm listeyi kullanmalı."""
        values = [10.0, 20.0, 30.0]
        assert moving_average(values, window=10) == 20.0

    def test_all_same_values(self):
        """Tüm değerler aynıysa ortalaması da aynı olmalı."""
        values = [5.0, 5.0, 5.0, 5.0, 5.0]
        assert moving_average(values, window=3) == 5.0

    def test_negative_values(self):
        """Negatif değerlerle de çalışmalı."""
        values = [-10.0, 0.0, 10.0]
        assert moving_average(values) == 0.0


class TestMean:
    """_mean() yardımcı fonksiyonunun testleri."""

    def test_empty_list(self):
        """Boş liste 0.0 döndürmeli."""
        assert _mean([]) == 0.0

    def test_normal_calculation(self):
        """Ortalama doğru hesaplanmalı."""
        assert _mean([2.0, 4.0, 6.0]) == 4.0

    def test_single_value(self):
        """Tek eleman kendi değerini döndürmeli."""
        assert _mean([7.0]) == 7.0


class TestStd:
    """_std() yardımcı fonksiyonunun testleri."""

    def test_insufficient_data(self):
        """2'den az veride standart sapma 0.0 olmalı."""
        assert _std([1.0], 1.0) == 0.0
        assert _std([], 0.0) == 0.0

    def test_identical_values(self):
        """Tüm değerler aynıysa standart sapma 0.0 olmalı."""
        assert _std([5.0, 5.0, 5.0], 5.0) == 0.0

    def test_known_values(self):
        """Bilinen değerlerle standart sapma hesaplanmalı."""
        # [2, 4, 4, 4, 5, 5, 7, 9] → std ≈ 2.0
        values = [2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0]
        mean = _mean(values)
        std = _std(values, mean)
        assert std == pytest.approx(2.0, abs=0.1)


class TestZScore:
    """z_score() fonksiyonunun testleri."""

    def test_insufficient_history(self):
        """Yetersiz tarihte z-score 0.0 döndürmeli."""
        assert z_score(50.0, [10.0, 20.0]) == 0.0  # 5'ten az

    def test_normal_value(self):
        """Normal değer ortalama civarında z-score döndürmeli."""
        history = [10.0, 10.0, 10.0, 10.0, 10.0]
        score = z_score(10.0, history)
        assert score == pytest.approx(0.0, abs=0.01)

    def test_high_anomaly(self):
        """Yüksek değer pozitif z-score döndürmeli."""
        history = [10.0, 12.0, 11.0, 13.0, 12.0]
        score = z_score(25.0, history)
        assert score > 2.0  # Belirgin şekilde yüksek

    def test_low_anomaly(self):
        """Düşük değer negatif z-score döndürmeli."""
        history = [50.0, 52.0, 51.0, 53.0, 52.0]
        score = z_score(30.0, history)
        assert score < -2.0  # Belirgin şekilde düşük

    def test_zero_std(self):
        """Standart sapma 0 iken z-score 0.0 döndürmeli."""
        history = [5.0, 5.0, 5.0, 5.0, 5.0]
        score = z_score(10.0, history)
        assert score == 0.0


class TestIsAnomaly:
    """is_anomaly() fonksiyonunun testleri."""

    def test_normal_value_not_anomaly(self):
        """Normal değer anomali değil döndürmeli."""
        history = [10.0, 12.0, 11.0, 13.0, 12.0, 11.5, 12.5]
        assert is_anomaly(12.0, history) is False

    def test_high_value_is_anomaly(self):
        """Yüksek değer anomali olarak işaretlenmeli."""
        history = [10.0, 12.0, 11.0, 13.0, 12.0, 11.5, 12.5]
        assert is_anomaly(30.0, history) is True

    def test_low_value_is_anomaly(self):
        """Düşük değer anomali olarak işaretlenmeli."""
        history = [50.0, 52.0, 51.0, 53.0, 52.0, 51.5, 52.5]
        assert is_anomaly(20.0, history) is True

    def test_custom_threshold(self):
        """Özel eşik değeri kullanılmalı."""
        history = [10.0, 12.0, 11.0, 13.0, 12.0, 11.5, 12.5]
        # Düşük eşik = daha kolay anomali
        assert is_anomaly(18.0, history, threshold=1.0) is True
        # Çok yüksek eşik = daha zor anomali
        assert is_anomaly(15.0, history, threshold=10.0) is False

    def test_insufficient_history_no_anomaly(self):
        """Yetersiz tarihte anomali yok kabul edilmeli."""
        history = [10.0, 12.0]  # 5'ten az
        assert is_anomaly(100.0, history) is False


class TestIsRealAnomaly:
    """is_real_anomaly() fonksiyonunun testleri."""

    def test_all_true_returns_true(self):
        """Son N ölçümün tümü True ise True döndürmeli."""
        history = [False, False, True, True, True]
        assert is_real_anomaly(history) is True

    def test_not_all_true_returns_false(self):
        """Son N ölçümde bir False varsa False döndürmeli."""
        history = [False, True, False, True, True]
        assert is_real_anomaly(history) is False

    def test_insufficient_data(self):
        """Yetersiz veride False döndürmeli."""
        history = [True, True]  # 3'ten az
        assert is_real_anomaly(history) is False

    def test_custom_required_count(self):
        """Özel required_count değeri kullanılmalı."""
        history = [True, True, True, True]
        assert is_real_anomaly(history, required_count=4) is True
        assert is_real_anomaly(history[:3], required_count=4) is False

    def test_empty_history(self):
        """Boş liste False döndürmeli."""
        assert is_real_anomaly([]) is False

    def test_single_false_breaks_chain(self):
        """Tek bir False zinciri kırar."""
        history = [True, True, False, True, True]
        assert is_real_anomaly(history) is False

    def test_all_true_with_longer_history(self):
        """Uzun listede son 3'ün tümü True ise True."""
        history = [False, False, False, True, True, True, True, True]
        assert is_real_anomaly(history) is True

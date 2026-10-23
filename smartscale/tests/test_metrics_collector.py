"""
tests/test_metrics_collector.py — MetricsCollector Testleri

psutil ile metrik toplama işlemlerini test eder.
Mock ile gerçek sistem çağrılarını engeller.
"""

import time
from collections import deque
from unittest.mock import MagicMock, patch

import pytest
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))

import config
from collector.metrics_collector import (
    MetricsCollector,
    _collect_single_sample,
    _flush_buffer,
    _cpu_history,
    _ram_history,
    _anomaly_flag_history,
    _prev_disk_io,
    _prev_net_io,
)
from database import db_manager


@pytest.fixture
def mock_psutil():
    """psutil fonksiyonlarını mock'lar."""
    mock_cpu = MagicMock(return_value=45.0)
    mock_ram = MagicMock()
    mock_ram.percent = 62.0

    mock_disk = MagicMock()
    mock_disk.read_bytes = 1024 * 1024 * 100
    mock_disk.write_bytes = 1024 * 1024 * 50

    mock_net = MagicMock()
    mock_net.bytes_sent = 1024 * 1024 * 200
    mock_net.bytes_recv = 1024 * 1024 * 300

    with patch("psutil.cpu_percent", mock_cpu), \
         patch("psutil.virtual_memory", return_value=mock_ram), \
         patch("psutil.disk_io_counters", return_value=mock_disk), \
         patch("psutil.net_io_counters", return_value=mock_net), \
         patch("psutil.process_iter", return_value=[]):
        yield {
            "cpu_percent": mock_cpu,
            "virtual_memory": mock_ram,
            "disk_io": mock_disk,
            "net_io": mock_net,
        }


class TestCollectSingleSample:
    """_collect_single_sample fonksiyonu testleri."""

    def test_returns_dict_with_expected_keys(self, mock_psutil):
        """Doğru anahtarları içeren dict döndürmeli."""
        # Global sayaçları sıfırla
        import collector.metrics_collector as mc
        mc._prev_disk_io = None
        mc._prev_net_io = None
        mc._prev_sample_time = None

        sample = _collect_single_sample()
        assert "cpu" in sample
        assert "ram" in sample
        assert "disk_mb" in sample
        assert "net_mb" in sample
        assert "top_processes" in sample

    def test_cpu_value_from_mock(self, mock_psutil):
        """CPU değeri mock'tan gelmeli."""
        import collector.metrics_collector as mc
        mc._prev_disk_io = None
        mc._prev_net_io = None
        mc._prev_sample_time = None

        sample = _collect_single_sample()
        assert sample["cpu"] == 45.0

    def test_ram_value_from_mock(self, mock_psutil):
        """RAM değeri mock'tan gelmeli."""
        import collector.metrics_collector as mc
        mc._prev_disk_io = None
        mc._prev_net_io = None
        mc._prev_sample_time = None

        sample = _collect_single_sample()
        assert sample["ram"] == 62.0

    def test_top_processes_is_list(self, mock_psutil):
        """top_processes bir liste olmalı."""
        import collector.metrics_collector as mc
        mc._prev_disk_io = None
        mc._prev_net_io = None
        mc._prev_sample_time = None

        sample = _collect_single_sample()
        assert isinstance(sample["top_processes"], list)


class TestFlushBuffer:
    """_flush_buffer fonksiyonu testleri."""

    def test_empty_buffer_returns_none(self):
        """Boş buffer None döndürmeli."""
        result = _flush_buffer([])
        assert result is None

    def test_single_sample_summary(self, mock_psutil):
        """Tek örnek ile özet hesaplamalı."""
        import collector.metrics_collector as mc
        mc._prev_disk_io = None
        mc._prev_net_io = None
        mc._prev_sample_time = None
        mc._cpu_history.clear()
        mc._ram_history.clear()
        mc._anomaly_flag_history.clear()

        sample = _collect_single_sample()
        summary = _flush_buffer([sample])

        assert summary is not None
        assert "cpu_avg" in summary
        assert "cpu_max" in summary
        assert "ram_avg" in summary
        assert "ram_max" in summary
        assert "is_anomaly" in summary
        assert "is_real_anomaly" in summary

    def test_multiple_samples_averages(self, mock_psutil):
        """Çoklu örneklem ortalama hesaplamalı."""
        import collector.metrics_collector as mc
        mc._prev_disk_io = None
        mc._prev_net_io = None
        mc._prev_sample_time = None
        mc._cpu_history.clear()
        mc._ram_history.clear()
        mc._anomaly_flag_history.clear()

        samples = []
        for _ in range(3):
            samples.append(_collect_single_sample())

        summary = _flush_buffer(samples)
        assert summary is not None
        # Tek örnek olduğu için ortalama = değer
        assert summary["cpu_avg"] == 45.0
        assert summary["ram_avg"] == 62.0

    def test_summary_added_to_history(self, mock_psutil):
        """Özet değerleri tarihsel listelere eklenmeli."""
        import collector.metrics_collector as mc
        mc._prev_disk_io = None
        mc._prev_net_io = None
        mc._prev_sample_time = None
        mc._cpu_history.clear()
        mc._ram_history.clear()
        mc._anomaly_flag_history.clear()

        sample = _collect_single_sample()
        _flush_buffer([sample])

        assert len(mc._cpu_history) == 1
        assert len(mc._ram_history) == 1
        assert mc._cpu_history[0] == 45.0
        assert mc._ram_history[0] == 62.0


class TestMetricsCollector:
    """MetricsCollector sınıfı testleri."""

    def test_init(self):
        """MetricsCollector doğru başlatılır."""
        collector = MetricsCollector(on_flush=lambda x: None)
        assert collector._on_flush is not None
        assert collector._thread is None

    def test_start_creates_thread(self, mock_psutil):
        """start() bir thread oluşturmalı."""
        with patch.object(config, "COLLECT_INTERVAL_SECONDS", 1):
            with patch.object(config, "BUFFER_FLUSH_COUNT", 1):
                collector = MetricsCollector(on_flush=lambda x: None)
                collector.start()
                assert collector._thread is not None
                assert collector._thread.is_alive()
                collector.stop()

    def test_stop_halts_collection(self, mock_psutil):
        """stop() toplamayı durdurmalı."""
        with patch.object(config, "COLLECT_INTERVAL_SECONDS", 1):
            with patch.object(config, "BUFFER_FLUSH_COUNT", 1):
                collector = MetricsCollector(on_flush=lambda x: None)
                collector.start()
                time.sleep(0.1)
                collector.stop()
                assert not collector._thread.is_alive()

    def test_callback_called_on_flush(self, mock_psutil):
        """Flush olduğunda callback çağrılmalı."""
        callback = MagicMock()
        with patch.object(config, "COLLECT_INTERVAL_SECONDS", 1):
            with patch.object(config, "BUFFER_FLUSH_COUNT", 1):
                collector = MetricsCollector(on_flush=callback)
                collector.start()
                time.sleep(2)  # Flush olmasını bekle
                collector.stop()
                callback.assert_called()

    def test_db_inserted_on_flush(self, mock_psutil):
        """Flush olduğunda DB'ye veri yazılmalı."""
        with patch.object(config, "COLLECT_INTERVAL_SECONDS", 1):
            with patch.object(config, "BUFFER_FLUSH_COUNT", 1):
                collector = MetricsCollector(on_flush=lambda x: None)
                collector.start()
                time.sleep(2)
                collector.stop()

                # DB'de veri olmalı
                rows = db_manager.get_raw_metrics(since_ts=0)
                assert len(rows) >= 1

"""
tests/test_integration.py — Entegrasyon Testleri

Toplama → Analiz → Bildirim akışını test eder.
Mock ile gerçek API çağrılarını engeller.
"""

import time
from unittest.mock import MagicMock, patch

import pytest
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))

import config
from database import db_manager


@pytest.fixture
def full_setup(tmp_db):
    """Tam test ortamı: DB + config."""
    with patch.object(config, "DB_PATH", tmp_db), \
         patch.object(config, "GROQ_API_KEY", "test_key"), \
         patch.object(config, "TELEGRAM_BOT_TOKEN", "test_token"), \
         patch.object(config, "TELEGRAM_CHAT_ID", "12345"):
        db_manager.init_db()
        yield


class TestEndToEndFlow:
    """Uçtan uca akış testleri."""

    def test_metrics_to_db_flow(self, full_setup):
        """Metrik toplama → DB yazma akışı."""
        # Metrik ekle
        db_manager.insert_raw_metric(
            cpu_avg=45.5, cpu_max=78.2, ram_avg=62.3, ram_max=85.1,
            disk_io=12.5, net_io=8.3,
            top_process=[{"name": "python3", "cpu": 25.0, "mem": 15.2}],
        )

        # DB'den oku
        rows = db_manager.get_raw_metrics(since_ts=0)
        assert len(rows) == 1
        assert rows[0]["cpu_avg"] == 45.5
        assert rows[0]["ram_avg"] == 62.3

    def test_analysis_flow(self, full_setup):
        """AI analiz → event kayıt akışı."""
        metrics = {
            "cpu_avg": 85.0,
            "cpu_max": 95.0,
            "ram_avg": 70.0,
            "ram_max": 85.0,
            "top_processes": [{"name": "nginx", "cpu": 60.0, "mem": 30.0}],
        }

        # Mock AI yanıtı
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {
                "content": '{"action":"scale_up","confidence":"high","reasoning":"CPU yuksek","predicted_pattern":"high_traffic","estimated_monthly_cost_impact_usd":12.0,"recommended_plan":"Basic-2vCPU-4GB"}'
            }}]
        }

        with patch("analyzer.ai_client.config.GROQ_API_KEY", "test_key"), \
             patch("analyzer.ai_client.config.AI_PROVIDER", "groq"), \
             patch("analyzer.ai_client.config.CURRENT_PLAN_NAME", "Basic-1vCPU-1GB"), \
             patch("analyzer.ai_client.config.AVAILABLE_PLANS", [
                 {"name": "Basic-1vCPU-1GB", "cpu": 1, "ram_gb": 1.0, "monthly_usd": 6},
                 {"name": "Basic-2vCPU-4GB", "cpu": 2, "ram_gb": 4.0, "monthly_usd": 24},
             ]), \
             patch("analyzer.ai_client.requests.post", return_value=mock_response):
            from analyzer.ai_client import get_ai_recommendation
            result = get_ai_recommendation(metrics)

        assert result["action"] == "scale_up"
        assert result["confidence"] == "high"
        assert result["recommended_plan"] == "Basic-2vCPU-4GB"

        # Event kaydı oluşmuş olmalı
        events = db_manager.get_recent_events(limit=5)
        ai_events = [e for e in events if e["event_type"] == "ai_analysis"]
        assert len(ai_events) >= 1

    def test_notification_flow(self, full_setup):
        """Bildirim gönderme akışı (mock)."""
        from notifier import create_notifier

        with patch("notifier.discord_bot.requests.post") as mock_post, \
             patch("notifier.config.DISCORD_WEBHOOK_URL", "https://discord.com/api/webhooks/test"):
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.text = "ok"
            mock_post.return_value = mock_resp

            notifier = create_notifier("discord")
            result = notifier.send("Test mesajı")

        assert result is True

    def test_cleanup_flow(self, full_setup):
        """Veri temizleme akışı."""
        # Eski veri ekle (48 saatten eski)
        old_ts = int(time.time()) - 50 * 3600
        db_manager.insert_raw_metric(
            cpu_avg=30.0, cpu_max=40.0, ram_avg=50.0, ram_max=60.0,
            disk_io=5.0, net_io=3.0,
            top_process=[], timestamp=old_ts,
        )

        # Yeni veri ekle
        db_manager.insert_raw_metric(
            cpu_avg=45.0, cpu_max=78.0, ram_avg=62.0, ram_max=85.0,
            disk_io=12.0, net_io=8.0,
            top_process=[],
        )

        # Temizlik öncesi
        rows_before = db_manager.get_raw_metrics(since_ts=0)
        assert len(rows_before) == 2

        # Temizlik yap
        from housekeeping.cleanup_job import run_cleanup
        run_cleanup()

        # Temizlik sonrası (sadece yeni veri kalmalı)
        rows_after = db_manager.get_raw_metrics(since_ts=0)
        assert len(rows_after) == 1

    def test_full_pipeline_mock(self, full_setup):
        """Tam pipeline: collect → analyze → notify (tümü mock)."""
        from collector.metrics_collector import _collect_single_sample, _flush_buffer
        import collector.metrics_collector as mc

        # Global sayaçları sıfırla
        mc._prev_disk_io = None
        mc._prev_net_io = None
        mc._prev_sample_time = None
        mc._cpu_history.clear()
        mc._ram_history.clear()
        mc._anomaly_flag_history.clear()

        # Mock psutil
        with patch("psutil.cpu_percent", return_value=45.0), \
             patch("psutil.virtual_memory") as mock_vm, \
             patch("psutil.disk_io_counters") as mock_disk, \
             patch("psutil.net_io_counters") as mock_net, \
             patch("psutil.process_iter", return_value=[]):

            mock_vm.return_value = MagicMock(percent=62.0)
            mock_disk.return_value = MagicMock(read_bytes=100*1024*1024, write_bytes=50*1024*1024)
            mock_net.return_value = MagicMock(bytes_sent=200*1024*1024, bytes_recv=300*1024*1024)

            # Topla
            sample = _collect_single_sample()
            summary = _flush_buffer([sample])

        assert summary is not None
        assert "cpu_avg" in summary
        assert "ram_avg" in summary

        # DB'de kayıt olmalı
        rows = db_manager.get_raw_metrics(since_ts=0)
        assert len(rows) >= 1


class TestErrorHandling:
    """Hata yönetimi testleri."""

    def test_db_error_handled(self, full_setup):
        """DB hatası sessizce ele alınmalı."""
        # Geçersiz SQL ile hata oluştur
        with patch.object(db_manager, "_get_conn", side_effect=Exception("DB error")):
            # Hata fırlatmamalı
            db_manager.insert_raw_metric(
                cpu_avg=45.0, cpu_max=78.0, ram_avg=62.0, ram_max=85.0,
                disk_io=12.0, net_io=8.0, top_process=[],
            )

    def test_ai_fallback_on_error(self, full_setup):
        """AI hatası durumunda fallback kullanılmalı."""
        metrics = {
            "cpu_avg": 50.0, "cpu_max": 70.0,
            "ram_avg": 60.0, "ram_max": 80.0,
            "top_processes": [],
        }

        with patch("analyzer.ai_client.requests.post", side_effect=Exception("API error")):
            from analyzer.ai_client import get_ai_recommendation
            result = get_ai_recommendation(metrics)

        # Fallback yanıtı dönmeli
        assert result["action"] == "no_action"
        assert result["confidence"] == "low"

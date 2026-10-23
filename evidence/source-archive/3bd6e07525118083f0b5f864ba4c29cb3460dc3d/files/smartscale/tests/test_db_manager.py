"""
tests/test_db_manager.py — Database Manager Testleri

db_manager modülündeki tüm CRUD fonksiyonlarını test eder.
Geçici SQLite veritabanı kullanarak gerçek DB'yi etkilemez.
"""

import json
import time
from pathlib import Path
from unittest.mock import patch

import pytest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from database import db_manager


@pytest.fixture(autouse=True)
def setup_test_db(tmp_db):
    """
    Her test öncesi geçici veritabanını hazırlar.

    config.DB_PATH'i geçici DB yoluyla değiştirir ve
    tabloları oluşturur.
    """
    with patch.object(config, "DB_PATH", tmp_db):
        db_manager.init_db()
        yield
        # Test bitiminde DB temizlenebilir (tmp_path otomatik temizler)


class TestInitDB:
    """init_db() fonksiyonunun testleri."""

    def test_init_db_creates_tables(self):
        """init_db() tabloları oluşturmalı."""
        with db_manager._get_conn() as conn:
            cursor = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
            tables = {row[0] for row in cursor.fetchall()}

        assert "raw_metrics" in tables
        assert "hourly_summary" in tables
        assert "daily_summary" in tables
        assert "events" in tables

    def test_init_db_creates_indexes(self):
        """init_db() indeksleri oluşturmalı."""
        with db_manager._get_conn() as conn:
            cursor = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'idx_%'"
            )
            indexes = {row[0] for row in cursor.fetchall()}

        assert "idx_raw_metrics_timestamp" in indexes
        assert "idx_hourly_summary_hour" in indexes
        assert "idx_daily_summary_day" in indexes
        assert "idx_events_timestamp" in indexes

    def test_init_db_idempotent(self):
        """init_db() tekrar çağrıldığında hata vermemeli."""
        db_manager.init_db()
        db_manager.init_db()  # İkinci kez


class TestRawMetrics:
    """raw_metrics CRUD testleri."""

    def test_insert_raw_metric(self):
        """Raw metric başarıyla eklenmeli."""
        db_manager.insert_raw_metric(
            cpu_avg=45.5,
            cpu_max=78.2,
            ram_avg=62.3,
            ram_max=85.1,
            disk_io=12.5,
            net_io=8.3,
            top_process=[{"name": "python3", "cpu": 25.0, "mem": 15.2}],
        )

        rows = db_manager.get_raw_metrics(since_ts=0)
        assert len(rows) == 1
        assert rows[0]["cpu_avg"] == 45.5
        assert rows[0]["ram_avg"] == 62.3

    def test_insert_raw_metric_with_timestamp(self):
        """Özel timestamp ile ekleme yapılmalı."""
        custom_ts = 1700000000
        db_manager.insert_raw_metric(
            cpu_avg=50.0,
            cpu_max=60.0,
            ram_avg=70.0,
            ram_max=80.0,
            disk_io=5.0,
            net_io=3.0,
            top_process=[],
            timestamp=custom_ts,
        )

        rows = db_manager.get_raw_metrics(since_ts=custom_ts - 1)
        assert len(rows) == 1
        assert rows[0]["timestamp"] == custom_ts

    def test_get_raw_metrics_time_range(self):
        """Zaman aralığı filtresi doğru çalışmalı."""
        now = int(time.time())

        # 3 farklı zamanda veri ekle
        for i in range(3):
            db_manager.insert_raw_metric(
                cpu_avg=float(i),
                cpu_max=float(i),
                ram_avg=float(i),
                ram_max=float(i),
                disk_io=0.0,
                net_io=0.0,
                top_process=[],
                timestamp=now - 7200 + (i * 3600),  # Her saat
            )

        # Son 2 saatteki verileri al
        rows = db_manager.get_raw_metrics(since_ts=now - 7200)
        assert len(rows) == 3  # Tüm kayıtlar (2 saat önce ve sonrası)

        # Son 1 saatteki verileri al
        rows = db_manager.get_raw_metrics(since_ts=now - 3600)
        assert len(rows) == 2  # Son 2 kayıt

    def test_delete_raw_metrics_before(self):
        """Belirli bir zamandan eski kayıtlar silinmeli."""
        now = int(time.time())

        # Eski ve yeni veriler ekle
        db_manager.insert_raw_metric(
            cpu_avg=1.0, cpu_max=1.0, ram_avg=1.0, ram_max=1.0,
            disk_io=0.0, net_io=0.0, top_process=[],
            timestamp=now - 7200,  # 2 saat önce
        )
        db_manager.insert_raw_metric(
            cpu_avg=2.0, cpu_max=2.0, ram_avg=2.0, ram_max=2.0,
            disk_io=0.0, net_io=0.0, top_process=[],
            timestamp=now - 100,  # 100 saniye önce
        )

        # 1 saat öncesini sil
        deleted = db_manager.delete_raw_metrics_before(ts=now - 3600)
        assert deleted == 1

        # Sadece yeni veri kalmalı
        rows = db_manager.get_raw_metrics(since_ts=0)
        assert len(rows) == 1
        assert rows[0]["cpu_avg"] == 2.0

    def test_insert_raw_metric_stores_top_process_json(self):
        """top_process JSON olarak depolanmalı."""
        procs = [
            {"name": "python3", "cpu": 25.0, "mem": 15.2},
            {"name": "nginx", "cpu": 5.0, "mem": 3.1},
        ]
        db_manager.insert_raw_metric(
            cpu_avg=50.0, cpu_max=60.0, ram_avg=70.0, ram_max=80.0,
            disk_io=5.0, net_io=3.0, top_process=procs,
        )

        rows = db_manager.get_raw_metrics(since_ts=0)
        parsed = json.loads(rows[0]["top_process"])
        assert len(parsed) == 2
        assert parsed[0]["name"] == "python3"


class TestHourlySummary:
    """hourly_summary CRUD testleri."""

    def test_insert_hourly_summary(self):
        """Saatlik özet başarıyla eklenmeli."""
        hour_start = (int(time.time()) // 3600) * 3600
        db_manager.insert_hourly_summary(
            hour_start=hour_start,
            cpu_avg=45.0,
            cpu_p95=78.0,
            cpu_max=85.0,
            ram_avg=62.0,
            ram_p95=80.0,
            ram_max=88.0,
        )

        rows = db_manager.get_hourly_summaries(since_ts=0)
        assert len(rows) == 1
        assert rows[0]["cpu_avg"] == 45.0
        assert rows[0]["cpu_p95"] == 78.0

    def test_delete_hourly_summaries_before(self):
        """Eski saatlik özetler silinmeli."""
        now = int(time.time())

        # Eski ve yeni özet ekle
        db_manager.insert_hourly_summary(
            hour_start=now - 7200, cpu_avg=1.0, cpu_p95=1.0, cpu_max=1.0,
            ram_avg=1.0, ram_p95=1.0, ram_max=1.0,
        )
        db_manager.insert_hourly_summary(
            hour_start=now - 100, cpu_avg=2.0, cpu_p95=2.0, cpu_max=2.0,
            ram_avg=2.0, ram_p95=2.0, ram_max=2.0,
        )

        deleted = db_manager.delete_hourly_summaries_before(ts=now - 3600)
        assert deleted == 1

        rows = db_manager.get_hourly_summaries(since_ts=0)
        assert len(rows) == 1


class TestDailySummary:
    """daily_summary CRUD testleri."""

    def test_insert_daily_summary(self):
        """Günlük özet başarıyla eklenmeli."""
        day_start = (int(time.time()) // 86400) * 86400
        db_manager.insert_daily_summary(
            day_start=day_start,
            cpu_avg=45.0,
            cpu_max=85.0,
            ram_avg=62.0,
            ram_max=88.0,
        )

        with db_manager._get_conn() as conn:
            rows = conn.execute("SELECT * FROM daily_summary").fetchall()

        assert len(rows) == 1
        assert rows[0]["cpu_avg"] == 45.0

    def test_delete_daily_summaries_before(self):
        """Eski günlük özetler silinmeli."""
        now = int(time.time())

        db_manager.insert_daily_summary(
            day_start=now - 172800, cpu_avg=1.0, cpu_max=1.0,
            ram_avg=1.0, ram_max=1.0,
        )
        db_manager.insert_daily_summary(
            day_start=now - 100, cpu_avg=2.0, cpu_max=2.0,
            ram_avg=2.0, ram_max=2.0,
        )

        deleted = db_manager.delete_daily_summaries_before(ts=now - 86400)
        assert deleted == 1


class TestEvents:
    """events CRUD testleri."""

    def test_insert_event(self):
        """Event başarıyla eklenmeli."""
        db_manager.insert_event(
            event_type="ai_analysis",
            severity="info",
            raw_snapshot={"cpu_avg": 50.0},
            ai_comment={"action": "no_action"},
        )

        rows = db_manager.get_recent_events(limit=10)
        assert len(rows) == 1
        assert rows[0]["event_type"] == "ai_analysis"
        assert rows[0]["severity"] == "info"

    def test_insert_event_with_action_taken(self):
        """action_taken alanıyla event eklenmeli."""
        db_manager.insert_event(
            event_type="action_taken",
            severity="warning",
            raw_snapshot={},
            ai_comment={},
            action_taken="Resize tamamlandı",
        )

        rows = db_manager.get_recent_events(limit=1)
        assert rows[0]["action_taken"] == "Resize tamamlandı"

    def test_get_recent_events_order(self):
        """Event'ler en yeniden eskiye sıralanmalı."""
        now = int(time.time())

        for i in range(5):
            db_manager.insert_event(
                event_type="ai_analysis",
                severity="info",
                raw_snapshot={},
                timestamp=now + i,
            )

        rows = db_manager.get_recent_events(limit=3)
        assert len(rows) == 3
        # En yeniden eskiye
        assert rows[0]["timestamp"] >= rows[1]["timestamp"]
        assert rows[1]["timestamp"] >= rows[2]["timestamp"]

    def test_get_recent_events_limit(self):
        """Limit parametresi doğru çalışmalı."""
        for _ in range(10):
            db_manager.insert_event(
                event_type="ai_analysis",
                severity="info",
                raw_snapshot={},
            )

        rows = db_manager.get_recent_events(limit=5)
        assert len(rows) == 5

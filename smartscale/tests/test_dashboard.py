"""
tests/test_dashboard.py — Dashboard Testleri

Flask dashboard endpoint'lerini test eder.
Geçici veritabanı ve test client kullanır.
Auth testleri dahildir.
"""

import base64
import time
from pathlib import Path
from unittest.mock import patch

import pytest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from database import db_manager


@pytest.fixture
def app(tmp_db):
    """
    Test için Flask app oluşturur.

    Geçici veritabanı ve test client sağlar.
    """
    with patch.object(config, "DB_PATH", tmp_db), \
         patch.object(config, "DASHBOARD_USERNAME", "admin"), \
         patch.object(config, "DASHBOARD_PASSWORD", "testpass"):
        db_manager.init_db()

        # Dashboard app'i import et (config patched olduktan sonra)
        from dashboard.app import app as flask_app
        flask_app.config["TESTING"] = True
        flask_app.config["SERVER_NAME"] = "localhost"
        yield flask_app


@pytest.fixture
def client(app):
    """Flask test client oluşturur."""
    return app.test_client()


def _auth_header(username="admin", password="testpass"):
    """Basic Auth header'ı oluşturur."""
    credentials = f"{username}:{password}"
    encoded = base64.b64encode(credentials.encode()).decode()
    return {"Authorization": f"Basic {encoded}"}


class TestHealthEndpoint:
    """GET /health testleri."""

    def test_health_returns_200(self, client):
        """Health endpoint 200 döndürmeli (auth gerektirmez)."""
        response = client.get("/health")
        assert response.status_code == 200

    def test_health_returns_json(self, client):
        """Health endpoint JSON döndürmeli."""
        response = client.get("/health")
        data = response.get_json()
        assert data["status"] == "ok"
        assert "timestamp" in data


class TestAuth:
    """Auth testleri."""

    def test_no_auth_returns_401(self, client):
        """Auth olmadan 401 döndürmeli."""
        response = client.get("/")
        assert response.status_code == 401

    def test_wrong_password_returns_401(self, client):
        """Yanlış şifre ile 401 döndürmeli."""
        response = client.get("/", headers=_auth_header("admin", "wrong"))
        assert response.status_code == 401

    def test_wrong_username_returns_401(self, client):
        """Yanlış kullanıcı adı ile 401 döndürmeli."""
        response = client.get("/", headers=_auth_header("wrong", "testpass"))
        assert response.status_code == 401

    def test_correct_auth_returns_200(self, client):
        """Doğru auth ile 200 döndürmeli."""
        response = client.get("/", headers=_auth_header())
        assert response.status_code == 200

    def test_auth_for_api_metrics(self, client):
        """API metrics için auth gerekli."""
        # Auth olmadan
        response = client.get("/api/metrics")
        assert response.status_code == 401

        # Auth ile
        response = client.get("/api/metrics", headers=_auth_header())
        assert response.status_code == 200

    def test_auth_for_api_events(self, client):
        """API events için auth gerekli."""
        # Auth olmadan
        response = client.get("/api/events")
        assert response.status_code == 401

        # Auth ile
        response = client.get("/api/events", headers=_auth_header())
        assert response.status_code == 200


class TestIndexEndpoint:
    """GET / testleri."""

    def test_index_returns_200(self, client):
        """Ana sayfa 200 döndürmeli."""
        response = client.get("/", headers=_auth_header())
        assert response.status_code == 200

    def test_index_returns_html(self, client):
        """Ana sayfa HTML döndürmeli."""
        response = client.get("/", headers=_auth_header())
        assert b"SmartScale" in response.data

    def test_index_with_empty_db(self, client):
        """Boş veritabanında bile sayfa açılmalı."""
        response = client.get("/", headers=_auth_header())
        assert response.status_code == 200
        assert b"veri yok" in response.data


def test_demo_data_requires_explicit_opt_in(client):
    with patch.object(config, "DASHBOARD_DEMO_MODE", True):
        response = client.get("/", headers=_auth_header())
        assert response.status_code == 200
        assert db_manager.get_raw_metrics(since_ts=0)


class TestMetricsAPI:
    """GET /api/metrics testleri."""

    def test_metrics_returns_200(self, client):
        """Metrics API 200 döndürmeli."""
        response = client.get("/api/metrics", headers=_auth_header())
        assert response.status_code == 200

    def test_metrics_returns_json(self, client):
        """Metrics API JSON döndürmeli."""
        response = client.get("/api/metrics", headers=_auth_header())
        data = response.get_json()
        assert data["status"] == "ok"
        assert "count" in data
        assert "data" in data
        assert isinstance(data["data"], list)

    def test_metrics_empty_when_no_data(self, client):
        """Veri yoksa boş liste döndürmeli."""
        response = client.get("/api/metrics", headers=_auth_header())
        data = response.get_json()
        assert data["count"] == 0
        assert data["data"] == []

    def test_metrics_with_data(self, client):
        """Veri varsa doğru formatta döndürmeli."""
        # Veri ekle
        db_manager.insert_raw_metric(
            cpu_avg=45.5, cpu_max=78.2, ram_avg=62.3, ram_max=85.1,
            disk_io=12.5, net_io=8.3,
            top_process=[{"name": "python3", "cpu": 25.0, "mem": 15.2}],
        )

        response = client.get("/api/metrics", headers=_auth_header())
        data = response.get_json()

        assert data["count"] == 1
        assert data["data"][0]["cpu_avg"] == 45.5
        assert data["data"][0]["ram_avg"] == 62.3
        assert "timestamp" in data["data"][0]
        assert "time" in data["data"][0]


class TestEventsAPI:
    """GET /api/events testleri."""

    def test_events_returns_200(self, client):
        """Events API 200 döndürmeli."""
        response = client.get("/api/events", headers=_auth_header())
        assert response.status_code == 200

    def test_events_returns_json(self, client):
        """Events API JSON döndürmeli."""
        response = client.get("/api/events", headers=_auth_header())
        data = response.get_json()
        assert data["status"] == "ok"
        assert "count" in data
        assert "data" in data
        assert isinstance(data["data"], list)

    def test_events_empty_when_no_data(self, client):
        """Veri yoksa boş liste döndürmeli."""
        response = client.get("/api/events", headers=_auth_header())
        data = response.get_json()
        assert data["count"] == 0
        assert data["data"] == []

    def test_events_with_data(self, client):
        """Veri varsa doğru formatta döndürmeli."""
        db_manager.insert_event(
            event_type="ai_analysis",
            severity="info",
            raw_snapshot={"cpu_avg": 50.0},
            ai_comment={"action": "no_action"},
        )

        response = client.get("/api/events", headers=_auth_header())
        data = response.get_json()

        assert data["count"] == 1
        assert data["data"][0]["event_type"] == "ai_analysis"
        assert data["data"][0]["severity"] == "info"
        assert "timestamp" in data["data"][0]

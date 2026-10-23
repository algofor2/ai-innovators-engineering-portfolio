"""
tests/test_vps_provider.py — SmartScale VPS Provider Testleri (Dikey Ölçekleme)
"""

import pytest
from unittest.mock import patch, MagicMock

import config
from actions import vps_provider

# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def mock_config(monkeypatch):
    monkeypatch.setattr(config, "DO_API_KEY", "test_do_key")
    monkeypatch.setattr(config, "DO_DROPLET_ID", "123456")
    monkeypatch.setattr(config, "DO_DRY_RUN", False)
    return config

@pytest.fixture
def mock_requests_post():
    with patch("actions.vps_provider.requests.post") as mock:
        yield mock

@pytest.fixture
def mock_requests_get():
    with patch("actions.vps_provider.requests.get") as mock:
        yield mock

# ── Tests ─────────────────────────────────────────────────────────────────────

def test_shutdown_droplet(mock_config, mock_requests_post):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"action": {"id": 999}}
    mock_requests_post.return_value = mock_resp

    action_id = vps_provider.shutdown_droplet("123")
    
    assert action_id == 999
    mock_requests_post.assert_called_once()
    args, kwargs = mock_requests_post.call_args
    assert "droplets/123/actions" in args[0]
    assert kwargs["json"]["type"] == "shutdown"


def test_power_on_droplet(mock_config, mock_requests_post):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"action": {"id": 888}}
    mock_requests_post.return_value = mock_resp

    action_id = vps_provider.power_on_droplet("123")
    
    assert action_id == 888
    mock_requests_post.assert_called_once()
    args, kwargs = mock_requests_post.call_args
    assert "droplets/123/actions" in args[0]
    assert kwargs["json"]["type"] == "power_on"


def test_resize_droplet(mock_config, mock_requests_post):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"action": {"id": 777}}
    mock_requests_post.return_value = mock_resp

    action_id = vps_provider.resize_droplet("123", "s-2vcpu-4gb")
    
    assert action_id == 777
    mock_requests_post.assert_called_once()
    args, kwargs = mock_requests_post.call_args
    assert "droplets/123/actions" in args[0]
    assert kwargs["json"]["type"] == "resize"
    assert kwargs["json"]["size"] == "s-2vcpu-4gb"


def test_execute_action_dry_run(mock_config):
    mock_config.DO_DRY_RUN = True
    
    notify_mock = MagicMock()
    
    res = vps_provider.execute_action(
        "scale_up", 
        metrics={}, 
        notify=notify_mock, 
        recommended_plan="s-2vcpu-4gb"
    )
    
    assert "[DRY RUN]" in res
    assert "s-2vcpu-4gb" in res
    notify_mock.assert_called_once()
    
    
def test_execute_action_no_action(mock_config):
    res = vps_provider.execute_action("no_action")
    assert "Aksiyon yok" in res
    

def test_execute_action_invalid_action(mock_config):
    res = vps_provider.execute_action("invalid_action")
    assert "Desteklenmeyen aksiyon türü" in res


def test_execute_action_no_plan(mock_config):
    res = vps_provider.execute_action("scale_up", recommended_plan=None)
    assert "Önerilen plan (recommended_plan) belirtilmediği için" in res


@patch("actions.vps_provider._do_vertical_resize")
def test_execute_action_real(mock_do_resize, mock_config):
    mock_config.DO_DRY_RUN = False
    mock_do_resize.return_value = "Başarılı"
    
    res = vps_provider.execute_action("scale_up", recommended_plan="s-2vcpu-4gb")
    
    assert res == "Başarılı"
    mock_do_resize.assert_called_once()

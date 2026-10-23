"""
tests/conftest.py — SmartScale Ortak Test Fixture'ları

pytest tarafından otomatik yüklenir. Tüm test dosyalarında kullanılabilecek
paylaşılan fixture'ları tanımlar.
"""

import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Proje kökünü sys.path'e ekle
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))

import database.db_manager as db_manager


@pytest.fixture(autouse=True)
def reset_db_pool(tmp_path):
    """
    Her test öncesi connection pool'u sıfırlar.

    Thread-local SQLite bağlantılarını temizleyerek testler arası
    veri sızıntısını önler. Her test için temiz bir DB kullanılır.
    """
    db_path = str(tmp_path / "test_smartscale.db")
    # Thread-local bağlantıyı kapat
    old_conn = getattr(db_manager._thread_local, "conn", None)
    if old_conn is not None:
        try:
            old_conn.close()
        except Exception:
            pass
    db_manager._thread_local.conn = None
    with patch.object(db_manager.config, "DB_PATH", db_path):
        db_manager.init_db()
        yield
    # Thread-local bağlantıyı temizle
    conn = getattr(db_manager._thread_local, "conn", None)
    if conn is not None:
        try:
            conn.close()
        except Exception:
            pass
        db_manager._thread_local.conn = None


@pytest.fixture
def tmp_db(tmp_path):
    """
    Geçici bir SQLite veritabanı yolu döndürür.

    Her test çalışmasında temiz bir DB ile başlanmasını sağlar.
    Test bitiminde otomatik temizlenir.

    Yields:
        str: Geçici DB dosya yolu.
    """
    db_path = str(tmp_path / "test_smartscale.db")
    return db_path


@pytest.fixture
def mock_env(monkeypatch):
    """
    Ortam değişkenlerini test değerleriyle doldurur.

    Tüm .env alanlarını güvenli test değerleriyle set eder.
    Gerçek API çağrılarını engeller.

    Args:
        monkeypatch: pytest monkeypatch fixture'ı.
    """
    monkeypatch.setenv("AI_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test_groq_key_12345")
    monkeypatch.setenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test_bot_token_12345")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456789")
    monkeypatch.setenv("DO_API_KEY", "do_test_key_12345")
    monkeypatch.setenv("DO_DROPLET_ID", "12345678")
    monkeypatch.setenv("DO_DRY_RUN", "True")
    monkeypatch.setenv("CURRENT_PLAN_NAME", "Basic-1vCPU-1GB")
    monkeypatch.setenv("CURRENT_CPU_COUNT", "1")
    monkeypatch.setenv("CURRENT_RAM_GB", "1.0")
    monkeypatch.setenv("CURRENT_MONTHLY_COST_USD", "6.0")
    monkeypatch.setenv("COLLECT_INTERVAL_SECONDS", "10")
    monkeypatch.setenv("BUFFER_FLUSH_COUNT", "6")
    monkeypatch.setenv("ANOMALY_ZSCORE_THRESHOLD", "2.5")
    monkeypatch.setenv("DEBOUNCE_COUNT", "3")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")


@pytest.fixture
def mock_psutil():
    """
    psutil fonksiyonlarını mock'lar.

    Gerçek sistem metriklerine erişmeden test yapılmasını sağlar.

    Yields:
        dict: Mock nesneleri (cpu_percent, virtual_memory, vb.).
    """
    mock_cpu = MagicMock(return_value=45.0)
    mock_ram = MagicMock()
    mock_ram.percent = 62.0

    mock_disk = MagicMock()
    mock_disk.read_bytes = 1024 * 1024 * 100  # 100MB
    mock_disk.write_bytes = 1024 * 1024 * 50   # 50MB

    mock_net = MagicMock()
    mock_net.bytes_sent = 1024 * 1024 * 200    # 200MB
    mock_net.bytes_recv = 1024 * 1024 * 300    # 300MB

    with patch("psutil.cpu_percent", mock_cpu), \
         patch("psutil.virtual_memory") as mock_vm, \
         patch("psutil.disk_io_counters", return_value=mock_disk), \
         patch("psutil.net_io_counters", return_value=mock_net):
        mock_vm.return_value = mock_ram
        yield {
            "cpu_percent": mock_cpu,
            "virtual_memory": mock_vm,
            "disk_io": mock_disk,
            "net_io": mock_net,
        }


@pytest.fixture
def sample_metrics():
    """
    Test için örnek metrik verisi döndürür.

    Returns:
        dict: CPU, RAM, disk, network ve process bilgisi içeren metrik.
    """
    return {
        "cpu_avg": 45.5,
        "cpu_max": 78.2,
        "ram_avg": 62.3,
        "ram_max": 85.1,
        "disk_io": 12.5,
        "net_io": 8.3,
        "top_processes": [
            {"name": "python3", "cpu": 25.0, "mem": 15.2},
            {"name": "nginx", "cpu": 5.0, "mem": 3.1},
            {"name": "node", "cpu": 3.5, "mem": 8.7},
        ],
    }


@pytest.fixture
def sample_ai_response():
    """
    Test için örnek AI yanıtı döndürür.

    Returns:
        dict: Geçerli bir AI öneri yanıtı.
    """
    return {
        "action": "scale_up",
        "confidence": "medium",
        "reasoning": "CPU ortalaması son 1 saatte %80'in üzerine çıktı.",
        "predicted_pattern": "Her gün 14:00-18:00 arası yoğunluk",
        "estimated_monthly_cost_impact_usd": 6.0,
        "recommended_plan": "Basic-1vCPU-2GB",
    }


@pytest.fixture
def tmp_env_file(tmp_path, monkeypatch):
    """
    Geçici .env dosyası oluşturur ve config modülünü yeniden yükler.

    Her test için temiz bir .env dosyası sağlar.

    Yields:
        Path: Oluşturulan .env dosyasının yolu.
    """
    env_file = tmp_path / ".env"
    env_file.write_text(
        "AI_PROVIDER=groq\n"
        "GROQ_API_KEY=test_key\n"
        "GROQ_MODEL=llama-3.3-70b-versatile\n"
        "TELEGRAM_BOT_TOKEN=test_token\n"
        "TELEGRAM_CHAT_ID=12345\n"
        "DO_API_KEY=do_test_key\n"
        "DO_DROPLET_ID=12345\n"
        "DO_DRY_RUN=True\n"
        "CURRENT_PLAN_NAME=Basic-1vCPU-1GB\n"
        "DB_PATH=:memory:\n"
    )
    return env_file

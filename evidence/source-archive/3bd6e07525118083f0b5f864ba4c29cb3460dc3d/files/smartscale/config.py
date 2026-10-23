"""
config.py — SmartScale Merkezi Konfigürasyon Modülü

.env dosyasını yükler ve tüm uygulama genelinde kullanılan
ayar sabitlerini tek bir yerden sağlar.
"""

import os
import logging
from pathlib import Path
from dotenv import load_dotenv

# Proje kökündeki .env dosyasını yükle
_BASE_DIR = Path(__file__).resolve().parent
load_dotenv(_BASE_DIR / ".env")

# ── Hassas Bilgi Gizliliği ────────────────────────────────────────────────────
# API key'leri doğrudan module-level string olarak tutmak yerine,
# erişim fonksiyonları üzerinden sunulur. Bu sayede import edildiğinde
# tüm secret'lar görünmez.
_SENSITIVE_KEYS = set()

def _get(key: str, default=None, cast=str):
    """
    Ortam değişkenini okur ve belirtilen tipe dönüştürür.

    Args:
        key: Ortam değişkeni adı.
        default: Bulunamazsa döndürülecek varsayılan değer.
        cast: Dönüştürme fonksiyonu (str, int, float, bool).

    Returns:
        Dönüştürülmüş değer veya default.
    """
    val = os.getenv(key, default)
    if val is None:
        return default
    if cast is bool:
        # Boş string False yerine default'u döndür (güvenlik önlemi)
        val_str = str(val).strip().lower()
        if val_str == "":
            return default  # Boş string → default değeri kullan (True/False)
        return val_str in ("true", "1", "yes")
    try:
        return cast(val)
    except (ValueError, TypeError):
        return default


def _get_secret(key: str, default="") -> str:
    """
    Hassas bilgi (API key, token) için getter. Key'i _SENSITIVE_KEYS'e kaydeder.

    Args:
        key: Ortam değişkeni adı.
        default: Bulunamazsa döndürülecek değer.

    Returns:
        Hassas değer string'i.
    """
    val = os.getenv(key, default)
    if val:
        _SENSITIVE_KEYS.add(key)
    return val


def _mask_value(val: str) -> str:
    """
    Hassas değeri maskeler (sadece ilk 4 ve son 4 karakteri gösterir).

    Args:
        val: Orijinal değer.

    Returns:
        Maskelenmiş değer.
    """
    if len(val) <= 8:
        return "***"
    return f"{val[:4]}...{val[-4:]}"


# ── AI Provider ───────────────────────────────────────────────────────────────
AI_PROVIDER: str = _get("AI_PROVIDER", "groq")

GROQ_API_KEY: str = _get_secret("GROQ_API_KEY")
GROQ_MODEL: str = _get("GROQ_MODEL", "llama-3.3-70b-versatile")

OPENAI_API_KEY: str = _get_secret("OPENAI_API_KEY")
OPENAI_MODEL: str = _get("OPENAI_MODEL", "gpt-4o-mini")

ANTHROPIC_API_KEY: str = _get_secret("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL: str = _get("ANTHROPIC_MODEL", "claude-3-haiku-20240307")

# ── Telegram ──────────────────────────────────────────────────────────────────
TELEGRAM_BOT_TOKEN: str = _get_secret("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID: str = _get("TELEGRAM_CHAT_ID", "")

# ── Discord ──────────────────────────────────────────────────────────────────
DISCORD_WEBHOOK_URL: str = _get_secret("DISCORD_WEBHOOK_URL")
DISCORD_BOT_NAME: str = _get("DISCORD_BOT_NAME", "SmartScale")

# ── Slack ────────────────────────────────────────────────────────────────────
SLACK_WEBHOOK_URL: str = _get_secret("SLACK_WEBHOOK_URL")
SLACK_CHANNEL: str = _get("SLACK_CHANNEL", "")

# ── Bildirim Provider Tercihi ────────────────────────────────────────────────
# Geçerli değerler: "telegram", "discord", "slack", "all"
NOTIFICATION_PROVIDER: str = _get("NOTIFICATION_PROVIDER", "telegram")

# ── DigitalOcean ──────────────────────────────────────────────────────────────
DO_API_KEY: str = _get_secret("DO_API_KEY")
DO_DROPLET_ID: str = _get("DO_DROPLET_ID", "")
DO_DRY_RUN: bool = _get("DO_DRY_RUN", True, bool)

# ── Veritabanı ────────────────────────────────────────────────────────────────
DB_PATH: str = _get("DB_PATH", str(_BASE_DIR / "smartscale.db"))

# ── Metrik Toplama ────────────────────────────────────────────────────────────
COLLECT_INTERVAL_SECONDS: int = _get("COLLECT_INTERVAL_SECONDS", 10, int)
BUFFER_FLUSH_COUNT: int = _get("BUFFER_FLUSH_COUNT", 6, int)
ANOMALY_ZSCORE_THRESHOLD: float = _get("ANOMALY_ZSCORE_THRESHOLD", 2.5, float)
DEBOUNCE_COUNT: int = _get("DEBOUNCE_COUNT", 3, int)

# ── Mevcut VPS Planı ──────────────────────────────────────────────────────────
CURRENT_PLAN_NAME: str = _get("CURRENT_PLAN_NAME", "Basic-1vCPU-1GB")
CURRENT_CPU_COUNT: int = _get("CURRENT_CPU_COUNT", 1, int)
CURRENT_RAM_GB: float = _get("CURRENT_RAM_GB", 1.0, float)
CURRENT_MONTHLY_COST_USD: float = _get("CURRENT_MONTHLY_COST_USD", 6.0, float)

# Karşılaştırma için kullanılabilir plan listesi
AVAILABLE_PLANS = [
    {"name": "Basic-1vCPU-512MB", "cpu": 1, "ram_gb": 0.5,  "monthly_usd": 4},
    {"name": "Basic-1vCPU-1GB",   "cpu": 1, "ram_gb": 1.0,  "monthly_usd": 6},
    {"name": "Basic-1vCPU-2GB",   "cpu": 1, "ram_gb": 2.0,  "monthly_usd": 12},
    {"name": "Basic-2vCPU-2GB",   "cpu": 2, "ram_gb": 2.0,  "monthly_usd": 18},
    {"name": "Basic-2vCPU-4GB",   "cpu": 2, "ram_gb": 4.0,  "monthly_usd": 24},
    {"name": "Basic-4vCPU-8GB",   "cpu": 4, "ram_gb": 8.0,  "monthly_usd": 48},
]

# ── Dashboard ─────────────────────────────────────────────────────────────────
DASHBOARD_HOST: str = _get("DASHBOARD_HOST", "0.0.0.0")
DASHBOARD_PORT: int = _get("DASHBOARD_PORT", 5000, int)
DASHBOARD_DEBUG: bool = _get("DASHBOARD_DEBUG", False, bool)
DASHBOARD_USERNAME: str = _get("DASHBOARD_USERNAME", "admin")
DASHBOARD_PASSWORD: str = _get("DASHBOARD_PASSWORD", "smartscale")

# ── Loglama ───────────────────────────────────────────────────────────────────
LOG_LEVEL: str = _get("LOG_LEVEL", "INFO").upper()
LOG_FILE: str = _get("LOG_FILE", str(_BASE_DIR / "smartscale.log"))


def setup_logging() -> None:
    """
    Uygulama genelinde hem dosyaya hem konsola yazan logging konfigürasyonunu kurar.
    Hassas bilgi filtresini (SanitizeFilter) tüm handler'lara ekler.
    Log rotation ile dosya boyutunu kontrol altına alır.
    """
    import logging.handlers
    from utils import SanitizeFilter

    numeric_level = getattr(logging, LOG_LEVEL, logging.INFO)
    fmt = "%(asctime)s [%(levelname)s] %(name)s — %(message)s"
    datefmt = "%Y-%m-%d %H:%M:%S"

    handlers = [
        logging.StreamHandler(),
        # 10MB max, 5 yedek dosya
        logging.handlers.RotatingFileHandler(
            LOG_FILE,
            maxBytes=10 * 1024 * 1024,  # 10 MB
            backupCount=5,
            encoding="utf-8",
        ),
    ]

    # Hassas bilgi filtresini tüm handler'lara ekle
    sanitize_filter = SanitizeFilter()
    for handler in handlers:
        handler.addFilter(sanitize_filter)

    logging.basicConfig(level=numeric_level, format=fmt, datefmt=datefmt, handlers=handlers)


class ConfigValidationError(Exception):
    """Yapılandırma doğrulama hatası."""
    pass


def validate_config() -> None:
    """
    Tüm zorunlu yapılandırma alanlarını doğrular.

    Eksik veya geçersiz değer varsa ConfigValidationError fırlatır.

    Raises:
        ConfigValidationError: Zorunlu alanlardan biri eksik veya geçersizse.
    """
    errors = []

    # ── AI Provider ────────────────────────────────────────────────────────
    valid_providers = ["groq", "openai", "claude"]
    if AI_PROVIDER not in valid_providers:
        errors.append(f"AI_PROVIDER geçersiz: '{AI_PROVIDER}'. Geçerli: {valid_providers}")

    if AI_PROVIDER == "groq" and not GROQ_API_KEY:
        errors.append("GROQ_API_KEY tanımlı değil (AI_PROVIDER=groq)")

    if AI_PROVIDER == "openai" and not OPENAI_API_KEY:
        errors.append("OPENAI_API_KEY tanımlı değil (AI_PROVIDER=openai)")

    if AI_PROVIDER == "claude" and not ANTHROPIC_API_KEY:
        errors.append("ANTHROPIC_API_KEY tanımlı değil (AI_PROVIDER=claude)")

    # ── Telegram (opsiyonel ama güçlü şekilde tavsiye edilir) ─────────────
    if not TELEGRAM_BOT_TOKEN:
        logging.warning("TELEGRAM_BOT_TOKEN tanımlı değil — Telegram bildirimi devre dışı.")

    if not TELEGRAM_CHAT_ID:
        logging.warning("TELEGRAM_CHAT_ID tanımlı değil — Telegram bildirimi devre dışı.")

    # ── Discord (opsiyonel) ──────────────────────────────────────────────
    if NOTIFICATION_PROVIDER == "discord" and not DISCORD_WEBHOOK_URL:
        errors.append("DISCORD_WEBHOOK_URL tanımlı değil (NOTIFICATION_PROVIDER=discord)")

    # ── Slack (opsiyonel) ────────────────────────────────────────────────
    if NOTIFICATION_PROVIDER == "slack" and not SLACK_WEBHOOK_URL:
        errors.append("SLACK_WEBHOOK_URL tanımlı değil (NOTIFICATION_PROVIDER=slack)")

    # ── Bildirim Provider ────────────────────────────────────────────────
    valid_providers = ["telegram", "discord", "slack", "all"]
    if NOTIFICATION_PROVIDER not in valid_providers:
        errors.append(f"NOTIFICATION_PROVIDER geçersiz: '{NOTIFICATION_PROVIDER}'. Geçerli: {valid_providers}")

    # ── DigitalOcean ──────────────────────────────────────────────────────
    if not DO_API_KEY:
        logging.warning("DO_API_KEY tanımlı değil — Gerçek resize aksiyonları devre dışı.")

    if not DO_DROPLET_ID:
        logging.warning("DO_DROPLET_ID tanımlı değil — Gerçek resize aksiyonları devre dışı.")

    # ── Metrik Toplama ────────────────────────────────────────────────────
    if COLLECT_INTERVAL_SECONDS < 5:
        errors.append(f"COLLECT_INTERVAL_SECONDS çok düşük: {COLLECT_INTERVAL_SECONDS} (minimum: 5)")

    if BUFFER_FLUSH_COUNT < 1:
        errors.append(f"BUFFER_FLUSH_COUNT geçersiz: {BUFFER_FLUSH_COUNT} (minimum: 1)")

    if ANOMALY_ZSCORE_THRESHOLD < 0.5 or ANOMALY_ZSCORE_THRESHOLD > 10.0:
        errors.append(f"ANOMALY_ZSCORE_THRESHOLD geçersiz: {ANOMALY_ZSCORE_THRESHOLD} (0.5-10.0 arası olmalı)")

    if DEBOUNCE_COUNT < 1:
        errors.append(f"DEBOUNCE_COUNT geçersiz: {DEBOUNCE_COUNT} (minimum: 1)")

    # ── VPS Planı ─────────────────────────────────────────────────────────
    if CURRENT_CPU_COUNT < 1:
        errors.append(f"CURRENT_CPU_COUNT geçersiz: {CURRENT_CPU_COUNT} (minimum: 1)")

    if CURRENT_RAM_GB < 0.25:
        errors.append(f"CURRENT_RAM_GB geçersiz: {CURRENT_RAM_GB} (minimum: 0.25)")

    if CURRENT_MONTHLY_COST_USD < 0:
        errors.append(f"CURRENT_MONTHLY_COST_USD geçersiz: {CURRENT_MONTHLY_COST_USD} (negatif olamaz)")

    # ── Dashboard ─────────────────────────────────────────────────────────
    if DASHBOARD_PORT < 1 or DASHBOARD_PORT > 65535:
        errors.append(f"DASHBOARD_PORT geçersiz: {DASHBOARD_PORT} (1-65535 arası olmalı)")

    # ── Hataları fırlat ───────────────────────────────────────────────────
    if errors:
        error_msg = "Yapılandırma doğrulama hataları:\n" + "\n".join(f"  - {e}" for e in errors)
        raise ConfigValidationError(error_msg)

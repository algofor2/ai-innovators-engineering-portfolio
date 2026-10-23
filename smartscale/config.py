"""
config.py — SmartScale Central Configuration Module

Loads the .env file and provides application-wide
configuration constants from a single source.
"""

import os
import logging
from pathlib import Path
from dotenv import load_dotenv

# Load the .env file from the project root
_BASE_DIR = Path(__file__).resolve().parent
load_dotenv(_BASE_DIR / ".env")

# -- Sensitive Data Privacy -------------------------------------------------------
# API keys are not held as module-level strings directly;
# they are provided through accessor functions. This way, all secrets
# are not visible when the module is imported.
_SENSITIVE_KEYS = set()

def _get(key: str, default=None, cast=str):
    """
    Reads an environment variable and casts it to the specified type.

    Args:
        key: Environment variable name.
        default: Default value to return if not found.
        cast: Casting function (str, int, float, bool).

    Returns:
        Cast value or default.
    """
    val = os.getenv(key, default)
    if val is None:
        return default
    if cast is bool:
        # Empty string returns default instead of False (security precaution)
        val_str = str(val).strip().lower()
        if val_str == "":
            return default  # Empty string -> use default value (True/False)
        return val_str in ("true", "1", "yes")
    try:
        return cast(val)
    except (ValueError, TypeError):
        return default


def _get_secret(key: str, default="") -> str:
    """
    Getter for sensitive data (API key, token). Registers the key in _SENSITIVE_KEYS.

    Args:
        key: Environment variable name.
        default: Value to return if not found.

    Returns:
        Sensitive value string.
    """
    val = os.getenv(key, default)
    if val:
        _SENSITIVE_KEYS.add(key)
    return val


def _mask_value(val: str) -> str:
    """
    Masks a sensitive value (shows only the first 4 and last 4 characters).

    Args:
        val: Original value.

    Returns:
        Masked value.
    """
    if len(val) <= 8:
        return "***"
    return f"{val[:4]}...{val[-4:]}"


# -- AI Provider -------------------------------------------------------------------
AI_PROVIDER: str = _get("AI_PROVIDER", "groq")

GROQ_API_KEY: str = _get_secret("GROQ_API_KEY")
GROQ_MODEL: str = _get("GROQ_MODEL", "llama-3.3-70b-versatile")

OPENAI_API_KEY: str = _get_secret("OPENAI_API_KEY")
OPENAI_MODEL: str = _get("OPENAI_MODEL", "gpt-4o-mini")

ANTHROPIC_API_KEY: str = _get_secret("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL: str = _get("ANTHROPIC_MODEL", "claude-3-haiku-20240307")

# -- Telegram ----------------------------------------------------------------------
TELEGRAM_BOT_TOKEN: str = _get_secret("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID: str = _get("TELEGRAM_CHAT_ID", "")

# -- Discord -----------------------------------------------------------------------
DISCORD_WEBHOOK_URL: str = _get_secret("DISCORD_WEBHOOK_URL")
DISCORD_BOT_NAME: str = _get("DISCORD_BOT_NAME", "SmartScale")

# -- Slack -------------------------------------------------------------------------
SLACK_WEBHOOK_URL: str = _get_secret("SLACK_WEBHOOK_URL")
SLACK_CHANNEL: str = _get("SLACK_CHANNEL", "")

# -- Notification Provider Preference ----------------------------------------------
# Valid values: "telegram", "discord", "slack", "all"
NOTIFICATION_PROVIDER: str = _get("NOTIFICATION_PROVIDER", "telegram")

# -- Current VPS Plan --------------------------------------------------------------
CURRENT_PLAN_NAME: str = _get("CURRENT_PLAN_NAME", "Basic-1vCPU-1GB")
CURRENT_CPU_COUNT: int = _get("CURRENT_CPU_COUNT", 1, int)
CURRENT_RAM_GB: float = _get("CURRENT_RAM_GB", 1.0, float)
CURRENT_MONTHLY_COST_USD: float = _get("CURRENT_MONTHLY_COST_USD", 6.0, float)

# -- Available Plans ---------------------------------------------------------------
AVAILABLE_PLANS: list = [
    {"name": "s-1vcpu-1gb", "cpu": 1, "ram_gb": 1, "monthly_usd": 6},
    {"name": "s-1vcpu-2gb", "cpu": 1, "ram_gb": 2, "monthly_usd": 12},
    {"name": "s-2vcpu-2gb", "cpu": 2, "ram_gb": 2, "monthly_usd": 18},
    {"name": "s-2vcpu-4gb", "cpu": 2, "ram_gb": 4, "monthly_usd": 24},
    {"name": "s-4vcpu-8gb", "cpu": 4, "ram_gb": 8, "monthly_usd": 48},
]

# -- DigitalOcean ------------------------------------------------------------------
DO_API_KEY: str = _get_secret("DO_API_KEY")
DO_DROPLET_ID: str = _get("DO_DROPLET_ID", "")
DO_DRY_RUN: bool = _get("DO_DRY_RUN", True, bool)

# -- Database -----------------------------------------------------------------------
DB_PATH: str = _get("DB_PATH", str(_BASE_DIR / "smartscale.db"))

# -- Metric Collection --------------------------------------------------------------
COLLECT_INTERVAL_SECONDS: int = _get("COLLECT_INTERVAL_SECONDS", 10, int)
BUFFER_FLUSH_COUNT: int = _get("BUFFER_FLUSH_COUNT", 6, int)
HARD_CPU_THRESHOLD: float = _get("HARD_CPU_THRESHOLD", 85.0, float)
HARD_RAM_THRESHOLD: float = _get("HARD_RAM_THRESHOLD", 90.0, float)
SCALE_IN_CPU_THRESHOLD: float = _get("SCALE_IN_CPU_THRESHOLD", 20.0, float)
ANOMALY_ZSCORE_THRESHOLD: float = _get("ANOMALY_ZSCORE_THRESHOLD", 2.5, float)
DEBOUNCE_COUNT: int = _get("DEBOUNCE_COUNT", 3, int)

# -- Horizontal Scaling Settings ----------------------------------------------------
DO_BASE_DROPLET_SIZE: str = _get("DO_BASE_DROPLET_SIZE", "s-1vcpu-1gb")
DO_LOAD_BALANCER_ID: str = _get("DO_LOAD_BALANCER_ID", "")
DO_BASE_SNAPSHOT_ID: str = _get("DO_BASE_SNAPSHOT_ID", "")
MIN_INSTANCES: int = _get("MIN_INSTANCES", 1, int)
MAX_INSTANCES: int = _get("MAX_INSTANCES", 5, int)

# -- Dashboard ---------------------------------------------------------------------
# Post-internship maintenance: synthetic storage writes require explicit opt-in.
DASHBOARD_DEMO_MODE: bool = _get("DASHBOARD_DEMO_MODE", False, bool)
DASHBOARD_HOST: str = _get("DASHBOARD_HOST", "0.0.0.0")
DASHBOARD_PORT: int = _get("DASHBOARD_PORT", 5000, int)
DASHBOARD_DEBUG: bool = _get("DASHBOARD_DEBUG", False, bool)
DASHBOARD_USERNAME: str = _get("DASHBOARD_USERNAME", "admin")
DASHBOARD_PASSWORD: str = _get("DASHBOARD_PASSWORD", "")

# -- Logging -----------------------------------------------------------------------
LOG_LEVEL: str = _get("LOG_LEVEL", "INFO").upper()
LOG_FILE: str = _get("LOG_FILE", str(_BASE_DIR / "smartscale.log"))


def setup_logging() -> None:
    """
    Sets up application-wide logging to both file and console.
    Adds the sensitive data filter (SanitizeFilter) to all handlers.
    Controls log file size with rotation.
    """
    import logging.handlers
    from utils import SanitizeFilter

    numeric_level = getattr(logging, LOG_LEVEL, logging.INFO)
    fmt = "%(asctime)s [%(levelname)s] %(name)s — %(message)s"
    datefmt = "%Y-%m-%d %H:%M:%S"

    handlers = [
        logging.StreamHandler(),
        # 10MB max, 5 backup files
        logging.handlers.RotatingFileHandler(
            LOG_FILE,
            maxBytes=10 * 1024 * 1024,  # 10 MB
            backupCount=5,
            encoding="utf-8",
        ),
    ]

    # Add sensitive data filter to all handlers
    sanitize_filter = SanitizeFilter()
    for handler in handlers:
        handler.addFilter(sanitize_filter)

    logging.basicConfig(level=numeric_level, format=fmt, datefmt=datefmt, handlers=handlers)


class ConfigValidationError(Exception):
    """Configuration validation error."""
    pass


def validate_config() -> None:
    """
    Validates all required configuration fields.

    Raises ConfigValidationError if any required field is missing or invalid.

    Raises:
        ConfigValidationError: If a required field is missing or invalid.
    """
    errors = []

    # -- AI Provider ----------------------------------------------------------------
    valid_providers = ["groq", "openai", "claude"]
    if AI_PROVIDER not in valid_providers:
        errors.append(f"AI_PROVIDER is invalid: '{AI_PROVIDER}'. Valid: {valid_providers}")

    if AI_PROVIDER == "groq" and not GROQ_API_KEY:
        errors.append("GROQ_API_KEY is not defined (AI_PROVIDER=groq)")

    if AI_PROVIDER == "openai" and not OPENAI_API_KEY:
        errors.append("OPENAI_API_KEY is not defined (AI_PROVIDER=openai)")

    if AI_PROVIDER == "claude" and not ANTHROPIC_API_KEY:
        errors.append("ANTHROPIC_API_KEY is not defined (AI_PROVIDER=claude)")

    # -- Telegram (optional but strongly recommended) --------------------------------
    if not TELEGRAM_BOT_TOKEN:
        logging.warning("TELEGRAM_BOT_TOKEN is not defined — Telegram notifications disabled.")

    if not TELEGRAM_CHAT_ID:
        logging.warning("TELEGRAM_CHAT_ID is not defined — Telegram notifications disabled.")

    # -- Discord (optional) ----------------------------------------------------------
    if NOTIFICATION_PROVIDER == "discord" and not DISCORD_WEBHOOK_URL:
        errors.append("DISCORD_WEBHOOK_URL is not defined (NOTIFICATION_PROVIDER=discord)")

    # -- Slack (optional) ------------------------------------------------------------
    if NOTIFICATION_PROVIDER == "slack" and not SLACK_WEBHOOK_URL:
        errors.append("SLACK_WEBHOOK_URL is not defined (NOTIFICATION_PROVIDER=slack)")

    # -- Notification Provider --------------------------------------------------------
    valid_providers = ["telegram", "discord", "slack", "all"]
    if NOTIFICATION_PROVIDER not in valid_providers:
        errors.append(f"NOTIFICATION_PROVIDER is invalid: '{NOTIFICATION_PROVIDER}'. Valid: {valid_providers}")

    # -- DigitalOcean ----------------------------------------------------------------
    if not DO_API_KEY:
        logging.warning("DO_API_KEY is not defined — Real resize actions disabled.")

    if not DO_DROPLET_ID:
        logging.warning("DO_DROPLET_ID is not defined — Real resize actions disabled.")

    # -- Metric Collection -----------------------------------------------------------
    if COLLECT_INTERVAL_SECONDS < 5:
        errors.append(f"COLLECT_INTERVAL_SECONDS too low: {COLLECT_INTERVAL_SECONDS} (minimum: 5)")

    if BUFFER_FLUSH_COUNT < 1:
        errors.append(f"BUFFER_FLUSH_COUNT is invalid: {BUFFER_FLUSH_COUNT} (minimum: 1)")

    if HARD_CPU_THRESHOLD < 1.0 or HARD_CPU_THRESHOLD > 100.0:
        errors.append(f"HARD_CPU_THRESHOLD is invalid: {HARD_CPU_THRESHOLD} (must be 1-100)")

    if SCALE_IN_CPU_THRESHOLD < 1.0 or SCALE_IN_CPU_THRESHOLD > HARD_CPU_THRESHOLD:
        errors.append(f"SCALE_IN_CPU_THRESHOLD is invalid: {SCALE_IN_CPU_THRESHOLD} (must be less than HARD_CPU_THRESHOLD)")

    if DEBOUNCE_COUNT < 1:
        errors.append(f"DEBOUNCE_COUNT is invalid: {DEBOUNCE_COUNT} (minimum: 1)")

    if ANOMALY_ZSCORE_THRESHOLD < 1.0 or ANOMALY_ZSCORE_THRESHOLD > 10.0:
        errors.append(f"ANOMALY_ZSCORE_THRESHOLD is invalid: {ANOMALY_ZSCORE_THRESHOLD} (must be 1-10)")

    if CURRENT_MONTHLY_COST_USD < 0:
        errors.append(f"CURRENT_MONTHLY_COST_USD is invalid: {CURRENT_MONTHLY_COST_USD} (cannot be negative)")

    # -- Horizontal Scaling -----------------------------------------------------------
    if not DO_LOAD_BALANCER_ID:
        logging.warning("DO_LOAD_BALANCER_ID is not defined — Required for Horizontal Scaling.")

    if not DO_BASE_SNAPSHOT_ID:
        logging.warning("DO_BASE_SNAPSHOT_ID is not defined — Required for creating new droplets.")
        
    if MIN_INSTANCES < 1:
        errors.append(f"MIN_INSTANCES is invalid: {MIN_INSTANCES} (minimum: 1)")

    if MAX_INSTANCES < MIN_INSTANCES:
        errors.append(f"MAX_INSTANCES is invalid: {MAX_INSTANCES} (cannot be less than MIN_INSTANCES)")

    # -- Dashboard -------------------------------------------------------------------
    if DASHBOARD_PORT < 1 or DASHBOARD_PORT > 65535:
        errors.append(f"DASHBOARD_PORT is invalid: {DASHBOARD_PORT} (must be 1-65535)")

    if not DASHBOARD_PASSWORD:
        errors.append("DASHBOARD_PASSWORD is not defined — Dashboard security disabled.")

    # -- Raise errors ----------------------------------------------------------------
    if errors:
        error_msg = "Configuration validation errors:\n" + "\n".join(f"  - {e}" for e in errors)
        raise ConfigValidationError(error_msg)

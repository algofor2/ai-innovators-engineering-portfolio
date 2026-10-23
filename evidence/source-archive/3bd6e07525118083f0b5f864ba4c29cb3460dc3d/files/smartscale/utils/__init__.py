"""
utils/log_sanitizer.py — SmartScale Log Filtresi

Log mesajlarında hassas bilgileri (API key, token, password vb.)
gizleyerek güvenliği sağlar.
"""

import re
from typing import List


# Hassas bilgi desenleri (regex)
_SENSITIVE_PATTERNS: List[re.Pattern] = [
    # API Key'ler
    re.compile(r'(gsk_[a-zA-Z0-9]{6,})', re.IGNORECASE),  # Groq
    re.compile(r'(sk-[a-zA-Z0-9]{6,})', re.IGNORECASE),   # OpenAI
    re.compile(r'(sk-ant-[a-zA-Z0-9]{6,})', re.IGNORECASE),  # Anthropic
    re.compile(r'(xoxb-[a-zA-Z0-9-]+)', re.IGNORECASE),   # Slack

    # Telegram Token (bot:XXXXX/XXXXXXXX)
    re.compile(r'(\d{9,}:[A-Za-z0-9_-]{35})'),  # Telegram Bot Token

    # DigitalOcean Token
    re.compile(r'(dop_v1_[a-f0-9]{64})', re.IGNORECASE),  # DO Token

    # Genel API key desenleri
    re.compile(r'((?:api[_-]?key|apikey|token|secret|password|passwd|pwd)[=:]\s*["\']?)([^\s"\']{6,})', re.IGNORECASE),
]

# Gizleme yerine kullanılacak metin
_MASK = "***REDACTED***"


def sanitize_log_message(message: str) -> str:
    """
    Log mesajındaki hassas bilgileri gizler.

    API key'ler, token'lar ve password'leri maskelenmiş hale getirir.

    Args:
        message: Orijinal log mesajı.

    Returns:
        Hassas bilgileri gizlenmiş log mesajı.

    Example:
        >>> sanitize_log_message("API Key: gsk_abc123xyz789...")
        "API Key: ***REDACTED***"
    """
    if not message:
        return message

    sanitized = message
    for pattern in _SENSITIVE_PATTERNS:
        sanitized = pattern.sub(_MASK, sanitized)

    return sanitized


class SanitizeFilter:
    """
    Python logging için özel bir filtre sınıfı.

    Tüm log kayıtlarındaki hassas bilgileri otomatik olarak gizler.
    """

    def filter(self, record):
        """
        Log kaydını filtreler.

        Args:
            record: Log kaydı nesnesi.

        Returns:
            True (her zaman, kayıt işlenmeye devam eder).
        """
        if hasattr(record, 'msg') and isinstance(record.msg, str):
            record.msg = sanitize_log_message(record.msg)

        if hasattr(record, 'args') and record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    sanitize_log_message(str(arg)) if isinstance(arg, str) else arg
                    for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: sanitize_log_message(str(v)) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }

        return True

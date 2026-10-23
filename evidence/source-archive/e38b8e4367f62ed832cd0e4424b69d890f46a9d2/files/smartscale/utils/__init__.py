"""
utils/log_sanitizer.py — SmartScale Log Filter

Hides sensitive information (API keys, tokens, passwords, etc.)
in log messages for security.
"""

import re
from typing import List


# Sensitive data patterns (regex)
_SENSITIVE_PATTERNS: List[re.Pattern] = [
    # API Keys
    re.compile(r'(gsk_[a-zA-Z0-9]{6,})', re.IGNORECASE),  # Groq
    re.compile(r'(sk-[a-zA-Z0-9]{6,})', re.IGNORECASE),   # OpenAI
    re.compile(r'(sk-ant-[a-zA-Z0-9]{6,})', re.IGNORECASE),  # Anthropic
    re.compile(r'(xoxb-[a-zA-Z0-9-]+)', re.IGNORECASE),   # Slack

    # Telegram Token (bot:XXXXX/XXXXXXXX)
    re.compile(r'(\d{9,}:[A-Za-z0-9_-]{35})'),  # Telegram Bot Token

    # DigitalOcean Token
    re.compile(r'(dop_v1_[a-f0-9]{64})', re.IGNORECASE),  # DO Token

    # Generic API key patterns
    re.compile(r'((?:api[_-]?key|apikey|token|secret|password|passwd|pwd)[=:]\s*["\']?)([^\s"\']{6,})', re.IGNORECASE),
]

# Text to use instead of masking
_MASK = "***REDACTED***"


def sanitize_log_message(message: str) -> str:
    """
    Hides sensitive information in log messages.

    Masks API keys, tokens, and passwords.

    Args:
        message: Original log message.

    Returns:
        Log message with sensitive data hidden.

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
    Custom filter class for Python logging.

    Automatically hides sensitive information in all log records.
    """

    def filter(self, record):
        """
        Filters a log record.

        Args:
            record: Log record object.

        Returns:
            True (always, the record continues to be processed).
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

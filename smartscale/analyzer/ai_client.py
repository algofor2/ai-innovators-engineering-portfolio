"""
analyzer/ai_client.py — SmartScale AI Client

Sends requests to Groq, OpenAI, or Claude API; gets scaling
recommendations for server metrics. Provider selection is determined
by the AI_PROVIDER variable in config.

Common interface:
    get_ai_recommendation(metrics: dict) -> dict
"""

import json
import logging
import time
import threading
from typing import Dict, List, Optional

import requests

import config
from analyzer.prompts import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE
from database import db_manager

logger = logging.getLogger(__name__)

# Safe default response on error
_FALLBACK_RESPONSE: Dict = {
    "action": "no_action",
    "confidence": "low",
    "reasoning": "AI response could not be obtained or parsed.",
    "predicted_pattern": None,
    "estimated_monthly_cost_impact_usd": 0,
    "recommended_plan": config.CURRENT_PLAN_NAME,
}

# Request timeout (seconds)
_REQUEST_TIMEOUT = 30

# -- Exponential Backoff Settings --------------------------------------------------
_MAX_RETRIES = 3  # Maximum number of attempts (including the first)
_BASE_DELAY = 2.0  # Initial delay (seconds)
_MAX_DELAY = 30.0  # Maximum delay (seconds)
_BACKOFF_MULTIPLIER = 2.0  # Multiplier

# -- Rate Limiting -----------------------------------------------------------------
_rate_limit_lock = threading.Lock()
_api_call_timestamps: List[float] = []  # Recent API call timestamps
_MAX_CALLS_PER_MINUTE = 10  # Maximum API calls per minute


# -- Helper Functions --------------------------------------------------------------

def _check_rate_limit() -> bool:
    """
    Checks the rate limit.

    Returns False if more than _MAX_CALLS_PER_MINUTE calls were made
    in the last 1 minute.

    Returns:
        True -> allow, False -> limit exceeded
    """
    now = time.time()
    with _rate_limit_lock:
        # Filter calls from the last 1 minute
        _api_call_timestamps[:] = [
            ts for ts in _api_call_timestamps if now - ts < 60
        ]
        if len(_api_call_timestamps) >= _MAX_CALLS_PER_MINUTE:
            logger.warning(
                "AI API rate limit exceeded: %d calls in the last 1 minute (limit: %d)",
                len(_api_call_timestamps), _MAX_CALLS_PER_MINUTE
            )
            return False
        _api_call_timestamps.append(now)
        return True


def _get_backoff_delay(attempt: int) -> float:
    """
    Calculates the exponential backoff delay.

    Args:
        attempt: Attempt number (0-based).

    Returns:
        Delay (seconds).
    """
    delay = _BASE_DELAY * (_BACKOFF_MULTIPLIER ** attempt)
    return min(delay, _MAX_DELAY)


def _build_user_prompt(metrics: Dict) -> str:
    """
    Builds the user prompt by filling in the USER_PROMPT_TEMPLATE from the metrics dict.

    Args:
        metrics: Summary dict from the collector
                 (keys: cpu_avg, cpu_max, ram_avg, ram_max, top_processes).

    Returns:
        Formatted user prompt.
    """
    # Top process format
    procs = metrics.get("top_processes", [])
    if procs:
        proc_lines = "\n".join(
            f"  - {p.get('name','?')}: CPU {p.get('cpu',0):.1f}%  MEM {p.get('mem',0):.1f}%"
            for p in procs
        )
    else:
        proc_lines = "  No data."

    # Past 7-day hourly pattern
    seven_days_ago = int(time.time()) - 7 * 24 * 3600
    hourly_rows = db_manager.get_hourly_summaries(since_ts=seven_days_ago)
    if hourly_rows:
        # Simple statistics
        cpu_avgs = [r["cpu_avg"] for r in hourly_rows if r["cpu_avg"] is not None]
        ram_avgs = [r["ram_avg"] for r in hourly_rows if r["ram_avg"] is not None]
        hist_summary = (
            f"Last 7 days ({len(hourly_rows)} hourly data points): "
            f"CPU avg={sum(cpu_avgs)/len(cpu_avgs):.1f}% max={max(cpu_avgs):.1f}% | "
            f"RAM avg={sum(ram_avgs)/len(ram_avgs):.1f}% max={max(ram_avgs):.1f}%"
        ) if cpu_avgs else "Insufficient historical data (less than 7 days)."
    else:
        hist_summary = "No historical data collected yet."

    # Last 5 events
    recent_event_rows = db_manager.get_recent_events(limit=5)
    if recent_event_rows:
        event_lines = "\n".join(
            f"  [{r['event_type']}] {r['ai_comment'] or r['action_taken'] or '-'}"
            for r in recent_event_rows
        )
    else:
        event_lines = "  No recorded events."

    # Available plan list
    plan_lines = "\n".join(
        f"  - {p['name']}: {p['cpu']} vCPU / {p['ram_gb']} GB RAM — ${p['monthly_usd']}/mo"
        for p in config.AVAILABLE_PLANS
    )

    return USER_PROMPT_TEMPLATE.format(
        current_plan_name=config.CURRENT_PLAN_NAME,
        current_cpu=config.CURRENT_CPU_COUNT,
        current_ram=config.CURRENT_RAM_GB,
        current_monthly_cost=config.CURRENT_MONTHLY_COST_USD,
        cpu_avg=metrics.get("cpu_avg", 0),
        cpu_max=metrics.get("cpu_max", 0),
        ram_avg=metrics.get("ram_avg", 0),
        ram_max=metrics.get("ram_max", 0),
        top_processes=proc_lines,
        historical_pattern_summary=hist_summary,
        recent_events=event_lines,
        available_plans_with_prices=plan_lines,
    )


def _parse_json_response(raw_text: str) -> Optional[Dict]:
    """
    Parses a JSON object from the AI response.

    Some models may wrap the response in a ```json ... ``` block;
    this case is also handled.

    Args:
        raw_text: Raw text from the API.

    Returns:
        dict or None (on parse error).
    """
    text = raw_text.strip()
    # Clean markdown code block
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1]) if len(lines) > 2 else text
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to find content between curly braces
        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            try:
                return json.loads(text[start:end])
            except json.JSONDecodeError:
                pass
    return None


def _validate_ai_response(parsed: Dict) -> bool:
    """
    Validates the AI response:
    - action must be in ["scale_up", "scale_down", "no_action"]
    - If scale_up/scale_down, recommended_plan must be a name in AVAILABLE_PLANS
    - confidence must be in ["low", "medium", "high"]
    - estimated_monthly_cost_impact_usd must be a number
    """
    action = parsed.get("action")
    if action not in ("scale_up", "scale_down", "no_action"):
        return False

    confidence = parsed.get("confidence")
    if confidence not in ("low", "medium", "high"):
        return False

    if action in ("scale_up", "scale_down"):
        recommended_plan = parsed.get("recommended_plan")
        available_plan_names = [p["name"] for p in config.AVAILABLE_PLANS]
        if recommended_plan not in available_plan_names:
            return False

    cost = parsed.get("estimated_monthly_cost_impact_usd")
    if not isinstance(cost, (int, float)):
        return False

    return True


# -- Provider Implementations ------------------------------------------------------

def _call_groq(messages: list) -> str:
    """
    Sends a request to the Groq API and returns the raw text response.

    Args:
        messages: Message list in OpenAI format.

    Returns:
        Text content of the model response.

    Raises:
        requests.HTTPError: If the API returns 4xx/5xx.
    """
    headers = {
        "Authorization": f"Bearer {config.GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": config.GROQ_MODEL,
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": 512,
    }
    resp = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers=headers,
        json=payload,
        timeout=_REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _call_openai(messages: list) -> str:
    """
    Sends a request to the OpenAI Chat Completions API.

    Args:
        messages: Message list in OpenAI format.

    Returns:
        Text content of the model response.

    Raises:
        requests.HTTPError: If the API returns 4xx/5xx.
    """
    headers = {
        "Authorization": f"Bearer {config.OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": config.OPENAI_MODEL,
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": 512,
    }
    resp = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers=headers,
        json=payload,
        timeout=_REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _call_claude(messages: list, system: str) -> str:
    """
    Sends a request to the Anthropic Messages API.

    Args:
        messages: Message list converted to Anthropic format.
        system: System prompt (sent as a separate parameter).

    Returns:
        Text content of the model response.

    Raises:
        requests.HTTPError: If the API returns 4xx/5xx.
    """
    headers = {
        "x-api-key": config.ANTHROPIC_API_KEY,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
    }
    # Anthropic format: system is separate, only user/assistant messages
    claude_msgs = [m for m in messages if m["role"] != "system"]
    payload = {
        "model": config.ANTHROPIC_MODEL,
        "system": system,
        "messages": claude_msgs,
        "max_tokens": 512,
        "temperature": 0.1,
    }
    resp = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers=headers,
        json=payload,
        timeout=_REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()["content"][0]["text"]


# -- Main Interface ----------------------------------------------------------------

def get_ai_recommendation(metrics: Dict, provider: Optional[str] = None) -> Dict:
    """
    Gets a scaling recommendation from AI for the given metrics.

    Retry logic: retries up to _MAX_RETRIES with exponential backoff.
    If rate limit is exceeded, returns fallback response directly.

    Args:
        metrics: Summary dict from the collector
                 (cpu_avg, cpu_max, ram_avg, ram_max, top_processes).
        provider: "groq" | "openai" | "claude". If None, uses config.AI_PROVIDER.

    Returns:
        dict containing the following keys:
          - action: "scale_up" | "scale_down" | "no_action"
          - confidence: "low" | "medium" | "high"
          - reasoning: str
          - predicted_pattern: str | None
          - estimated_monthly_cost_impact_usd: float
          - recommended_plan: str
    """
    # Rate limit check
    if not _check_rate_limit():
        logger.warning("Rate limit exceeded, using fallback response.")
        result = _FALLBACK_RESPONSE.copy()
        result["reasoning"] = "Local AI API rate limit exceeded; recommendation was not requested."
        db_manager.insert_event(
            event_type="ai_analysis",
            severity="warning",
            raw_snapshot=metrics,
            ai_comment=result,
        )
        return result

    active_provider = provider or config.AI_PROVIDER
    user_prompt = _build_user_prompt(metrics)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    def _attempt() -> Optional[Dict]:
        """Makes a single API attempt; returns parsed dict or None."""
        try:
            if active_provider == "groq":
                raw = _call_groq(messages)
            elif active_provider == "openai":
                raw = _call_openai(messages)
            elif active_provider == "claude":
                raw = _call_claude(messages, SYSTEM_PROMPT)
            else:
                logger.error("Unknown AI provider: %s", active_provider)
                return None

            parsed = _parse_json_response(raw)
            if parsed is None:
                logger.warning("AI response could not be parsed as JSON. Raw: %.200s", raw)
                return None
                
            if not _validate_ai_response(parsed):
                logger.warning("AI response validation failed. Raw: %.200s", raw)
                return None
                
            return parsed

        except requests.HTTPError as exc:
            status_code = exc.response.status_code if exc.response is not None else 0
            if status_code == 429:
                # Rate limited by API — wait longer
                logger.warning("AI API rate limit (429): %s", exc)
                # In case of 429, wait longer on the next attempt
                return None
            else:
                logger.error("AI API HTTP error (%s): %s", active_provider, exc)
        except requests.RequestException as exc:
            logger.error("AI API connection error (%s): %s", active_provider, exc)
        except Exception as exc:
            logger.error("AI client unexpected error: %s", exc, exc_info=True)
        return None

    # Exponential backoff with interruptible sleep
    _stop_event = threading.Event()
    result = None
    for attempt in range(_MAX_RETRIES):
        result = _attempt()
        if result is not None:
            break

        if attempt < _MAX_RETRIES - 1:
            delay = _get_backoff_delay(attempt)
            logger.info(
                "AI attempt %d/%d failed, retrying in %.1f seconds...",
                attempt + 1, _MAX_RETRIES, delay
            )
            _stop_event.wait(timeout=delay)

    if result is None:
        logger.warning(
            "AI recommendation could not be obtained after %d attempts, using fallback response.",
            _MAX_RETRIES
        )
        result = _FALLBACK_RESPONSE.copy()

    # Log the event
    db_manager.insert_event(
        event_type="ai_analysis",
        severity="info",
        raw_snapshot=metrics,
        ai_comment=result,
    )

    logger.info(
        "AI recommendation: action=%s confidence=%s",
        result.get("action"), result.get("confidence"),
    )
    return result

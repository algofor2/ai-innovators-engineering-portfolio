"""
analyzer/ai_client.py — SmartScale AI İstemcisi

Groq, OpenAI veya Claude API'sine istek atar; AI'dan sunucu metrikleri
için ölçekleme önerisi alır. Provider seçimi config'deki AI_PROVIDER
değişkeniyle belirlenir.

Ortak arayüz:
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

# Hata durumunda güvenli varsayılan yanıt
_FALLBACK_RESPONSE: Dict = {
    "action": "no_action",
    "confidence": "low",
    "reasoning": "AI cevabı alınamadı veya parse edilemedi.",
    "predicted_pattern": None,
    "estimated_monthly_cost_impact_usd": 0,
    "recommended_plan": config.CURRENT_PLAN_NAME,
}

# İstek timeout (saniye)
_REQUEST_TIMEOUT = 30

# ── Exponential Backoff Ayarları ──────────────────────────────────────────────
_MAX_RETRIES = 3  # Maksimum deneme sayısı (ilk deneme dahil)
_BASE_DELAY = 2.0  # İlk bekleme süresi (saniye)
_MAX_DELAY = 30.0  # Maksimum bekleme süresi (saniye)
_BACKOFF_MULTIPLIER = 2.0  # Çarpan

# ── Rate Limiting ─────────────────────────────────────────────────────────────
_rate_limit_lock = threading.Lock()
_api_call_timestamps: List[float] = []  # Son API çağrı zamanları
_MAX_CALLS_PER_MINUTE = 10  # Dakikada maksimum API çağrısı


# ── Yardımcı Fonksiyonlar ─────────────────────────────────────────────────────

def _check_rate_limit() -> bool:
    """
    Rate limit kontrolü yapar.

    Son 1 dakika içinde _MAX_CALLS_PER_MINUTE'dan fazla çağrı yapıldıysa
    False döndürür.

    Returns:
        True → izin ver, False → limit aşıldı
    """
    now = time.time()
    with _rate_limit_lock:
        # Son 1 dakikadaki çağrıları filtrele
        _api_call_timestamps[:] = [
            ts for ts in _api_call_timestamps if now - ts < 60
        ]
        if len(_api_call_timestamps) >= _MAX_CALLS_PER_MINUTE:
            logger.warning(
                "AI API rate limit aşıldı: son 1 dakikada %d çağrı yapıldı (limit: %d)",
                len(_api_call_timestamps), _MAX_CALLS_PER_MINUTE
            )
            return False
        _api_call_timestamps.append(now)
        return True


def _get_backoff_delay(attempt: int) -> float:
    """
    Exponential backoff bekleme süresini hesaplar.

    Args:
        attempt: Deneme sırası (0'dan başlar).

    Returns:
        Bekleme süresi (saniye).
    """
    delay = _BASE_DELAY * (_BACKOFF_MULTIPLIER ** attempt)
    return min(delay, _MAX_DELAY)


def _build_user_prompt(metrics: Dict) -> str:
    """
    metrics dict'inden USER_PROMPT_TEMPLATE'i doldurarak hazır prompt döndürür.

    Args:
        metrics: collector'dan gelen özet dict
                 (cpu_avg, cpu_max, ram_avg, ram_max, top_processes anahtarları).

    Returns:
        Formatlanmış kullanıcı prompt'u.
    """
    # Top process formatı
    procs = metrics.get("top_processes", [])
    if procs:
        proc_lines = "\n".join(
            f"  - {p.get('name','?')}: CPU {p.get('cpu',0):.1f}%  MEM {p.get('mem',0):.1f}%"
            for p in procs
        )
    else:
        proc_lines = "  Bilgi yok."

    # Geçmiş 7 günlük saatlik pattern
    seven_days_ago = int(time.time()) - 7 * 24 * 3600
    hourly_rows = db_manager.get_hourly_summaries(since_ts=seven_days_ago)
    if hourly_rows:
        # Basit istatistik
        cpu_avgs = [r["cpu_avg"] for r in hourly_rows if r["cpu_avg"] is not None]
        ram_avgs = [r["ram_avg"] for r in hourly_rows if r["ram_avg"] is not None]
        hist_summary = (
            f"Son 7 gün ({len(hourly_rows)} saatlik veri): "
            f"CPU ort={sum(cpu_avgs)/len(cpu_avgs):.1f}% maks={max(cpu_avgs):.1f}% | "
            f"RAM ort={sum(ram_avgs)/len(ram_avgs):.1f}% maks={max(ram_avgs):.1f}%"
        ) if cpu_avgs else "Yeterli geçmiş veri yok (7 günden az)."
    else:
        hist_summary = "Henüz geçmiş veri toplanmadı."

    # Son 5 olay
    recent_event_rows = db_manager.get_recent_events(limit=5)
    if recent_event_rows:
        event_lines = "\n".join(
            f"  [{r['event_type']}] {r['ai_comment'] or r['action_taken'] or '-'}"
            for r in recent_event_rows
        )
    else:
        event_lines = "  Kayıtlı olay yok."

    # Mevcut plan listesi
    plan_lines = "\n".join(
        f"  - {p['name']}: {p['cpu']} vCPU / {p['ram_gb']} GB RAM — ${p['monthly_usd']}/ay"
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
    AI yanıtından JSON nesnesi ayrıştırır.

    Bazı modeller yanıtı ```json ... ``` bloğuna sarabilir;
    bu durumu da ele alır.

    Args:
        raw_text: API'den dönen ham metin.

    Returns:
        dict veya None (parse hatası).
    """
    text = raw_text.strip()
    # Markdown kod bloğunu temizle
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1]) if len(lines) > 2 else text
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Süslü parantez arasını bulmaya çalış
        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            try:
                return json.loads(text[start:end])
            except json.JSONDecodeError:
                pass
    return None


# ── Provider İmplementasyonları ───────────────────────────────────────────────

def _call_groq(messages: list) -> str:
    """
    Groq API'sine istek atar ve raw metin yanıtı döndürür.

    Args:
        messages: OpenAI formatında mesaj listesi.

    Returns:
        Model yanıtının metin içeriği.

    Raises:
        requests.HTTPError: API 4xx/5xx döndürürse.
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
    OpenAI Chat Completions API'sine istek atar.

    Args:
        messages: OpenAI formatında mesaj listesi.

    Returns:
        Model yanıtının metin içeriği.

    Raises:
        requests.HTTPError: API 4xx/5xx döndürürse.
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
    Anthropic Messages API'sine istek atar.

    Args:
        messages: Anthropic formatına dönüştürülmüş mesaj listesi.
        system: System prompt (ayrı parametre olarak gönderilir).

    Returns:
        Model yanıtının metin içeriği.

    Raises:
        requests.HTTPError: API 4xx/5xx döndürürse.
    """
    headers = {
        "x-api-key": config.ANTHROPIC_API_KEY,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
    }
    # Anthropic formatı: system ayrı, sadece user/assistant mesajları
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


# ── Ana Arayüz ────────────────────────────────────────────────────────────────

def get_ai_recommendation(metrics: Dict, provider: Optional[str] = None) -> Dict:
    """
    Verilen metrikler için AI'dan ölçekleme önerisi alır.

    Retry mantığı: exponential backoff ile _MAX_RETRIES'a kadar tekrar dener.
    Rate limit aşıldıysa direkt fallback yanıtı döner.

    Args:
        metrics: collector'dan gelen özet dict
                 (cpu_avg, cpu_max, ram_avg, ram_max, top_processes).
        provider: "groq" | "openai" | "claude". None ise config.AI_PROVIDER.

    Returns:
        Aşağıdaki anahtarları içeren dict:
          - action: "scale_up" | "scale_down" | "no_action"
          - confidence: "low" | "medium" | "high"
          - reasoning: str
          - predicted_pattern: str | None
          - estimated_monthly_cost_impact_usd: float
          - recommended_plan: str
    """
    # Rate limit kontrolü
    if not _check_rate_limit():
        logger.warning("Rate limit aşıldı, fallback yanıt kullanılıyor.")
        result = _FALLBACK_RESPONSE.copy()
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
        """Tek bir API denemesi yapar; parse edilmiş dict veya None döner."""
        try:
            if active_provider == "groq":
                raw = _call_groq(messages)
            elif active_provider == "openai":
                raw = _call_openai(messages)
            elif active_provider == "claude":
                raw = _call_claude(messages, SYSTEM_PROMPT)
            else:
                logger.error("Bilinmeyen AI provider: %s", active_provider)
                return None

            parsed = _parse_json_response(raw)
            if parsed is None:
                logger.warning("AI yanıtı JSON parse edilemedi. Ham: %.200s", raw)
            else:
                action = parsed.get("action")
                valid_actions = ["scale_up", "scale_down", "no_action"]
                if action not in valid_actions:
                    logger.warning("AI yanıtı geçersiz action içeriyor: %s. Ham: %.200s", action, raw)
                    parsed = None
                elif action in ["scale_up", "scale_down"]:
                    recommended_plan = parsed.get("recommended_plan")
                    available_plan_names = [p["name"] for p in config.AVAILABLE_PLANS]
                    if recommended_plan not in available_plan_names:
                        logger.warning(
                            "AI yanıtı geçersiz recommended_plan içeriyor: %s. Ham: %.200s",
                            recommended_plan,
                            raw
                        )
                        parsed = None
            return parsed

        except requests.HTTPError as exc:
            status_code = exc.response.status_code if exc.response is not None else 0
            if status_code == 429:
                # Rate limited by API — daha uzun bekle
                logger.warning("AI API rate limit (429): %s", exc)
                # 429 durumunda bir sonraki deneme daha uzun beklesin
                return None
            else:
                logger.error("AI API HTTP hatası (%s): %s", active_provider, exc)
        except requests.RequestException as exc:
            logger.error("AI API bağlantı hatası (%s): %s", active_provider, exc)
        except Exception as exc:
            logger.error("AI istemci beklenmedik hata: %s", exc, exc_info=True)
        return None

    # Exponential backoff ile deneme (interruptible sleep)
    result = None
    for attempt in range(_MAX_RETRIES):
        result = _attempt()
        if result is not None:
            break

        if attempt < _MAX_RETRIES - 1:
            delay = _get_backoff_delay(attempt)
            logger.info(
                "AI deneme %d/%d başarısız, %.1f saniye sonra tekrar deneniyor...",
                attempt + 1, _MAX_RETRIES, delay
            )
            # Interruptible sleep: stop_event varsa daha erken durabilir
            _stop_event = threading.Event()
            _stop_event.wait(timeout=delay)

    if result is None:
        logger.warning(
            "AI önerisi %d deneme sonra alınamadı, fallback yanıt kullanılıyor.",
            _MAX_RETRIES
        )
        result = _FALLBACK_RESPONSE.copy()

    # Olayı kaydet
    db_manager.insert_event(
        event_type="ai_analysis",
        severity="info",
        raw_snapshot=metrics,
        ai_comment=result,
    )

    logger.info(
        "AI önerisi: action=%s confidence=%s",
        result.get("action"), result.get("confidence"),
    )
    return result

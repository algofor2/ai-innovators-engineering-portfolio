"""
dashboard/app.py — SmartScale Web Dashboard

Basit Flask uygulaması:
  GET /              → Son 24 saatlik raw metrikler + son 10 event tablosu
  GET /api/metrics   → Son 24 saatlik metrikler (JSON)
  GET /api/events    → Son olaylar (JSON)
  GET /health        → Sağlık kontrolü (uptime check için)
  GET /login         → Giriş sayfası
  POST /login        → Giriş işlemi

Çalıştırma:
    python dashboard/app.py

NOT: Production'da Flask dev server kullanmayın!
     Gunicorn veya Waitress kullanın:
       gunicorn -w 4 -b 0.0.0.0:5000 dashboard.app:app

Auth: Basic HTTP Authentication (.env dosyasındaki DASHBOARD_USERNAME/PASSWORD)
"""

import json
import logging
import secrets
import sys
import time
from pathlib import Path

# Proje kökünü sys.path'e ekle (standalone çalıştırma desteği)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from flask import Flask, Response, jsonify, make_response, redirect, render_template, request, url_for

import config
from database import db_manager

logger = logging.getLogger(__name__)

app = Flask(__name__, template_folder="templates")
app.secret_key = secrets.token_hex(32)


# ── Auth Middleware ────────────────────────────────────────────────────────────

def _check_auth(username: str, password: str) -> bool:
    """
    Kullanıcı adı ve şifreyi doğrular.

    Args:
        username: Girilen kullanıcı adı.
        password: Girilen şifre.

    Returns:
        True → doğru, False → yanlış.
    """
    return (
        secrets.compare_digest(username, config.DASHBOARD_USERNAME)
        and secrets.compare_digest(password, config.DASHBOARD_PASSWORD)
    )


@app.before_request
def _require_auth():
    """
    Tüm request'lerde Basic Auth kontrolü yapar.

    Health endpoint'i hariç — uptime monitor'lar için auth gerekmez.
    """
    # Health endpoint'i auth gerektirmez
    if request.path == "/health":
        return None

    auth = request.authorization
    if not auth or not _check_auth(auth.username, auth.password):
        return Response(
            "SmartScale Dashboard — Yetkisiz Erişim\n"
            "Lütfen kullanıcı adı ve şifre girin.",
            401,
            {"WWW-Authenticate": 'Basic realm="SmartScale Dashboard"'},
        )
    return None


# ── CORS Middleware ────────────────────────────────────────────────────────────

@app.after_request
def add_cors_headers(response):
    """
    Tüm yanıtlara CORS başlıkları ekler.

    Dashboard API'lerinin dışarıdan erişilebilir olmasını sağlar.
    """
    origin = request.headers.get("Origin", "*")
    response.headers["Access-Control-Allow-Origin"] = origin
    response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    return response


# ── Yardımcı ─────────────────────────────────────────────────────────────────

def _format_ts(ts) -> str:
    """
    Unix epoch'ı okunabilir tarih/saat string'ine çevirir.

    Args:
        ts: Unix epoch (int veya None).

    Returns:
        "YYYY-MM-DD HH:MM:SS" formatında string veya "—".
    """
    if ts is None:
        return "—"
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(int(ts)))


def _parse_top_process(raw: str) -> list:
    """
    raw_metrics.top_process JSON string'ini parse eder.

    Args:
        raw: JSON string.

    Returns:
        Process dict listesi; hata varsa boş liste.
    """
    if not raw:
        return []
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return []


# ── Route'lar ─────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    """
    Ana dashboard sayfasını render eder.

    Son 24 saatlik raw_metrics ve son 10 event kaydını
    index.html template'ine aktarır.
    """
    since = int(time.time()) - 24 * 3600
    raw_rows = db_manager.get_raw_metrics(since_ts=since)
    event_rows = db_manager.get_recent_events(limit=10)

    # Template için serileştir
    metrics = [
        {
            "time": _format_ts(r["timestamp"]),
            "cpu_avg": f"{r['cpu_avg']:.1f}" if r["cpu_avg"] is not None else "—",
            "cpu_max": f"{r['cpu_max']:.1f}" if r["cpu_max"] is not None else "—",
            "ram_avg": f"{r['ram_avg']:.1f}" if r["ram_avg"] is not None else "—",
            "ram_max": f"{r['ram_max']:.1f}" if r["ram_max"] is not None else "—",
            "disk_io": f"{r['disk_io']:.2f}" if r["disk_io"] is not None else "—",
            "net_io":  f"{r['net_io']:.2f}" if r["net_io"] is not None else "—",
            "top_process": _parse_top_process(r["top_process"]),
        }
        for r in reversed(raw_rows)  # En yeniden göster
    ]

    events = [
        {
            "time":         _format_ts(e["timestamp"]),
            "event_type":   e["event_type"] or "—",
            "severity":     e["severity"] or "info",
            "ai_comment":   e["ai_comment"] or "—",
            "action_taken": e["action_taken"] or "—",
        }
        for e in event_rows
    ]

    return render_template(
        "index.html",
        metrics=metrics,
        events=events,
        current_plan=config.CURRENT_PLAN_NAME,
        generated_at=time.strftime("%Y-%m-%d %H:%M:%S"),
    )


@app.route("/health")
def health():
    """Basit sağlık kontrolü — uptime monitor'ları için."""
    return {"status": "ok", "timestamp": int(time.time())}, 200


# ── API Endpoint'leri ─────────────────────────────────────────────────────────

@app.route("/api/metrics")
def api_metrics():
    """
    Son 24 saatlik metrikleri JSON olarak döndürür.

    Chart.js grafikleri için kullanılır.
    """
    since = int(time.time()) - 24 * 3600
    raw_rows = db_manager.get_raw_metrics(since_ts=since)

    data = []
    for r in reversed(raw_rows):
        data.append({
            "timestamp": r["timestamp"],
            "time": _format_ts(r["timestamp"]),
            "cpu_avg": round(r["cpu_avg"], 1) if r["cpu_avg"] is not None else 0,
            "cpu_max": round(r["cpu_max"], 1) if r["cpu_max"] is not None else 0,
            "ram_avg": round(r["ram_avg"], 1) if r["ram_avg"] is not None else 0,
            "ram_max": round(r["ram_max"], 1) if r["ram_max"] is not None else 0,
            "disk_io": round(r["disk_io"], 2) if r["disk_io"] is not None else 0,
            "net_io": round(r["net_io"], 2) if r["net_io"] is not None else 0,
        })

    return jsonify({
        "status": "ok",
        "count": len(data),
        "data": data,
    })


@app.route("/api/events")
def api_events():
    """
    Son olayları JSON olarak döndürür.

    Dashboard tablosu için kullanılır.
    """
    event_rows = db_manager.get_recent_events(limit=10)

    data = []
    for e in event_rows:
        data.append({
            "timestamp": e["timestamp"],
            "time": _format_ts(e["timestamp"]),
            "event_type": e["event_type"] or "—",
            "severity": e["severity"] or "info",
            "ai_comment": e["ai_comment"] or "—",
            "action_taken": e["action_taken"] or "—",
        })

    return jsonify({
        "status": "ok",
        "count": len(data),
        "data": data,
    })


# ── Başlatma ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    config.setup_logging()
    db_manager.init_db()
    logger.info(
        "Dashboard başlatılıyor: http://%s:%d",
        config.DASHBOARD_HOST, config.DASHBOARD_PORT,
    )
    app.run(
        host=config.DASHBOARD_HOST,
        port=config.DASHBOARD_PORT,
        debug=config.DASHBOARD_DEBUG,
    )

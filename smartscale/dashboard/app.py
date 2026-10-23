"""
dashboard/app.py — SmartScale Web Dashboard

Simple Flask application:
  GET /              -> Last 24 hours raw metrics + last 10 events table
  GET /api/metrics   -> Last 24 hours metrics (JSON)
  GET /api/events    -> Recent events (JSON)
  GET /health        -> Health check (for uptime check)
  GET /login         -> Login page
  POST /login        -> Login process

Usage:
    python dashboard/app.py

NOTE: Do not use Flask dev server in production!
     Use Gunicorn or Waitress:
       gunicorn -w 4 -b 0.0.0.0:5000 dashboard.app:app

Auth: Basic HTTP Authentication (.env file DASHBOARD_USERNAME/PASSWORD)
"""

import json
import logging
import secrets
import sys
import time
from pathlib import Path

# Add project root to sys.path (standalone execution support)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from flask import Flask, Response, jsonify, make_response, redirect, render_template, request, url_for

import config
from database import db_manager

logger = logging.getLogger(__name__)

app = Flask(__name__, template_folder="templates")
app.secret_key = secrets.token_hex(32)


# -- Auth Middleware -----------------------------------------------------------------

def _check_auth(username: str, password: str) -> bool:
    """
    Validates the username and password.

    Args:
        username: Entered username.
        password: Entered password.

    Returns:
        True -> correct, False -> incorrect.
    """
    return (
        secrets.compare_digest(username, config.DASHBOARD_USERNAME)
        and secrets.compare_digest(password, config.DASHBOARD_PASSWORD)
    )


@app.before_request
def _require_auth():
    """
    Checks Basic Auth on all requests.

    Except the Health endpoint — uptime monitors don't need auth.
    """
    # Health endpoint does not require auth
    if request.path == "/health":
        return None

    auth = request.authorization
    if not auth or not _check_auth(auth.username, auth.password):
        return Response(
            "SmartScale Dashboard — Unauthorized Access\n"
            "Please enter your username and password.",
            401,
            {"WWW-Authenticate": 'Basic realm="SmartScale Dashboard"'},
        )
    return None


# -- CORS Middleware -----------------------------------------------------------------

@app.after_request
def add_cors_headers(response):
    """
    Adds CORS headers to all responses.

    Only allows same-origin and localhost requests.
    """
    origin = request.headers.get("Origin", "")
    allowed = (
        origin.startswith("http://localhost")
        or origin.startswith("http://127.0.0.1")
        or origin == ""
    )
    if allowed:
        response.headers["Access-Control-Allow-Origin"] = origin or "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    return response


# -- Helper --------------------------------------------------------------------------

def _format_ts(ts) -> str:
    """
    Converts Unix epoch to a human-readable date/time string.

    Args:
        ts: Unix epoch (int or None).

    Returns:
        "YYYY-MM-DD HH:MM:SS" formatted string or "—".
    """
    if ts is None:
        return "—"
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(int(ts)))


def _parse_top_process(raw: str) -> list:
    """
    Parses the raw_metrics.top_process JSON string.

    Args:
        raw: JSON string.

    Returns:
        List of process dicts; empty list on error.
    """
    if not raw:
        return []
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return []


# -- Routes --------------------------------------------------------------------------

@app.route("/")
def index():
    """
    Renders the main dashboard page.
    Passes the last 24 hours of raw_metrics and last 10 event records
    to the index.html template.
    """
    # Demo writes are opt-in; normal dashboard reads must preserve real-data provenance.
    if config.DASHBOARD_DEMO_MODE:
        db_manager.seed_mock_data_if_empty()

    since = int(time.time()) - 24 * 3600
    raw_rows = db_manager.get_raw_metrics(since_ts=since)
    event_rows = db_manager.get_recent_events(limit=10)

    # Serialize for template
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
        for r in reversed(raw_rows)  # Show newest first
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
    """Simple health check — for uptime monitors."""
    return {"status": "ok", "timestamp": int(time.time())}, 200


# -- API Endpoints -------------------------------------------------------------------

@app.route("/api/servers")
def api_servers():
    """Returns all registered servers as JSON."""
    servers = db_manager.get_all_servers()
    data = [
        {
            "id": s["id"],
            "server_key": s["server_key"],
            "name": s["name"],
            "provider": s["provider"],
            "ip_address": s["ip_address"],
            "status": s["status"]
        }
        for s in servers
    ]
    return jsonify({"status": "ok", "count": len(data), "data": data})


@app.route("/api/v1/ingest", methods=["POST"])
def api_ingest():
    """
    Ingests metric data from remote server Agents.
    JSON Payload:
      {
        "server_key": "prod-node-1",
        "server_name": "Production Web 01",
        "provider": "digitalocean",
        "cpu_avg": 45.2,
        "cpu_max": 88.0,
        "ram_avg": 60.1,
        "ram_max": 62.5,
        "disk_io": 1.2,
        "net_io": 3.4,
        "top_process": []
      }
    """
    payload = request.get_json(silent=True)
    if not payload or "server_key" not in payload:
        return jsonify({"status": "error", "message": "Invalid payload"}), 400

    server_id = db_manager.register_server(
        name=payload.get("server_name", "Remote Node"),
        server_key=payload["server_key"],
        provider=payload.get("provider", "digitalocean"),
        ip_address=request.remote_addr
    )

    db_manager.insert_raw_metric(
        cpu_avg=payload.get("cpu_avg", 0.0),
        cpu_max=payload.get("cpu_max", 0.0),
        ram_avg=payload.get("ram_avg", 0.0),
        ram_max=payload.get("ram_max", 0.0),
        disk_io=payload.get("disk_io", 0.0),
        net_io=payload.get("net_io", 0.0),
        top_process=payload.get("top_process", []),
        timestamp=payload.get("timestamp"),
        server_id=server_id
    )

    return jsonify({"status": "ok", "server_id": server_id}), 201


@app.route("/api/metrics")
def api_metrics():
    """
    Returns the last 24 hours of metrics as JSON. Optional server_id can be provided.
    """
    server_id_param = request.args.get("server_id", type=int)
    since = int(time.time()) - 24 * 3600
    raw_rows = db_manager.get_raw_metrics(since_ts=since, server_id=server_id_param)

    data = []
    for r in reversed(raw_rows):
        data.append({
            "timestamp": r["timestamp"],
            "time": _format_ts(r["timestamp"]),
            "server_id": r["server_id"] if "server_id" in r.keys() else 1,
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
    Returns recent events as JSON. Optional server_id can be provided.
    """
    server_id_param = request.args.get("server_id", type=int)
    event_rows = db_manager.get_recent_events(limit=10, server_id=server_id_param)

    data = []
    for e in event_rows:
        data.append({
            "timestamp": e["timestamp"],
            "time": _format_ts(e["timestamp"]),
            "server_id": e["server_id"] if "server_id" in e.keys() else 1,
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


@app.route("/api/settings", methods=["GET", "POST"])
def api_settings():
    """
    Reads and updates system and API configuration settings.
    Writes to the .env file and updates the config module.
    """
    import os
    from dotenv import load_dotenv

    env_path = config._BASE_DIR / ".env"

    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        
        # Read current .env content
        env_dict = {}
        if env_path.exists():
            content = env_path.read_text(encoding="utf-8")
            for line in content.splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env_dict[k.strip()] = v.strip()
        
        # Update with incoming data
        for k, v in data.items():
            key_upper = k.upper()
            env_dict[key_upper] = str(v)
            os.environ[key_upper] = str(v)
        
        # Write to .env file
        new_lines = [f"{k}={v}" for k, v in env_dict.items()]
        env_path.write_text("\n".join(new_lines), encoding="utf-8")
        
        # Dynamically update config object
        load_dotenv(env_path, override=True)
        if "AI_PROVIDER" in data: config.AI_PROVIDER = data["AI_PROVIDER"]
        if "GROQ_API_KEY" in data: config.GROQ_API_KEY = data["GROQ_API_KEY"]
        if "TELEGRAM_BOT_TOKEN" in data: config.TELEGRAM_BOT_TOKEN = data["TELEGRAM_BOT_TOKEN"]
        if "TELEGRAM_CHAT_ID" in data: config.TELEGRAM_CHAT_ID = data["TELEGRAM_CHAT_ID"]
        if "DO_API_KEY" in data: config.DO_API_KEY = data["DO_API_KEY"]
        if "DO_DROPLET_ID" in data: config.DO_DROPLET_ID = data["DO_DROPLET_ID"]
        if "DO_DRY_RUN" in data: config.DO_DRY_RUN = str(data["DO_DRY_RUN"]).lower() in ("true", "1", "yes")

        return jsonify({"status": "ok", "message": "Settings saved and applied successfully!"})

    # GET request: return current settings
    return jsonify({
        "status": "ok",
        "settings": {
            "ai_provider": getattr(config, "AI_PROVIDER", "groq"),
            "groq_api_key": getattr(config, "GROQ_API_KEY", ""),
            "groq_model": os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
            "telegram_bot_token": getattr(config, "TELEGRAM_BOT_TOKEN", ""),
            "telegram_chat_id": getattr(config, "TELEGRAM_CHAT_ID", ""),
            "do_api_key": getattr(config, "DO_API_KEY", ""),
            "do_droplet_id": getattr(config, "DO_DROPLET_ID", ""),
            "do_dry_run": getattr(config, "DO_DRY_RUN", True),
            "hard_cpu_threshold": getattr(config, "HARD_CPU_THRESHOLD", 85.0),
            "hard_ram_threshold": getattr(config, "HARD_RAM_THRESHOLD", 90.0),
            "anomaly_zscore_threshold": getattr(config, "ANOMALY_ZSCORE_THRESHOLD", 2.5)
        }
    })


@app.route("/api/test-telegram", methods=["POST"])
def api_test_telegram():
    """Sends a test notification for Telegram integration."""
    token = getattr(config, "TELEGRAM_BOT_TOKEN", "")
    chat_id = getattr(config, "TELEGRAM_CHAT_ID", "")
    
    if not token or not chat_id:
        return jsonify({
            "status": "ok",
            "message": "🧪 [Demo Mode] Telegram API key is not set. Test notification simulated!"
        })
    
    try:
        import requests
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": "⚡ <b>SmartScale:</b> Test notification sent successfully!", "parse_mode": "HTML"},
            timeout=5
        )
        if resp.status_code == 200:
            return jsonify({"status": "ok", "message": "✅ Telegram test notification reached your phone!"})
        else:
            return jsonify({"status": "error", "message": f"Telegram API Error ({resp.status_code}): {resp.text[:200]}"})
    except Exception as exc:
        return jsonify({"status": "error", "message": f"Connection error: {str(exc)}"})


# -- Startup --------------------------------------------------------------------------

if __name__ == "__main__":
    config.setup_logging()
    db_manager.init_db()
    logger.info(
        "Starting dashboard: http://%s:%d",
        config.DASHBOARD_HOST, config.DASHBOARD_PORT,
    )
    app.run(
        host=config.DASHBOARD_HOST,
        port=config.DASHBOARD_PORT,
        debug=config.DASHBOARD_DEBUG,
    )

"""
actions/vps_provider.py — SmartScale VPS Action Manager (Vertical Scaling)

Performs vertical scaling operations via the DigitalOcean API:
  - shutdown_droplet
  - wait
  - resize_droplet
  - wait
  - power_on_droplet

When DRY_RUN=True (default), no real API calls are made; only logging occurs.
execute_action() is the main entry point.
"""

import logging
import time
from typing import Callable, Dict, Optional, Tuple

import requests

import config

logger = logging.getLogger(__name__)

_DO_API_BASE = "https://api.digitalocean.com/v2"
_NOOP_NOTIFY: Callable[[str], None] = lambda msg: None


# -- DigitalOcean API Helpers -------------------------------------------------------

def _do_headers() -> Dict[str, str]:
    """Returns the required HTTP headers for DigitalOcean API requests."""
    if not config.DO_API_KEY:
        raise ValueError("DO_API_KEY is not defined in the .env file.")
    return {
        "Authorization": f"Bearer {config.DO_API_KEY}",
        "Content-Type": "application/json",
    }


def get_droplet_info(droplet_id: str) -> Dict:
    """Retrieves the current information of the specified droplet."""
    resp = requests.get(
        f"{_DO_API_BASE}/droplets/{droplet_id}",
        headers=_do_headers(),
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json().get("droplet", {})


def get_action_status(action_id: int) -> str:
    """Returns the current status of a specific DigitalOcean action."""
    resp = requests.get(
        f"{_DO_API_BASE}/actions/{action_id}",
        headers=_do_headers(),
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json().get("action", {}).get("status", "unknown")


def _wait_for_action_completion(
    action_id: int,
    timeout_seconds: int = 300,
    poll_interval: int = 10,
) -> Tuple[bool, str]:
    """Waits for an action to reach 'completed' status."""
    deadline = time.time() + timeout_seconds
    last_status = "unknown"

    while time.time() < deadline:
        try:
            last_status = get_action_status(action_id)
            if last_status == "completed":
                return True, last_status
            elif last_status == "errored":
                return False, last_status
        except Exception as exc:
            logger.warning("Could not query action status: %s", exc)

        time.sleep(poll_interval)
    return False, last_status


def _wait_for_droplet_status(
    droplet_id: str,
    target_status: str,
    timeout_seconds: int = 300,
    poll_interval: int = 10,
) -> Tuple[bool, str]:
    """Waits for the droplet to reach the target status (e.g., 'active' or 'off')."""
    deadline = time.time() + timeout_seconds
    last_status = "unknown"

    while time.time() < deadline:
        try:
            info = get_droplet_info(droplet_id)
            last_status = info.get("status", "unknown")
            if last_status == target_status:
                return True, last_status
        except Exception as exc:
            logger.warning("Could not query droplet status: %s", exc)

        time.sleep(poll_interval)
    return False, last_status


# -- Vertical Scaling Actions -------------------------------------------------------

def shutdown_droplet(droplet_id: str) -> int:
    """
    Gracefully shuts down the droplet (DO API: /actions with type: "shutdown").
    Returns the action ID.
    Raises: RuntimeError, requests.HTTPError
    """
    resp = requests.post(
        f"{_DO_API_BASE}/droplets/{droplet_id}/actions",
        headers=_do_headers(),
        json={"type": "shutdown"},
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json().get("action", {}).get("id")


def power_on_droplet(droplet_id: str) -> int:
    """
    Powers the droplet back on (DO API: /actions with type: "power_on").
    Returns the action ID.
    Raises: RuntimeError, requests.HTTPError
    """
    resp = requests.post(
        f"{_DO_API_BASE}/droplets/{droplet_id}/actions",
        headers=_do_headers(),
        json={"type": "power_on"},
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json().get("action", {}).get("id")


def resize_droplet(droplet_id: str, new_size_slug: str) -> int:
    """
    Changes the droplet size (DO API: /actions with type: "resize").
    The droplet MUST be powered off, otherwise an error is returned.
    Returns the action ID.
    Raises: RuntimeError, requests.HTTPError
    """
    resp = requests.post(
        f"{_DO_API_BASE}/droplets/{droplet_id}/actions",
        headers=_do_headers(),
        json={"type": "resize", "size": new_size_slug},
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json().get("action", {}).get("id")


# -- Main Flow ---------------------------------------------------------------------

def _do_vertical_resize(new_size_slug: str, notify: Callable[[str], None]) -> str:
    """
    Manages the Power off -> Wait -> Resize -> Wait -> Power on flow.
    """
    droplet_id = config.DO_DROPLET_ID
    if not droplet_id:
        raise ValueError("DO_DROPLET_ID is not configured.")

    logger.info("Resize process initiated for droplet %s: %s", droplet_id, new_size_slug)
    
    # 1. Shutdown
    notify("🔌 <b>Shutting down server...</b>")
    action_id = shutdown_droplet(droplet_id)
    
    # 2. Wait for shutdown
    notify("⏳ <b>Waiting for server to shut down...</b>")
    ok, status = _wait_for_action_completion(action_id)
    if not ok:
        logger.warning("Shutdown action errored or timed out. Checking status...")
        ok, status = _wait_for_droplet_status(droplet_id, "off")
        if not ok:
            notify(f"❌ Server could not be shut down. Last status: {status}")
            raise RuntimeError(f"Server could not be shut down. Status: {status}")

    # 3. Resize
    notify(f"🔧 <b>Resizing server: {new_size_slug}</b>")
    try:
        action_id = resize_droplet(droplet_id, new_size_slug)
    except Exception as e:
        logger.error("Could not trigger resize: %s", e)
        notify("❌ Resize could not be triggered, powering server back on...")
        power_on_droplet(droplet_id)
        raise

    # 4. Wait for resize
    notify("⏳ <b>Resize completing...</b>")
    ok, status = _wait_for_action_completion(action_id, timeout_seconds=600)
    if not ok:
        logger.error("Resize could not be completed or errored: %s", status)
        notify(f"❌ Resize error: {status}. Server will still attempt to power on.")

    # 5. Power On
    notify("⚡ <b>Powering server back on...</b>")
    try:
        action_id = power_on_droplet(droplet_id)
    except Exception as e:
        logger.error("Could not trigger power on: %s", e)
        notify("❌ Server could not be powered back on!")
        raise

    # 6. Wait for active
    ok, status = _wait_for_droplet_status(droplet_id, "active")
    if not ok:
        msg = f"❌ Server could not reach 'active' status. Last status: {status}"
        logger.error(msg)
        notify(msg)
        raise RuntimeError(msg)

    success_msg = f"✅ <b>Server is active! New size: {new_size_slug}</b>"
    notify(success_msg)
    logger.info("Resize completed successfully: %s", new_size_slug)
    return success_msg


def execute_action(
    action: str,
    metrics: Optional[Dict] = None,
    notify: Optional[Callable[[str], None]] = None,
    recommended_plan: Optional[str] = None,
) -> str:
    """
    Applies a vertical scaling action triggered by AI analysis.

    - 'scale_up' or 'scale_down': Shut down, resize, and power on the server.
    - Other: Log only, no action taken.

    No real API calls are made when config.DO_DRY_RUN=True.

    Args:
        action: "scale_up" | "scale_down" | "no_action".
        metrics: Optional; used for notification messages.
        notify: Callable that sends string messages to Telegram.
        recommended_plan: Slug of the new plan for scaling.

    Returns:
        Summary string message describing the action taken.

    Raises:
        RuntimeError: If a critical step fails.
        requests.HTTPError: DigitalOcean API error.
    """
    _notify = notify or _NOOP_NOTIFY

    if action == "no_action":
        msg = "No action — current configuration is maintained."
        logger.info(msg)
        return msg

    if action not in ("scale_up", "scale_down"):
        msg = f"Unsupported action type: {action}"
        logger.warning(msg)
        return msg

    if not recommended_plan:
        msg = "Action cannot proceed because recommended_plan was not specified."
        logger.error(msg)
        return msg

    # DRY RUN 
    if config.DO_DRY_RUN:
        droplet_id = config.DO_DROPLET_ID or "N/A"
        msg = (
            f"[DRY RUN] {action.upper()} simulated.\n"
            f"  Droplet ID : {droplet_id}\n"
            f"  New Size   : {recommended_plan}\n"
            f"  Vertical scaling steps (Power Off -> Resize -> Power On) skipped.\n"
            f"  Set DO_DRY_RUN=False in .env for real scaling."
        )
        logger.info(msg)
        _notify(f"🧪 <b>[DRY RUN]</b> {msg}")
        return msg

    # REAL ACTION
    try:
        return _do_vertical_resize(recommended_plan, _notify)
    except requests.HTTPError as exc:
        err_detail = f"HTTP {exc.response.status_code}: {exc.response.text[:300]}" if hasattr(exc, 'response') and exc.response else str(exc)
        logger.error("DigitalOcean API error: %s", err_detail)
        _notify(f"❌ <b>DigitalOcean API Error</b>\n<code>{err_detail}</code>")
        raise
    except Exception as exc:
        logger.error("execute_action unexpected error: %s", exc, exc_info=True)
        _notify(f"🚨 <b>Unexpected error:</b>\n<code>{type(exc).__name__}: {exc}</code>")
        raise

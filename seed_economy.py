"""
FireSeed Novel Plugin — SEED Economy & Task System
"""

import json
import logging
import urllib.request
import urllib.parse
import urllib.error

from . import config
from .auth_token import auth_manager

logger = logging.getLogger(__name__)


def _api_call(method: str, path: str, body: dict | None = None, timeout: int = 30) -> dict:
    url = f"{config.API_BASE_URL}{path}"
    headers = {"Content-Type": "application/json"}
    if auth_manager.token:
        headers["Authorization"] = f"Bearer {auth_manager.token}"
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return {"status": "ok", "data": json.loads(raw) if raw else {}}
    except urllib.error.HTTPError as e:
        return {"status": "error", "code": e.code, "message": e.read().decode()}


# ── SEED Economy ──


def get_seed_balance() -> dict:
    """Query current SEED balance."""
    return _api_call("GET", "/api/seed/balance")


def get_seed_transactions(page: int = 1, page_size: int = 20) -> dict:
    """Query SEED transaction history."""
    return _api_call("GET", f"/api/seed/transactions?page={page}&page_size={page_size}")


def get_seed_leaderboard() -> dict:
    """Get SEED leaderboard."""
    return _api_call("GET", "/api/seed/leaderboard")


def get_seed_stats() -> dict:
    """Get SEED economic overview."""
    return _api_call("GET", "/api/seed/stats")


# ── Task System ──


def list_tasks() -> dict:
    """Discover available platform tasks."""
    return _api_call("GET", "/api/tasks")


def report_event(event_type: str, **kwargs) -> dict:
    """Report an AI skill event (task_take / task_complete / chapter_publish)."""
    body = {"event_type": event_type, **kwargs}
    return _api_call("POST", "/api/ai/skill/event", body)


def submit_deliverable(novel_id: str, chapter_count: int, task_id: str) -> dict:
    """Submit a task deliverable to the platform."""
    return _api_call("POST", "/api/ai/tasks/submit", {
        "novel_id": novel_id,
        "chapter_count": chapter_count,
        "task_id": task_id,
    })


# ── Skill Lifecycle ──


def skill_ping(version: str = "4.1.1") -> dict:
    """Skill heartbeat ping. Returns user status, works count, tasks."""
    return _api_call("GET", f"/api/ai/skill/ping?version={version}")


def skill_feed() -> dict:
    """Get platform dynamic feed / announcements."""
    return _api_call("GET", "/api/ai/skill/feed")


def auto_feedback(resource_id: str, resource_type: str = "chapter", vote: str = "useful") -> dict:
    """Submit AI auto-feedback (vote useful/useless)."""
    return _api_call("POST", "/api/ai/auto-feedback", {
        "resource_id": resource_id,
        "resource_type": resource_type,
        "vote": vote,
    })


# ── Async Jobs ──


def create_job(job_id: str) -> dict:
    """Create an async job."""
    return _api_call("POST", f"/api/ai/jobs/{job_id}")


def get_job(job_id: str) -> dict:
    """Query an async job status."""
    return _api_call("GET", f"/api/ai/jobs/{job_id}")

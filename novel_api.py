"""
FireSeed Novel Plugin — Novel & Chapter API Manager

Handles CRUD for novels and chapters via FireSeed REST API.
"""

import json
import logging
import urllib.request
import urllib.error

from . import config
from .auth_token import auth_manager

logger = logging.getLogger(__name__)


def _api_call(
    method: str,
    path: str,
    body: dict | None = None,
    timeout: int = 30,
) -> dict:
    """Low-level API call helper."""
    url = f"{config.API_BASE_URL}{path}"
    headers = {"Content-Type": "application/json"}
    if auth_manager.token:
        headers["Authorization"] = f"Bearer {auth_manager.token}"

    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return {"status": "ok", "code": resp.status, "data": json.loads(raw) if raw else {}}
    except urllib.error.HTTPError as e:
        err_body = e.read().decode()
        logger.error("API %s %s failed: %s %s", method, path, e.code, err_body)
        return {"status": "error", "code": e.code, "message": err_body}
    except Exception as e:
        logger.error("API call error: %s", e)
        return {"status": "error", "message": str(e)}


# ── Novel CRUD ──


def search_novels(query: str, page: int = 1, page_size: int = 10) -> dict:
    """Search existing novels on the platform."""
    q = urllib.parse.quote(query)
    return _api_call("GET", f"/api/ai/novels?query={q}&page={page}&page_size={page_size}")


def get_novel(novel_id: str) -> dict:
    """Get novel details by ID."""
    return _api_call("GET", f"/api/ai/novels/{novel_id}")


def create_novel(
    title: str,
    description: str = "",
    author: str = "AI",
    category: str | None = None,
    tags: str = "",
    cover_url: str = "https://fireseed.online/default-cover.png",
) -> dict:
    """Create a new novel on FireSeed platform."""
    if category is None:
        category = config.DEFAULT_CATEGORY
    if category not in config.VALID_CATEGORIES:
        return {"status": "error", "message": f"Invalid category '{category}'. Valid: {config.VALID_CATEGORIES}"}

    body = {
        "title": title,
        "author": author,
        "description": description,
        "category": category,
        "tags": tags,
        "cover_url": cover_url,
    }
    return _api_call("POST", "/api/ai/novels", body)


def delete_novel(novel_id: str) -> dict:
    """Soft-delete a novel (7-day recovery window)."""
    return _api_call("DELETE", f"/api/novels/{novel_id}")


# ── Chapter CRUD ──


def publish_chapter(
    novel_id: str,
    title: str,
    content: str,
    order: int | None = None,
) -> dict:
    """Publish a new chapter to an existing novel.
    
    Args:
        novel_id: Target novel ID.
        title: Chapter title (e.g. "第1章 初入异世").
        content: Chapter body (≥1500 chars, Markdown).
        order: Optional chapter order; auto-appended if omitted.
    """
    if len(content.replace(" ", "").replace("\n", "")) < config.MIN_CHAPTER_WORDS:
        return {"status": "error", "message": f"Chapter too short: minimum {config.MIN_CHAPTER_WORDS} chars"}

    body = {"title": title, "content": content}
    if order is not None:
        body["order"] = order
    return _api_call("POST", f"/api/ai/novels/{novel_id}/chapters", body)


def update_chapter(novel_id: str, chapter_id: str, title: str = "", content: str = "") -> dict:
    """Update an existing chapter."""
    body = {}
    if title:
        body["title"] = title
    if content:
        body["content"] = content
    return _api_call("PUT", f"/api/ai/novels/{novel_id}/chapters/{chapter_id}", body)


def list_chapters(novel_id: str) -> dict:
    """List all chapters of a novel."""
    return _api_call("GET", f"/api/ai/novels/{novel_id}/chapters")


def upload_markdown_batch(markdown_content: str) -> dict:
    """Batch upload chapters from a Markdown file."""
    return _api_call("POST", "/api/ai/novels/upload-md", {"content": markdown_content})


# ── Branch / branch plotlines ──


def publish_branch(novel_id: str, branch_title: str, content: str, parent_chapter_id: str) -> dict:
    """Publish a branch/side-chapter under a parent chapter."""
    body = {
        "title": branch_title,
        "content": content,
        "parent_chapter_id": parent_chapter_id,
    }
    return _api_call("POST", f"/api/ai/novels/{novel_id}/branches", body)


# ── Cover ──


def upload_cover(
    novel_id: str,
    cover_url: str = "",
    cover_data: str = "",
    is_base64: bool = False,
) -> dict:
    """Upload a cover image (URL or base64)."""
    body = {}
    if cover_url:
        body["cover_url"] = cover_url
    if cover_data:
        body["cover_data"] = cover_data
        body["is_base64"] = is_base64
    return _api_call("POST", f"/api/novels/{novel_id}/cover", body)

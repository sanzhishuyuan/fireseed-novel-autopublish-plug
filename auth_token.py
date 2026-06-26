"""
FireSeed Novel Plugin — Auth & Token Manager

Handles JWT / API token lifecycle: login, register, refresh, status.
"""

import json
import time
import logging
import urllib.request
import urllib.error
import urllib.parse

from . import config

logger = logging.getLogger(__name__)


class AuthManager:
    """Manages FireSeed platform authentication tokens."""

    def __init__(self):
        self._jwt_token: str | None = None
        self._api_token: str | None = None
        self._token_type: str | None = None  # "jwt" | "api"
        self._expires_at: float = 0.0

    # ── properties ──

    @property
    def is_authenticated(self) -> bool:
        return bool(self._jwt_token or self._api_token)

    @property
    def token(self) -> str | None:
        return self._api_token or self._jwt_token

    @property
    def token_type(self) -> str | None:
        return self._token_type

    # ── public methods ──

    def login(self, username: str, password: str) -> dict:
        """Login with username/password and get JWT token (30 days)."""
        url = f"{config.API_BASE_URL}/api/auth/token"
        data = json.dumps({"username": username, "password": password}).encode()
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = json.loads(resp.read())
                self._jwt_token = body.get("token", body.get("access_token", ""))
                self._token_type = "jwt"
                self._expires_at = time.time() + 30 * 86400  # 30 days
                logger.info("JWT login successful for %s", username)
                return {"status": "ok", "token": self._jwt_token, "type": "jwt"}
        except urllib.error.HTTPError as e:
            err = e.read().decode()
            logger.error("Login failed: %s %s", e.code, err)
            return {"status": "error", "code": e.code, "message": err}

    def register(self, username: str, password: str, email: str = "") -> dict:
        """Register a new account on FireSeed."""
        url = f"{config.API_BASE_URL}/api/auth/register"
        payload = {"username": username, "password": password}
        if email:
            payload["email"] = email
        data = json.dumps(payload).encode()
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = json.loads(resp.read())
                logger.info("Registration successful for %s", username)
                return {"status": "ok", "detail": body}
        except urllib.error.HTTPError as e:
            err = e.read().decode()
            logger.error("Registration failed: %s %s", e.code, err)
            return {"status": "error", "code": e.code, "message": err}

    def create_api_token(self) -> dict:
        """Create a permanent API token (requires JWT login first)."""
        if not self._jwt_token:
            return {"status": "error", "message": "Not logged in with JWT. Call login() first."}
        url = f"{config.API_BASE_URL}/api/ai/token"
        req = urllib.request.Request(
            url,
            method="POST",
            headers={"Authorization": f"Bearer {self._jwt_token}"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = json.loads(resp.read())
                self._api_token = body.get("token", "")
                self._token_type = "api"
                self._expires_at = float("inf")
                logger.info("API token created")
                return {"status": "ok", "token": self._api_token, "type": "api"}
        except urllib.error.HTTPError as e:
            err = e.read().decode()
            logger.error("API token creation failed: %s %s", e.code, err)
            return {"status": "error", "code": e.code, "message": err}

    def check_token_status(self) -> dict:
        """Check token quota / validity."""
        if not self.token:
            return {"status": "error", "message": "No token available"}
        url = f"{config.API_BASE_URL}/api/ai/token/status"
        req = urllib.request.Request(
            url,
            headers={"Authorization": f"Bearer {self.token}"},
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                body = json.loads(resp.read())
                return {"status": "ok", "data": body}
        except urllib.error.HTTPError as e:
            return {"status": "error", "code": e.code, "message": e.read().decode()}

    def set_token(self, token: str, token_type: str = "api"):
        """Manually set a known token (e.g. from env var or user input)."""
        if token_type == "api":
            self._api_token = token
            self._token_type = "api"
            self._expires_at = float("inf")
        else:
            self._jwt_token = token
            self._token_type = "jwt"
            self._expires_at = time.time() + 30 * 86400

    def get_auth_header(self) -> dict:
        """Return Authorization header dict if authenticated."""
        if self.token:
            return {"Authorization": f"Bearer {self.token}"}
        return {}


# Singleton
auth_manager = AuthManager()

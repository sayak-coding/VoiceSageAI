"""Access control for the API: API keys, roles, rate limiting, audit log, security headers.

Design:
  * Open mode (no key file): everything is allowed, for local use only. The launcher refuses to bind to a non-loopback address in
    open mode.
  * Secured mode (a users file and/or a key file exists): every /api/v1 route except /health and /login needs a credential in
    `Authorization: Bearer` (or `X-API-Key`). People sign in with user name + password (POST /login) and receive a session token that
    lasts 8 hours; scripts may still use API keys.
  * Department roles carry a `department` and the list of its `themes`; the routes filter everything to them.
  * A route needs a scope; a role grants scopes (contracts/access.yaml). Missing key: 401. Key without the scope: 403.
  * Per-key request budget per minute (429 with Retry-After).
  * Everything touching review text, exports, admin, and every refused request is written to an audit log (JSON lines).
"""

from __future__ import annotations

import hmac
import json
import secrets
import sqlite3
import threading
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from ..ops.keys import hash_key
from ..ops.users import DUMMY_HASH, verify_password
from ..org import load_access, role_label, role_scopes, themes_of

PUBLIC = {"/api/v1/health", "/api/v1/login", "/api/v1/sso/login", "/api/v1/sso/callback"}
SESSION_HOURS = 8
MAX_FAILURES, LOCK_SECONDS = 5, 900  # five wrong passwords lock the user name (and the client address) for 15 minutes
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'",
}


def scope_for(path: str) -> str | None:
    """The scope a route needs; None for public routes and for the static dashboard files."""
    if not path.startswith("/api/v1") or path in PUBLIC:
        return None
    if path.startswith("/api/v1/admin/users") or path.startswith("/api/v1/admin/directory"):
        return "users"
    if path.startswith("/api/v1/admin"):
        return "admin"
    if path.startswith(("/api/v1/kpis", "/api/v1/segments", "/api/v1/risk/segments")):
        return "company"
    if path.startswith("/api/v1/export"):
        return "export"
    if path.startswith(("/api/v1/feedback", "/api/v1/decision/quotes")):
        return "text"
    return "metrics"


class LoginGuard:
    """Slows password guessing: after MAX_FAILURES wrong attempts a user name (and a client address) is locked for a while."""

    def __init__(self):
        self.fail: dict[str, list[float]] = {}
        self.lock = threading.Lock()

    def wait(self, *who: str) -> int:
        now = time.monotonic()
        with self.lock:
            out = 0
            for w in who:
                q = [t for t in self.fail.get(w, []) if now - t < LOCK_SECONDS]
                self.fail[w] = q
                if len(q) >= MAX_FAILURES:
                    out = max(out, int(LOCK_SECONDS - (now - q[-1])) + 1)
            return out

    def failed(self, *who: str) -> None:
        with self.lock:
            for w in who:
                self.fail.setdefault(w, []).append(time.monotonic())

    def ok(self, who: str) -> None:
        with self.lock:
            self.fail.pop(who, None)


class SessionStore:
    """Login sessions, kept in a small SQLite file so a restart does not sign everyone out. Only the SHA-256 of a token is stored
    (never the token), so a copy of the file cannot be used to sign in. With no path the sessions live in memory."""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self._mem: dict[str, dict] = {}
        self._lock = threading.Lock()
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self._db() as c:
                c.execute(
                    "CREATE TABLE IF NOT EXISTS sessions (h TEXT PRIMARY KEY, name TEXT NOT NULL, exp REAL NOT NULL)"
                )

    def _db(self):
        c = sqlite3.connect(self.path, timeout=10)
        c.execute("PRAGMA journal_mode=WAL")
        return _Tx(c)

    def put(self, h: str, name: str, exp: float) -> None:
        now = time.time()
        if not self.path:
            with self._lock:
                self._mem = {k: v for k, v in self._mem.items() if v["exp"] > now}
                self._mem[h] = {"name": name, "exp": exp}
            return
        with self._db() as c:
            c.execute("DELETE FROM sessions WHERE exp <= ?", (now,))
            c.execute("INSERT OR REPLACE INTO sessions (h, name, exp) VALUES (?, ?, ?)", (h, name, exp))

    def get(self, h: str) -> dict | None:
        if not self.path:
            with self._lock:
                return self._mem.get(h)
        with self._db() as c:
            r = c.execute("SELECT name, exp FROM sessions WHERE h = ?", (h,)).fetchone()
        return {"name": r[0], "exp": r[1]} if r else None

    def delete(self, h: str) -> None:
        if not self.path:
            with self._lock:
                self._mem.pop(h, None)
            return
        with self._db() as c:
            c.execute("DELETE FROM sessions WHERE h = ?", (h,))


class _Tx:
    """sqlite3 connection as a context manager that commits and closes (the stdlib one only commits)."""

    def __init__(self, c):
        self.c = c

    def __enter__(self):
        return self.c

    def __exit__(self, *exc):
        try:
            self.c.commit() if exc[0] is None else self.c.rollback()
        finally:
            self.c.close()


class Keyring:
    def __init__(
        self,
        keys_path: str | Path | None,
        users_path: str | Path | None = None,
        sessions_path: str | Path | None = None,
    ):
        self.users_path = Path(users_path) if users_path else None
        self._users: dict[str, dict] = {}
        self._umtime = None
        self.sessions = SessionStore(sessions_path)  # sha256(token) -> user and expiry; persistent when a path is given
        self.guard = LoginGuard()
        self.path = Path(keys_path) if keys_path else None
        self.rate = int(load_access().get("rate_limit_per_minute", 120))
        self._mtime = None
        self._keys: dict[str, dict] = {}

    @property
    def keys_enabled(self) -> bool:
        return self.path is not None and self.path.exists() and any(not k["revoked"] for k in self._load()["keys"])

    @property
    def enabled(self) -> bool:
        return self.keys_enabled or bool(self._load_users())

    def _load_users(self) -> dict[str, dict]:
        if self.users_path is None or not self.users_path.exists():
            return {}
        m = self.users_path.stat().st_mtime_ns
        if m != self._umtime:  # created, disabled and changed users take effect without a restart
            data = json.loads(self.users_path.read_text(encoding="utf-8"))
            self._users = {u["username"]: u for u in data["users"]}
            self._umtime = m
        return self._users

    def login(self, username: str, password: str, client: str) -> tuple[dict | None, int]:
        """(session, 0) on success; (None, 0) for a wrong user name or password; (None, seconds) when locked."""
        uname = (username or "").strip().lower()
        wait = self.guard.wait("u:" + uname, "ip:" + client)
        if wait:
            return None, wait
        u = self._load_users().get(uname)
        ok = verify_password(password or "", u["hash"] if u else DUMMY_HASH)  # same work either way
        if not (u and ok) or u.get("disabled"):
            self.guard.failed("u:" + uname, "ip:" + client)
            return None, 0
        self.guard.ok("u:" + uname)
        return self.issue(u), 0

    def issue(self, u: dict) -> dict:
        """Start a session for a user record that has already been verified (password or single sign-on)."""
        token = "vss_" + secrets.token_urlsafe(32)
        self.sessions.put(hash_key(token), u["username"], time.time() + SESSION_HOURS * 3600)
        return {**self.principal_of(u), "token": token, "expires_in": SESSION_HOURS * 3600}

    def user_by_email(self, email: str) -> dict | None:
        e = (email or "").strip().lower()
        for u in self._load_users().values():
            if e and (u.get("email") or "").lower() == e and not u.get("disabled"):
                return u
        return None

    @staticmethod
    def principal_of(u: dict) -> dict:
        """Everything a request needs to know about a signed-in user (always rebuilt from the current user record)."""
        dept = u.get("department")
        return {"id": "u:" + u["username"], "name": u["username"], "full_name": u.get("full_name") or u["username"],
                "role": u["role"], "role_label": role_label(u["role"]), "scopes": role_scopes(u["role"]),
                "department": dept, "themes": themes_of(dept) if dept else None}  # fmt: skip

    def logout(self, token: str | None) -> None:
        if token:
            self.sessions.delete(hash_key(token))

    def _load(self) -> dict:
        if self.path is None or not self.path.exists():
            return {"keys": []}
        m = self.path.stat().st_mtime_ns
        if m != self._mtime:  # picks up created and revoked keys without a restart
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self._keys = {k["id"]: k for k in data["keys"]}
            self._mtime = m
        return {"keys": list(self._keys.values())}

    def authenticate(self, token: str | None) -> dict | None:
        if token and token.startswith("vss_"):
            rec = self.sessions.get(hash_key(token))
            u = self._load_users().get(rec["name"]) if rec else None
            if not rec or rec["exp"] <= time.time() or not u or u.get("disabled"):
                return None
            return self.principal_of(u)  # role and department changes apply immediately
        if not token or not token.startswith("vsk_"):
            return None
        self._load()
        parts = token.split("_", 2)
        rec = self._keys.get(parts[1]) if len(parts) == 3 else None
        if not rec or rec["revoked"] or not hmac.compare_digest(rec["hash"], hash_key(token)):
            return None
        return {
            "id": rec["id"],
            "name": rec["name"],
            "full_name": rec["name"],
            "role": rec["role"],
            "role_label": role_label(rec["role"]),
            "scopes": role_scopes(rec["role"]),
            "department": None,
            "themes": None,
        }


def token_from(request) -> str | None:
    auth = request.headers.get("authorization", "")
    return request.headers.get("x-api-key") or (auth[7:] if auth.lower().startswith("bearer ") else None)


class RateLimiter:
    def __init__(self, per_minute: int):
        self.n, self.hits, self.lock = per_minute, {}, threading.Lock()

    def check(self, who: str) -> int:
        """0 if allowed, else seconds to wait."""
        now = time.monotonic()
        with self.lock:
            q = self.hits.setdefault(who, deque())
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= self.n:
                return max(1, int(60 - (now - q[0])))
            q.append(now)
        return 0


class AccessMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, keyring: Keyring, audit_path: str | Path | None, rate_limit: int | None = None):
        super().__init__(app)
        self.keyring = keyring
        self.audit = Path(audit_path) if audit_path else None
        self.limiter = RateLimiter(rate_limit or keyring.rate)
        self._alock = threading.Lock()

    def _log(self, request, principal, status, scope):
        is_login = request.url.path == "/api/v1/login"
        if self.audit is None or not (
            scope in ("text", "export", "admin", "users")
            or status in (401, 403, 429)
            or is_login
            or request.method == "POST"
        ):
            return
        who = getattr(request.state, "login_user", None)
        rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "key_id": (principal or {}).get("id") or (f"u:{who}" if who else None), "name": (principal or {}).get("name") or who,
               "role": (principal or {}).get("role"), "method": request.method, "path": request.url.path, "query": str(request.url.query)[:200],
               "status": status, "client": request.client.host if request.client else None}  # fmt: skip
        with self._alock:
            self.audit.parent.mkdir(parents=True, exist_ok=True)
            with self.audit.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")

    async def dispatch(self, request, call_next):
        path, scope = request.url.path, scope_for(request.url.path)
        principal, resp = None, None
        if scope is not None or path in ("/api/v1/me", "/api/v1/logout"):
            if self.keyring.enabled:
                token = token_from(request)
                principal = self.keyring.authenticate(token)
                if principal is None:
                    resp = JSONResponse({"detail": "not signed in, or the session has expired"}, status_code=401)
                elif scope is not None and scope not in principal["scopes"]:
                    resp = JSONResponse(
                        {"detail": f"role '{principal['role']}' lacks the '{scope}' scope"}, status_code=403
                    )
            else:
                principal = {
                    "id": "open",
                    "name": "open mode",
                    "full_name": "Local user",
                    "role": "open",
                    "role_label": "Local (open mode)",
                    "scopes": ["company", "metrics", "text", "export", "resolve", "users", "admin"],
                    "department": None,
                    "themes": None,
                }
            if resp is None:
                wait = self.limiter.check(
                    principal["id"] if principal else (request.client.host if request.client else "?")
                )
                if wait:
                    resp = JSONResponse(
                        {"detail": "rate limit exceeded"}, status_code=429, headers={"Retry-After": str(wait)}
                    )
        if resp is None:
            request.state.principal = principal
            resp = await call_next(request)
        self._log(request, principal, resp.status_code, scope)
        for k, v in SECURITY_HEADERS.items():
            resp.headers.setdefault(k, v)
        if path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        if request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https":
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000")  # only ever sent over HTTPS
        return resp

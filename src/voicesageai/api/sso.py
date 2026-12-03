"""Single sign-on with OpenID Connect (authorization-code flow with PKCE), for Microsoft Entra ID, Google Workspace, Okta, Keycloak and the like.

Who may sign in: only people who already have an account (data/users.json) whose `email` matches the verified email in the identity
provider's ID token. Their role and department come from that account, so SSO never creates users or grants rights by itself.
Setup (data/sso.json; the secret comes from an environment variable, never from the file):
    {"issuer": "https://login.example.com/tenant", "client_id": "voicesage", "client_secret_env": "VOICESAGE_SSO_SECRET",
     "redirect_uri": "https://voicesage.example.com/api/v1/sso/callback", "scopes": "openid email profile",
     "allowed_email_domains": ["example.com"]}
Register `redirect_uri` with the provider. Link an account: python -m voicesageai.ops.users set-email --username maya --email maya@example.com
Needs the optional extra:  pip install "voicesageai[sso]"   (PyJWT with cryptography)
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

PENDING_SECONDS = 600


class SsoError(Exception):
    """Something the person can be told in a sentence; never contains a token or a secret."""


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _get_json(url: str, data: dict | None = None, headers: dict | None = None) -> dict:
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, headers=headers or {})  # noqa: S310
    with urllib.request.urlopen(req, timeout=10) as r:  # noqa: S310
        return json.loads(r.read().decode())


class Sso:
    def __init__(self, cfg: dict):
        for k in ("issuer", "client_id", "redirect_uri"):
            if not cfg.get(k):
                raise ValueError(f"sso.json needs '{k}'")
        self.cfg = cfg
        self.issuer = cfg["issuer"].rstrip("/")
        self._meta: dict | None = None
        self._pending: dict[str, dict] = {}
        self._lock = threading.Lock()

    @classmethod
    def load(cls, root: Path, path: str | Path | None = None) -> Sso | None:
        p = Path(path or os.environ.get("VOICESAGE_SSO") or root / "sso.json")
        return cls(json.loads(p.read_text(encoding="utf-8"))) if p.exists() else None

    def meta(self) -> dict:
        if self._meta is None:
            self._meta = _get_json(self.issuer + "/.well-known/openid-configuration")
            if self._meta.get("issuer", "").rstrip("/") != self.issuer:
                self._meta = None
                raise SsoError("the identity provider reports a different issuer than the one configured")
        return self._meta

    def begin(self) -> str:
        """The address to send the browser to. Remembers state, nonce and the PKCE secret for the answer."""
        state, nonce, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(24), secrets.token_urlsafe(48)
        now = time.time()
        with self._lock:
            self._pending = {k: v for k, v in self._pending.items() if v["exp"] > now}
            self._pending[state] = {"nonce": nonce, "verifier": verifier, "exp": now + PENDING_SECONDS}
        q = {"response_type": "code", "client_id": self.cfg["client_id"], "redirect_uri": self.cfg["redirect_uri"],
             "scope": self.cfg.get("scopes", "openid email profile"), "state": state, "nonce": nonce,
             "code_challenge": _b64(hashlib.sha256(verifier.encode()).digest()), "code_challenge_method": "S256"}  # fmt: skip
        return self.meta()["authorization_endpoint"] + "?" + urllib.parse.urlencode(q)

    def finish(self, code: str, state: str) -> str:
        """Check the answer from the provider and return the verified email address. Raises SsoError otherwise."""
        try:
            import jwt
        except ImportError as e:
            raise SsoError("single sign-on needs the 'sso' extra: pip install PyJWT[crypto]") from e
        with self._lock:
            pend = self._pending.pop(state or "", None)  # one use only
        if not pend or pend["exp"] < time.time():
            raise SsoError("the sign-in attempt expired or was not started here; try again")
        secret = os.environ.get(self.cfg.get("client_secret_env", ""), "") if self.cfg.get("client_secret_env") else ""
        form = {"grant_type": "authorization_code", "code": code, "redirect_uri": self.cfg["redirect_uri"],
                "client_id": self.cfg["client_id"], "code_verifier": pend["verifier"]}  # fmt: skip
        if secret:
            form["client_secret"] = secret
        try:
            tok = _get_json(self.meta()["token_endpoint"], form)
            idt = tok["id_token"]
            key = jwt.PyJWKClient(self.meta()["jwks_uri"]).get_signing_key_from_jwt(idt).key
            claims = jwt.decode(idt, key, algorithms=["RS256", "ES256", "PS256"], audience=self.cfg["client_id"],
                                issuer=self.issuer, options={"require": ["exp", "iat", "iss", "aud"]}, leeway=60)  # fmt: skip
        except SsoError:
            raise
        except Exception as e:  # noqa: BLE001
            raise SsoError(f"the identity provider's answer could not be verified ({type(e).__name__})") from e
        if not secrets.compare_digest(str(claims.get("nonce", "")), pend["nonce"]):
            raise SsoError("the sign-in answer does not match the request (nonce)")
        email = str(claims.get(self.cfg.get("email_claim", "email"), "")).strip().lower()
        if not email or claims.get("email_verified") is False:
            raise SsoError("the identity provider did not give a verified email address")
        domains = [d.lower() for d in self.cfg.get("allowed_email_domains", [])]
        if domains and email.rsplit("@", 1)[-1] not in domains:
            raise SsoError("that email domain is not allowed")
        return email

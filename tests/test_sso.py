"""Single sign-on against a stand-in identity provider (real HTTP on localhost)."""

import json
from urllib.parse import parse_qs, urlparse

import pytest

jwt = pytest.importorskip("jwt")
pytest.importorskip("cryptography")
pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402
from idp_stub import CLIENT, Idp  # noqa: E402

from voicesageai.api import create_app  # noqa: E402
from voicesageai.ops import users as um  # noqa: E402


@pytest.fixture()
def built_warehouse(tmp_path):
    import sqlite3

    p = tmp_path / "w.sqlite"
    c = sqlite3.connect(p)
    c.execute("CREATE TABLE kpi_monthly (year_month TEXT)")
    c.commit()
    c.close()
    return p


@pytest.fixture()
def env(tmp_path, built_warehouse):
    idp = Idp()
    (tmp_path / "sso.json").write_text(
        json.dumps(
            {
                "issuer": idp.url,
                "client_id": CLIENT,
                "redirect_uri": "http://testserver/api/v1/sso/callback",
                "allowed_email_domains": ["example.com"],
            }
        ),
        encoding="utf-8",
    )
    uf = tmp_path / "users.json"
    um.create_user(uf, "maya", "viewer", "long-enough-pw", email="maya@example.com")
    um.create_user(uf, "gone", "viewer", "long-enough-pw", email="gone@example.com")
    um.set_disabled(uf, "gone", True)
    um.create_user(uf, "other", "viewer", "long-enough-pw")
    app = create_app(
        built_warehouse,
        users_path=uf,
        keys_path=tmp_path / "none.json",
        audit_path=tmp_path / "audit.log",
        sso_path=tmp_path / "sso.json",
        sessions_path=tmp_path / "s.db",
        warm=False,
    )
    yield TestClient(app, follow_redirects=False), idp
    idp.srv.shutdown()


def start(c) -> str:
    r = c.get("/api/v1/sso/login")
    assert r.status_code == 302
    return r.headers["location"]


def test_health_says_sso_is_available(env):
    c, _ = env
    assert c.get("/api/v1/health").json()["sso"] is True


def test_full_sign_in_gives_the_linked_accounts_session(env):
    c, idp = env
    url = start(c)
    q = parse_qs(urlparse(url).query)
    assert q["code_challenge_method"] == ["S256"] and q["response_type"] == ["code"]
    code = idp.code_for(url)
    r = c.get("/api/v1/sso/callback", params={"code": code, "state": q["state"][0]})
    assert r.status_code == 302 and r.headers["location"].startswith("/#sso_token=vss_")
    token = r.headers["location"].split("=", 1)[1]
    me = c.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"}).json()
    assert me["name"] == "maya" and me["role"] == "viewer"


@pytest.mark.parametrize(
    "case,over,email,message",
    [
        ("unknown email", {}, "nobody@example.com", "No active VoiceSageAI account"),
        ("disabled account", {}, "gone@example.com", "No active VoiceSageAI account"),
        ("wrong domain", {}, "maya@evil.com", "domain is not allowed"),
        ("wrong nonce", {"nonce": "x"}, "maya@example.com", "nonce"),
        ("wrong audience", {"aud": "someone-else"}, "maya@example.com", "could not be verified"),
        ("expired", {"exp": 1000, "iat": 900}, "maya@example.com", "could not be verified"),
        ("unverified email", {"email_verified": False}, "maya@example.com", "verified email"),
    ],
)
def test_bad_answers_are_refused_with_a_reason_and_no_token(env, case, over, email, message):
    c, idp = env
    url = start(c)
    state = parse_qs(urlparse(url).query)["state"][0]
    r = c.get("/api/v1/sso/callback", params={"code": idp.code_for(url, email=email, **over), "state": state})
    loc = r.headers["location"]
    assert r.status_code == 302 and loc.startswith("/#sso_error=") and "sso_token" not in loc, case
    assert message.lower().replace(" ", "%20") in loc.lower() or message.lower() in loc.lower().replace("%20", " "), (
        case,
        loc,
    )


def test_state_is_single_use_and_must_come_from_this_server(env):
    c, idp = env
    url = start(c)
    state = parse_qs(urlparse(url).query)["state"][0]
    code = idp.code_for(url)
    assert (
        c.get("/api/v1/sso/callback", params={"code": code, "state": state})
        .headers["location"]
        .startswith("/#sso_token=")
    )
    again = c.get("/api/v1/sso/callback", params={"code": idp.code_for(url), "state": state})
    assert "sso_error" in again.headers["location"]  # replay
    forged = c.get("/api/v1/sso/callback", params={"code": idp.code_for(url), "state": "made-up"})
    assert "sso_error" in forged.headers["location"]


def test_issuer_mismatch_is_refused(env):
    c, idp = env
    idp.issuer_claimed = "https://evil.example"
    r = c.get("/api/v1/sso/login")
    assert "sso_error" in r.headers["location"]

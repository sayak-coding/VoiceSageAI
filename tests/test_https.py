"""HTTPS support: HSTS only over HTTPS, and the certificate flags are checked."""

import sqlite3

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from voicesageai.api import create_app  # noqa: E402
from voicesageai.api.__main__ import main  # noqa: E402


@pytest.fixture()
def client(tmp_path):
    p = tmp_path / "w.sqlite"
    c = sqlite3.connect(p)
    c.execute("CREATE TABLE kpi_monthly (year_month TEXT)")
    c.commit()
    c.close()
    return lambda base: TestClient(
        create_app(
            p,
            users_path=tmp_path / "u.json",
            keys_path=tmp_path / "k.json",
            audit_path=tmp_path / "a.log",
            sessions_path=tmp_path / "s.db",
        ),
        base_url=base,
    )


def test_hsts_is_sent_over_https_and_never_over_plain_http(client):
    assert "max-age" in client("https://testserver").get("/api/v1/health").headers["strict-transport-security"]
    assert "strict-transport-security" not in client("http://testserver").get("/api/v1/health").headers
    via_proxy = client("http://testserver").get("/api/v1/health", headers={"X-Forwarded-Proto": "https"})
    assert "strict-transport-security" in via_proxy.headers


def test_certificate_and_key_must_be_given_together(tmp_path):
    p = tmp_path / "w.sqlite"
    c = sqlite3.connect(p)
    c.execute("CREATE TABLE kpi_monthly (year_month TEXT)")
    c.commit()
    c.close()
    with pytest.raises(SystemExit, match="go together"):
        main(["--db", str(p), "--ssl-certfile", "cert.pem"])

"""python -m voicesageai.api [--db data/current.json] [--keys data/api_keys.json] [--host 127.0.0.1] [--port 8000]"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

LOOPBACK = {"127.0.0.1", "localhost", "::1"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Serve the VoiceSageAI API and dashboard")
    ap.add_argument(
        "--db",
        default=None,
        help="a warehouse file, or a current.json pointer (default: data/current.json if present, else data/warehouse.duckdb)",
    )
    ap.add_argument(
        "--keys",
        default=None,
        help="API key file (default: api_keys.json next to the data; if absent the API runs in open mode)",
    )
    ap.add_argument("--users", default=None, help="user file (default: users.json next to the data)")
    ap.add_argument(
        "--with-real-data", action="store_true", help="also offer the real Olist (Brazil) dataset in the Dataset box"
    )
    ap.add_argument(
        "--ssl-certfile", help="PEM certificate: serve HTTPS directly (or put a proxy such as Caddy in front)"
    )
    ap.add_argument("--ssl-keyfile", help="PEM private key for --ssl-certfile")
    ap.add_argument(
        "--behind-proxy",
        metavar="IPS",
        help="trust X-Forwarded-For/-Proto from these proxy addresses (comma list), so lockouts and the access log see the real client",
    )
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args(argv)
    db = (
        a.db
        or os.environ.get("VOICESAGE_DB")
        or ("data/current.json" if Path("data/current.json").exists() else "data/warehouse.duckdb")
    )
    if a.with_real_data:
        os.environ["VOICESAGE_REAL_DATA"] = "1"
    import uvicorn

    from .app import create_app

    app = create_app(db, keys_path=a.keys, users_path=a.users, warm=True)
    open_mode = not app.state.keyring.enabled
    if open_mode and a.host not in LOOPBACK:
        raise SystemExit(
            f"Refusing to listen on {a.host} without any users: anyone on the network could read the data.\n"
            "Create a user first:  python -m voicesageai.ops.users create --username admin --role admin"
        )
    print(
        f"VoiceSageAI on {'https' if a.ssl_certfile else 'http'}://{a.host}:{a.port}  (API docs: /docs)  access: {'OPEN (local use only)' if open_mode else 'sign-in required'}"
    )
    if bool(a.ssl_certfile) != bool(a.ssl_keyfile):
        raise SystemExit("--ssl-certfile and --ssl-keyfile go together")
    tls = {"ssl_certfile": a.ssl_certfile, "ssl_keyfile": a.ssl_keyfile} if a.ssl_certfile else {}
    proxy = {"proxy_headers": True, "forwarded_allow_ips": a.behind_proxy} if a.behind_proxy else {}
    uvicorn.run(app, host=a.host, port=a.port, log_level="info", **tls, **proxy)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

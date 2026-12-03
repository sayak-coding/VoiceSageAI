"""API key management. Keys are shown once; only a SHA-256 hash is stored.

python -m voicesageai.ops.keys create --name alice --role analyst   # prints the key once
python -m voicesageai.ops.keys list
python -m voicesageai.ops.keys revoke --id <id>
The key file defaults to data/api_keys.json (override with --file or the VOICESAGE_KEYS environment variable) and must never be
committed (it is in .gitignore).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

from ..org import is_department_role, roles

DEFAULT_FILE = "data/api_keys.json"


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"keys": []}


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def create_key(path: str | Path, name: str, role: str) -> tuple[str, dict]:
    if role not in roles():
        raise ValueError(f"role must be one of {sorted(roles())}")
    if is_department_role(role):
        raise ValueError(
            "API keys cannot hold a department role; department staff sign in with a user name and password"
        )
    path = Path(path)
    data = _read(path)
    kid = secrets.token_hex(4)
    key = f"vsk_{kid}_{secrets.token_urlsafe(24)}"
    rec = {
        "id": kid,
        "name": name,
        "role": role,
        "hash": hash_key(key),
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "revoked": False,
    }
    data["keys"].append(rec)
    _write(path, data)
    return key, rec


def revoke_key(path: str | Path, kid: str) -> bool:
    path = Path(path)
    data = _read(path)
    for k in data["keys"]:
        if k["id"] == kid and not k["revoked"]:
            k["revoked"] = True
            _write(path, data)
            return True
    return False


def list_keys(path: str | Path) -> list[dict]:
    return [{k: v for k, v in r.items() if k != "hash"} for r in _read(Path(path))["keys"]]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Manage VoiceSageAI API keys")
    ap.add_argument("--file", default=os.environ.get("VOICESAGE_KEYS", DEFAULT_FILE))
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create")
    c.add_argument("--name", required=True)
    c.add_argument("--role", required=True, choices=sorted(r for r in roles() if not is_department_role(r)))
    sub.add_parser("list")
    r = sub.add_parser("revoke")
    r.add_argument("--id", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "create":
        key, rec = create_key(a.file, a.name, a.role)
        print(
            f"Created {rec['role']} key '{rec['name']}' (id {rec['id']}). Copy it now; it cannot be shown again:\n\n  {key}\n"
        )
    elif a.cmd == "list":
        for k in list_keys(a.file):
            print(
                f"{k['id']}  {k['role']:<8} {k['name']:<20} created {k['created']}{'  REVOKED' if k['revoked'] else ''}"
            )
    else:
        print("revoked" if revoke_key(a.file, a.id) else "no such active key")
    return 0


if __name__ == "__main__":
    sys.exit(main())

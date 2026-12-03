"""User accounts for the dashboard: user name + password. Passwords are stored only as salted scrypt hashes.

python -m voicesageai.ops.users create --username maya --role analyst     # asks for the password (hidden)
python -m voicesageai.ops.users create --username raj --role dept_head --department "Logistics"
python -m voicesageai.ops.users list
python -m voicesageai.ops.users set-password --username maya
python -m voicesageai.ops.users disable --username maya        (enable: `enable`)
The file defaults to data/users.json (override with --file or VOICESAGE_USERS); it is in .gitignore.
"""

from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

from ..org import departments, is_department_role, roles

DEFAULT_FILE = "data/users.json"
MIN_PASSWORD = 10
USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._@-]{2,39}$")
_N, _R, _P = 2**14, 8, 1


def normalise(username: str) -> str:
    u = username.strip().lower()
    if not USERNAME_RE.match(u):
        raise ValueError("user name: 3-40 characters, letters, digits and . _ @ - only")
    return u


def check_password(password: str) -> None:
    if len(password) < MIN_PASSWORD:
        raise ValueError(f"password must be at least {MIN_PASSWORD} characters")


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    b = lambda x: base64.b64encode(x).decode()  # noqa: E731
    return f"scrypt${_N}${_R}${_P}${b(salt)}${b(dk)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, dk = stored.split("$")
        got = hashlib.scrypt(
            password.encode("utf-8"), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=32
        )
        return hmac.compare_digest(got, base64.b64decode(dk))
    except Exception:
        return False


DUMMY_HASH = hash_password(
    "not-a-real-password"
)  # verified when the user does not exist, so timing does not reveal accounts


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"users": []}


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _find(data: dict, username: str) -> dict | None:
    return next((u for u in data["users"] if u["username"] == username), None)


def _check_role(role: str, department: str | None) -> str | None:
    if role not in roles():
        raise ValueError(f"role must be one of {sorted(roles())}")
    if is_department_role(role):
        if department not in departments():
            raise ValueError(f"a department is required for this role; choose one of {departments()}")
        return department
    return None  # company-wide roles have no department


def _other_admins(data: dict, username: str) -> int:
    return sum(1 for u in data["users"] if u["role"] == "admin" and not u["disabled"] and u["username"] != username)


def _email(email: str | None) -> str | None:
    if not email:
        return None
    email = email.strip().lower()
    if len(email) > 120 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("that does not look like an email address")
    return email


def set_email(path: str | Path, username: str, email: str | None) -> bool:
    """Link (or clear) the email address single sign-on matches against. Two accounts cannot share one."""
    path = Path(path)
    data = _read(path)
    u = _find(data, normalise(username))
    if not u:
        return False
    e = _email(email)
    if e and any(x.get("email") == e and x is not u for x in data["users"]):
        raise ValueError("another account already uses that email address")
    u["email"] = e
    _write(path, data)
    return True


def create_user(path: str | Path, username: str, role: str, password: str, department: str | None = None,
                full_name: str = "", created_by: str | None = None, email: str | None = None) -> dict:  # fmt: skip
    department = _check_role(role, department)
    username = normalise(username)
    check_password(password)
    path = Path(path)
    data = _read(path)
    if _find(data, username):
        raise ValueError(f"user '{username}' already exists")
    rec = {"username": username, "full_name": full_name.strip()[:80], "role": role, "department": department,
           "hash": hash_password(password), "disabled": False, "created_by": created_by, "email": _email(email),
           "created": datetime.now(timezone.utc).isoformat(timespec="seconds")}  # fmt: skip
    data["users"].append(rec)
    _write(path, data)
    return {k: v for k, v in rec.items() if k != "hash"}


def update_user(path: str | Path, username: str, *, role: str | None = None, department: str | None = None,
                full_name: str | None = None, disabled: bool | None = None, password: str | None = None) -> dict | None:  # fmt: skip
    """Change a user. Returns the new record (without the hash), or None if there is no such user."""
    path = Path(path)
    data = _read(path)
    username = normalise(username)
    u = _find(data, username)
    if not u:
        return None
    new_role = role or u["role"]
    new_dept = _check_role(new_role, department if department is not None else u.get("department"))
    if u["role"] == "admin" and not _other_admins(data, username) and (new_role != "admin" or disabled):
        raise ValueError("this is the last active admin; create another admin first")
    if password is not None:
        check_password(password)
        u["hash"] = hash_password(password)
    u["role"], u["department"] = new_role, new_dept
    if full_name is not None:
        u["full_name"] = full_name.strip()[:80]
    if disabled is not None:
        u["disabled"] = bool(disabled)
    _write(path, data)
    return {k: v for k, v in u.items() if k != "hash"}


def set_password(path: str | Path, username: str, password: str) -> bool:
    return update_user(path, username, password=password) is not None


def set_disabled(path: str | Path, username: str, disabled: bool) -> bool:
    return update_user(path, username, disabled=disabled) is not None


def list_users(path: str | Path) -> list[dict]:
    return [{k: v for k, v in u.items() if k != "hash"} for u in _read(Path(path))["users"]]


def _ask_password() -> str:
    p1 = getpass.getpass("Password: ")
    if p1 != getpass.getpass("Repeat password: "):
        raise ValueError("passwords do not match")
    return p1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Manage VoiceSageAI dashboard users")
    ap.add_argument("--file", default=os.environ.get("VOICESAGE_USERS", DEFAULT_FILE))
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create")
    c.add_argument("--username", required=True)
    c.add_argument("--role", required=True, choices=sorted(roles()))
    c.add_argument("--department", choices=departments(), help="required for dept_user and dept_head")
    c.add_argument("--full-name", default="")
    c.add_argument("--password", help="avoid: it ends up in your shell history; leave out to be asked")
    s = sub.add_parser("set-password")
    s.add_argument("--username", required=True)
    s.add_argument("--password")
    for name in ("disable", "enable"):
        sub.add_parser(name).add_argument("--username", required=True)
    se = sub.add_parser("set-email", help="link the email address used by single sign-on (leave --email out to clear)")
    se.add_argument("--username", required=True)
    se.add_argument("--email")
    sub.add_parser("list")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "create":
            rec = create_user(a.file, a.username, a.role, a.password or _ask_password(), a.department, a.full_name)
            print(f"Created {rec['role']} user '{rec['username']}'.")
        elif a.cmd == "set-password":
            ok = set_password(a.file, a.username, a.password or _ask_password())
            print("password changed (existing sessions end when the API restarts)" if ok else "no such user")
        elif a.cmd == "set-email":
            print("done" if set_email(a.file, a.username, a.email) else "no such user")
        elif a.cmd in ("disable", "enable"):
            print("done" if set_disabled(a.file, a.username, a.cmd == "disable") else "no such user")
        else:
            for u in list_users(a.file):
                flag = "  DISABLED" if u["disabled"] else ""
                dept = u.get("department") or "-"
                print(f"{u['username']:<20} {u['role']:<10} {dept:<28} created {u['created']}{flag}")
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

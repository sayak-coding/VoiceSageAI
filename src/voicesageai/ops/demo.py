"""One-command demo: python -m voicesageai.ops.demo [--scale small] [--data data]

Generates a synthetic world, simulates the annotation sample, runs the scheduled pipeline (publishing the result),
creates an admin and a viewer user with random passwords (shown once) and prints how to start the dashboard. Safe to re-run.
"""

from __future__ import annotations

import argparse
import secrets
import subprocess
import sys
from pathlib import Path

from .users import create_user


def _run(*args: str) -> int:
    print("\n$ python -m " + " ".join(args))
    return subprocess.call([sys.executable, "-m", *args])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default="data")
    ap.add_argument("--scale", default="small", choices=["tiny", "small", "default", "large"])
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--no-users", action="store_true", help="skip user creation (open, loopback-only mode)")
    a = ap.parse_args(argv)
    data = Path(a.data)

    steps = [
        ("voicesageai.generator", "--out", str(data), "--seed", str(a.seed), "--scale", a.scale),
        ("voicesageai.nlp.annotate", "--truth", str(data / "ground_truth"), "--out", str(data / "annotations")),
        (
            "voicesageai.ops.scheduler",
            "--raw",
            str(data / "raw"),
            "--data",
            str(data),
            "--truth",
            str(data / "ground_truth"),
            "--annotations",
            str(data / "annotations" / "annotations.csv"),
            "--retries",
            "0",
            "--force",
        ),
    ]
    for step in steps:
        rc = _run(*step)
        if rc != 0:
            print(f"\nDemo stopped: `{step[0]}` exited with {rc}. See {data / 'ops.log'}.")
            return rc

    users_file = data / "users.json"
    if not a.no_users:
        print("\nUsers (passwords are shown once, store them now):")
        for role in ("admin", "viewer"):
            pw = secrets.token_urlsafe(12)
            create_user(users_file, role, role, pw)
            print(f"  user name: {role:7s} password: {pw}")
    print(
        "\nStart the app:\n"
        f"  python -m voicesageai.api --db {data / 'current.json'}"
        + ("" if a.no_users else f" --users {users_file}")
        + "\nthen open http://127.0.0.1:8000"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

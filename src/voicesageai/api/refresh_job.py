"""Run "bring the data up to now" from the dashboard.

The work is `python -m voicesageai.ops.refresh` in a separate process, so a long pipeline run never slows the API (no shared
interpreter lock) and a crash cannot take the dashboard down. The child prints `::step <id>` lines for progress and a final JSON
line with the result. When it publishes, the API follows the new `current.json` by itself; `on_done` only warms the caches so the
first person to look does not wait.

One refresh at a time: a second request while one is running is refused. The state lives in memory (a restart forgets a finished
job but never a published run: that is on disk).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

STEPS = [
    ("generate", "Collecting new feedback, orders and tickets"),
    ("annotate", "Preparing the evaluation sample"),
    ("pipeline", "Cleaning, scoring and building the warehouse"),
]
LIMIT_SECONDS = 45 * 60  # a run that takes longer than this is stopped


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class RefreshJob:
    def __init__(self, data_dir: str | Path, engine, on_done=None, command=None, limit: float = LIMIT_SECONDS):
        self.data_dir = Path(data_dir)
        self._engine = engine  # callable -> "duckdb" | "sqlite", read when a run starts
        self._on_done = on_done
        self._command = command  # tests replace the child process
        self._limit = limit
        self._lock = threading.Lock()
        self._s: dict = {"state": "idle"}
        self._tail: deque = deque(maxlen=30)

    # ------------------------------------------------------------------ view
    def status(self) -> dict:
        with self._lock:
            s = dict(self._s)
            tail = list(self._tail)
        s["steps"] = [{"id": i, "label": label} for i, label in STEPS]
        if s["state"] == "running":
            s["elapsed_s"] = int(time.time() - s["_t0"])
        s.pop("_t0", None)
        if s["state"] == "failed":
            s["log"] = tail[-12:]
        return s

    @property
    def running(self) -> bool:
        with self._lock:
            return self._s["state"] == "running"

    # ------------------------------------------------------------------ start
    def start(self, who: str = "?") -> dict:
        with self._lock:
            if self._s["state"] == "running":
                raise RuntimeError("a refresh is already running")
            self._tail.clear()
            self._s = {
                "state": "running",
                "step": "generate",
                "started_at": _now(),
                "started_by": who,
                "_t0": time.time(),
            }
        threading.Thread(target=self._run, name="voicesage-refresh", daemon=True).start()
        return self.status()

    def _cmd(self) -> list[str]:
        if self._command:
            return list(self._command(self._engine()))
        return [
            sys.executable,
            "-u",
            "-m",
            "voicesageai.ops.refresh",
            "--data",
            str(self.data_dir.resolve()),
            "--engine",
            self._engine(),
        ]

    def _finish(self, **fields) -> None:
        with self._lock:
            t0 = self._s.get("_t0", time.time())
            self._s = {**self._s, **fields, "finished_at": _now(), "elapsed_s": int(time.time() - t0)}
            self._s.pop("step", None)
        if self._on_done:
            try:
                self._on_done()
            except Exception:  # warming is best effort
                pass

    def _run(self) -> None:
        result, proc = None, None
        try:
            proc = subprocess.Popen(
                self._cmd(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},  # Windows pipes default to a legacy code page
            )  # fmt: skip
            killer = threading.Timer(self._limit, proc.kill)
            killer.daemon = True
            killer.start()
            for line in proc.stdout:
                line = line.rstrip()
                if line.startswith("::step "):
                    with self._lock:
                        self._s["step"] = line[7:].strip()
                    continue
                if line:
                    self._tail.append(line[:300])
                if line.startswith("{") and line.endswith("}"):
                    try:
                        result = json.loads(line)
                    except ValueError:
                        pass
            code = proc.wait()
            killer.cancel()
        except Exception as err:  # the child could not even start
            self._finish(state="failed", message=f"Could not start the refresh: {err}")
            return
        if result and result.get("status") == "published" and code == 0:
            self._finish(
                state="done",
                message="Data is up to date.",
                result={k: result.get(k) for k in ("run_id", "feed_through", "monitoring", "raw_rows")},
            )
        elif result and result.get("status") == "busy":
            self._finish(
                state="failed",
                message="Another refresh (for example the scheduled one) is already running. Try again in a few minutes.",
                result=result,
            )
        elif result and result.get("status") not in (None, "published"):
            self._finish(
                state="failed",
                message=f"The new data was not published ({result.get('status')}); the dashboard keeps showing the previous data.",
                result=result,
            )
        else:
            self._finish(
                state="failed",
                message="The refresh stopped before it finished; the dashboard keeps showing the previous data.",
            )

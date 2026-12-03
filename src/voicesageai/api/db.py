"""Read-only access to the built warehouse for the API. Every query is parameterised; identifiers come from whitelists.

`path` may be a warehouse file or a `current.json` pointer written by the scheduler. With a pointer the API follows it: when a
new run is published the connection is swapped without restarting the service (zero-downtime refresh).
"""

from __future__ import annotations

import json
import math
import sqlite3
import threading
from pathlib import Path


def _clean(v):
    if v is None:
        return None
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    if hasattr(v, "item"):  # numpy scalar
        return _clean(v.item())
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return v


class Db:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(f"warehouse not found: {self.path} (run the pipeline first)")
        self._lock = threading.RLock()
        self._con = None
        self._stamp = None
        self.info: dict = {}
        self._connect()

    # ---- pointer handling
    @property
    def is_pointer(self) -> bool:
        return self.path.suffix == ".json"

    def _resolve(self) -> tuple[Path, dict]:
        if not self.is_pointer:
            return self.path, {}
        ptr = json.loads(self.path.read_text(encoding="utf-8"))
        wh = (self.path.parent / ptr["warehouse"]).resolve()
        if not wh.exists():
            raise FileNotFoundError(f"pointer {self.path} refers to a missing warehouse: {wh}")
        return wh, ptr

    def _connect(self) -> None:
        wh, ptr = self._resolve()
        con = self._open(wh)
        old, self._con = self._con, con
        self.warehouse, self.info = wh, ptr
        self.engine = "duckdb" if wh.suffix == ".duckdb" else "sqlite"
        self._stamp = self._current_stamp()
        if old is not None:
            try:
                old.close()
            except Exception:
                pass

    @staticmethod
    def _open(wh: Path):
        if wh.suffix == ".duckdb":
            try:
                import duckdb
            except Exception as e:  # blocked DLL (Application Control) or missing package
                raise RuntimeError(
                    f"Cannot load DuckDB ({e}). Re-run the pipeline with --engine sqlite, "
                    "or point current.json at a warehouse.sqlite file."
                ) from e
            return duckdb.connect(str(wh), read_only=True)
        return sqlite3.connect(f"file:{wh}?mode=ro", uri=True, check_same_thread=False)

    def _current_stamp(self):
        return self.path.stat().st_mtime_ns if self.is_pointer else None

    def refresh(self) -> bool:
        """Reopen the warehouse if the pointer changed. Cheap (one stat) and safe to call on every request."""
        if not self.is_pointer:
            return False
        with self._lock:
            try:
                stamp = self._current_stamp()
                if stamp != self._stamp:
                    self._connect()
                    return True
            except Exception:  # a half-published or missing pointer: keep serving the old data
                return False
        return False

    # ---- queries
    def rows(self, sql: str, params: list | tuple = ()) -> list[dict]:
        self.refresh()
        with self._lock:
            if self.engine == "duckdb":
                cur = self._con.execute(sql, list(params))
            else:
                cur = self._con.execute(sql, tuple(params))
            cols = [c[0] for c in cur.description]
            data = cur.fetchall()
        return [{c: _clean(v) for c, v in zip(cols, r)} for r in data]

    def one(self, sql: str, params: list | tuple = ()):
        r = self.rows(sql, params)
        return r[0] if r else None

    def scalar(self, sql: str, params: list | tuple = ()):
        r = self.one(sql, params)
        return None if r is None else next(iter(r.values()))

    def tables(self) -> set[str]:
        if self.engine == "duckdb":
            q = "SELECT table_name AS n FROM information_schema.tables WHERE table_schema='main'"
        else:
            q = "SELECT name AS n FROM sqlite_master WHERE type IN ('table','view')"
        return {r["n"] for r in self.rows(q)}

    def run_dir(self) -> Path | None:
        """The processed-run folder of the data being served (monitoring report, models), when known."""
        if self.info.get("processed"):
            return self.path.parent / self.info["processed"]
        root = self.warehouse.parent / "processed"
        runs = sorted(root.glob("run_*")) if root.exists() else []
        return runs[-1] if runs else None

    def close(self):
        self._con.close()

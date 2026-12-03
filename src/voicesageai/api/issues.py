"""Issue tracker: the status of each complaint theme (pending / in process / resolved) and who changed it.

The warehouse is rebuilt on every pipeline run, so this state lives in its own small SQLite file (data/issues.db) next to it and
survives new runs. History is append-only: every change records who, when, the old and new status and a note.
"""

from __future__ import annotations

import sqlite3
import threading
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path

STATUSES = ("pending", "in_process", "resolved")
LABELS = {"pending": "Pending", "in_process": "In process", "resolved": "Resolved"}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS issue_status (
    theme TEXT PRIMARY KEY, status TEXT NOT NULL, updated_by TEXT, updated_by_name TEXT, updated_at TEXT, note TEXT,
    resolved_by TEXT, resolved_by_name TEXT, resolved_at TEXT);
CREATE TABLE IF NOT EXISTS issue_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT, theme TEXT NOT NULL, department TEXT, old_status TEXT, new_status TEXT NOT NULL,
    changed_by TEXT NOT NULL, changed_by_name TEXT, changed_at TEXT NOT NULL, note TEXT, effective_date TEXT);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class IssueStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        with self._connect() as con:
            con.executescript(_SCHEMA)
            if "effective_date" not in {r["name"] for r in con.execute("PRAGMA table_info(issue_history)")}:
                con.execute(
                    "ALTER TABLE issue_history ADD COLUMN effective_date TEXT"
                )  # files made before "did the fix work?"

    def _connect(self):
        con = sqlite3.connect(self.path, timeout=10)
        con.row_factory = sqlite3.Row
        return con

    def all(self) -> dict[str, dict]:
        with closing(self._connect()) as con:
            return {r["theme"]: dict(r) for r in con.execute("SELECT * FROM issue_status")}

    def get(self, theme: str) -> dict:
        return self.all().get(theme) or {"theme": theme, "status": "pending"}

    def set_status(
        self, theme: str, status: str, user: str, user_name: str, department: str | None, note: str = "",
        effective_date: str | None = None,
    ) -> dict:  # fmt: skip
        """`effective_date` (YYYY-MM-DD) is the day the fix really took effect, for people who record the change later."""
        if status not in STATUSES:
            raise ValueError(f"status must be one of {list(STATUSES)}")
        eff = None
        if effective_date:
            try:
                eff = date.fromisoformat(str(effective_date)[:10])
            except ValueError as e:
                raise ValueError("the effective date must look like 2026-03-15") from e
            if eff > datetime.now(timezone.utc).date():
                raise ValueError("the effective date cannot be in the future")
            if eff.year < 2000:
                raise ValueError("the effective date is not plausible")
        note = (note or "").strip()[:500]
        with self._lock, closing(self._connect()) as con:
            cur = con.execute("SELECT * FROM issue_status WHERE theme = ?", (theme,)).fetchone()
            old = cur["status"] if cur else "pending"
            if cur and old == status and not note:
                return dict(cur)  # nothing changed, nothing to record
            now = _now()
            resolved = (user, user_name, now) if status == "resolved" else (None, None, None)
            if status == "resolved" and cur and old == "resolved":
                resolved = (cur["resolved_by"], cur["resolved_by_name"], cur["resolved_at"])
            con.execute(
                "INSERT INTO issue_status (theme, status, updated_by, updated_by_name, updated_at, note, resolved_by, resolved_by_name, resolved_at) "
                "VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(theme) DO UPDATE SET status=excluded.status, updated_by=excluded.updated_by, "
                "updated_by_name=excluded.updated_by_name, updated_at=excluded.updated_at, note=excluded.note, resolved_by=excluded.resolved_by, "
                "resolved_by_name=excluded.resolved_by_name, resolved_at=excluded.resolved_at",
                (theme, status, user, user_name, now, note, *resolved),
            )
            con.execute(
                "INSERT INTO issue_history (theme, department, old_status, new_status, changed_by, changed_by_name, changed_at, note, effective_date) VALUES (?,?,?,?,?,?,?,?,?)",
                (theme, department, old, status, user, user_name, now, note, eff.isoformat() if eff else None),
            )
            con.commit()
            return dict(con.execute("SELECT * FROM issue_status WHERE theme = ?", (theme,)).fetchone())

    def history(self, themes: list[str] | None = None, theme: str | None = None, limit: int = 200) -> list[dict]:
        sql, p = "SELECT * FROM issue_history", []
        where = []
        if theme:
            where.append("theme = ?")
            p.append(theme)
        if themes is not None:
            where.append("theme IN (%s)" % ",".join("?" * len(themes)) if themes else "1=0")
            p += list(themes)
        if where:
            sql += " WHERE " + " AND ".join(where)
        with closing(self._connect()) as con:
            return [dict(r) for r in con.execute(sql + " ORDER BY id DESC LIMIT ?", p + [limit])]

    def timeline(self, theme: str) -> list[dict]:
        """Every status change of one issue, oldest first."""
        with closing(self._connect()) as con:
            return [dict(r) for r in con.execute("SELECT * FROM issue_history WHERE theme = ? ORDER BY id", (theme,))]

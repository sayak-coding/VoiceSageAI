"""A tiny engine adapter so the same SQL runs on DuckDB (preferred) or SQLite (zero-install fallback).

All warehouse SQL is written in the portable subset both engines understand (CTAS, window functions,
CASE, COALESCE, SUBSTR/REPLACE/CAST), and ISO dates are stored as text, so results are identical.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd


def duckdb_available() -> bool:
    try:
        import duckdb  # noqa: F401
    except Exception:  # ImportError, or a blocked DLL on locked-down Windows machines
        return False
    return True


class Warehouse:
    def __init__(self, path: str | Path, engine: str = "auto"):
        if engine == "auto":
            engine = "duckdb" if duckdb_available() else "sqlite"
        if engine not in ("duckdb", "sqlite"):
            raise ValueError("engine must be 'auto', 'duckdb' or 'sqlite'")
        self.engine, self.path = engine, Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            self.path.unlink()  # the warehouse is rebuilt from the clean layer on every run
        if engine == "duckdb":
            import duckdb

            self.con = duckdb.connect(str(self.path))
        else:
            self.con = sqlite3.connect(str(self.path))

    @classmethod
    def open_existing(cls, path: str | Path, engine: str = "auto", read_only: bool = True) -> Warehouse:
        """Open a warehouse that was already built (the constructor would delete and rebuild it)."""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(path)
        if engine == "auto":
            engine = "duckdb" if path.suffix == ".duckdb" and duckdb_available() else "sqlite"
        self = cls.__new__(cls)
        self.engine, self.path = engine, path
        if engine == "duckdb":
            import duckdb

            self.con = duckdb.connect(str(path), read_only=read_only)
        else:
            self.con = sqlite3.connect(str(path))
        return self

    # ---- writes
    def load(self, name: str, df: pd.DataFrame) -> None:
        df = df.copy()
        for c in df.columns:
            if str(df[c].dtype) in ("boolean", "bool"):
                df[c] = df[c].astype("Int64")
        for c in df.columns:  # DuckDB types an all-NULL text column (or any column of a 0-row frame) as INTEGER
            if df[c].dtype == object and (df.empty or df[c].isna().all()):
                df[c] = df[c].astype("string")
        if self.engine == "duckdb":
            self.con.register("_incoming", df)
            self.con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM _incoming")
            self.con.unregister("_incoming")
        else:
            for c in df.columns:
                if str(df[c].dtype) == "Int64":
                    df[c] = df[c].astype(object).where(df[c].notna(), None)
            df.to_sql(name, self.con, index=False, if_exists="replace")
            self.con.commit()

    def execute(self, sql: str) -> None:
        if self.engine == "duckdb":
            self.con.execute(sql)
        else:
            self.con.executescript(sql)
            self.con.commit()

    def run_sql_files(self, folder: Path) -> list[str]:
        ran = []
        files = sorted(Path(folder).glob("*.sql"))
        if not files:  # a missing folder used to be skipped silently, leaving a warehouse without its fact tables
            raise FileNotFoundError(f"no SQL files in {folder}: the warehouse cannot be built without them")
        for f in files:
            self.execute(f.read_text(encoding="utf-8"))
            ran.append(f.name)
        return ran

    # ---- reads
    def query(self, sql: str) -> pd.DataFrame:
        if self.engine == "duckdb":
            return self.con.execute(sql).df()
        return pd.read_sql_query(sql, self.con)

    def scalar(self, sql: str):
        return self.query(sql).iloc[0, 0]

    def tables(self) -> list[str]:
        if self.engine == "duckdb":
            return sorted(
                self.query("SELECT table_name FROM information_schema.tables WHERE table_schema='main'")["table_name"]
            )
        return sorted(self.query("SELECT name FROM sqlite_master WHERE type IN ('table','view')")["name"])

    def close(self) -> None:
        self.con.close()

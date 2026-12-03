"""Typed-as-text loader: every column is read as a string so that nothing is silently coerced or lost.

Typing is the cleaner's job (and every conversion is audited). Empty fields become ``None``.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..contracts import load_contracts


def load_table(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""], encoding="utf-8")
    return df.astype(object).where(df.notna(), None)


def load_run(run_dir: Path, contracts: dict | None = None) -> dict[str, pd.DataFrame]:
    c = contracts or load_contracts()
    run_dir = Path(run_dir)
    tables = {}
    for table, spec in c["tables"].items():
        df = load_table(run_dir / f"{table}.csv")
        missing = [f for f in spec["fields"] if f not in df.columns]
        if missing:
            raise ValueError(f"{table}: source file lacks contract columns {missing}")
        tables[table] = df[list(spec["fields"])]
    return tables

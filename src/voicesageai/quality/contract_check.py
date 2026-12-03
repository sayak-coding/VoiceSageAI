"""Contract conformance checks: the core of the data-quality gate.

check_table() returns one row per violated rule per cell/row so every rejection is explainable.
Strict formats are intentional: a 'dd/mm/yyyy' date violates the canonical ISO contract.
"""

from __future__ import annotations

import pandas as pd

from ..contracts import allowed_values, load_contracts

DATE_FMT, DATETIME_FMT = "%Y-%m-%d", "%Y-%m-%d %H:%M:%S"
_TRUE, _FALSE = {"true", "1"}, {"false", "0"}


def _bad_type(s: pd.Series, typ: str) -> pd.Series:
    """Boolean mask of non-null values that cannot be read as the declared type."""
    present = s.notna() & (s.astype(str).str.strip() != "")
    if typ in ("int", "float"):
        num = pd.to_numeric(s, errors="coerce")
        bad = num.isna()
        if typ == "int":
            bad |= num.notna() & (num != num.round())
        return present & bad
    if typ == "bool":
        v = s.astype(str).str.strip().str.lower()
        return present & ~v.isin(_TRUE | _FALSE)
    if typ in ("date", "datetime"):
        fmt = DATE_FMT if typ == "date" else DATETIME_FMT
        return present & pd.to_datetime(s.astype(str), format=fmt, errors="coerce").isna()
    return pd.Series(False, index=s.index)


def _key(df: pd.DataFrame, pk: list[str]) -> pd.Series:
    return df[pk].astype(str).agg("|".join, axis=1) if len(df) else pd.Series(dtype=str)


def check_table(
    df: pd.DataFrame, table: str, contracts: dict | None = None, tables: dict | None = None
) -> pd.DataFrame:
    c = contracts or load_contracts()
    spec = c["tables"][table]
    fields = spec["fields"]
    keys = _key(df, spec["primary_key"]) if all(k in df.columns for k in spec["primary_key"]) else None
    out = []

    def add(mask: pd.Series, column: str, rule: str):
        idx = mask[mask].index
        if len(idx):
            out.append(
                pd.DataFrame(
                    {
                        "table": table,
                        "row": idx,
                        "key": keys.loc[idx].values if keys is not None else "",
                        "column": column,
                        "rule": rule,
                        "value": df.loc[idx, column].astype(str).values if column in df.columns else "",
                    }
                )
            )

    for col, s in fields.items():
        if col not in df.columns:
            out.append(
                pd.DataFrame(
                    {
                        "table": [table],
                        "row": [-1],
                        "key": [""],
                        "column": [col],
                        "rule": ["missing_column"],
                        "value": [""],
                    }
                )
            )
            continue
        ser = df[col]
        blank = ser.isna() | (ser.astype(str).str.strip() == "")
        if not s["nullable"]:
            add(blank, col, "null_not_allowed")
        bad = _bad_type(ser, s["type"])
        add(bad, col, f"invalid_{s['type']}")
        ok = ~blank & ~bad
        allowed = allowed_values(s, c)
        if allowed is not None:
            add(ok & ~ser.astype(str).isin([str(a) for a in allowed]), col, "not_in_allowed_values")
        if s["type"] in ("int", "float") and ("min" in s or "max" in s):
            num = pd.to_numeric(ser, errors="coerce")
            if "min" in s:
                add(ok & (num < s["min"]), col, "below_min")
            if "max" in s:
                add(ok & (num > s["max"]), col, "above_max")
    if keys is not None:
        add(keys.duplicated(keep="first"), spec["primary_key"][0], "duplicate_primary_key")
    if tables is not None:
        for fk in spec.get("foreign_keys", []):
            ref_t, ref_f = fk["references"].split(".")
            if fk["field"] in df.columns and ref_t in tables:
                valid = set(tables[ref_t][ref_f].astype(str))
                v = df[fk["field"]]
                add(v.notna() & ~v.astype(str).isin(valid), fk["field"], "orphan_foreign_key")
    cols = ["table", "row", "key", "column", "rule", "value"]
    return pd.concat(out, ignore_index=True)[cols] if out else pd.DataFrame(columns=cols)


def check_all(tables: dict, contracts: dict | None = None) -> pd.DataFrame:
    c = contracts or load_contracts()
    parts = [check_table(tables[t], t, c, tables) for t in c["tables"] if t in tables]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def pass_rate(tables: dict, violations: pd.DataFrame) -> dict:
    """Share of rows per table with zero violations."""
    res = {}
    for t, df in tables.items():
        bad = (
            violations[(violations["table"] == t) & (violations["row"] >= 0)]["row"].nunique() if len(violations) else 0
        )
        res[t] = round(1 - bad / max(1, len(df)), 4)
    return res

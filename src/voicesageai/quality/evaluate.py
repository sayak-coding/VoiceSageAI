"""Scores the cleaning engine against the generator's injected-defect answer key.

The answer key (data/ground_truth/injected_defects.csv) is used ONLY here and in tests, never by the cleaner.
Definitions
  effective defect : an injected defect that actually changed the value (the injector logs no-ops such as
                     '&' -> '&amp;' on a text without '&'; those are excluded) and, for PII, whose text survived.
  recall           : share of effective defects for which the engine logged a matching rule on the same row.
  accuracy         : for repairs that claim to restore the value, share that equal the original value.
  false positive   : an engine action (excluding cascades) on a row that carries no injected defect at all.
"""

from __future__ import annotations

import pandas as pd

from . import text as T

# Defect types the engine may legitimately report under another name of the same family.
FAMILY = {
    "category_format": {"category_format", "invalid_category"},
    "invalid_category": {"category_format", "invalid_category"},
    "range_violation": {"range_violation"},
    # an impossible calendar date (e.g. 2026-02-29, from shifting a leap day) is a future date the parser cannot read
    "future_date": {"future_date", "invalid_date"},
    # a copy of a row whose text was blank is rejected as empty, which has the same outcome
    "near_duplicate": {"near_duplicate", "empty_text"},
}
REPAIR_CLAIMED = {"category_format", "date_format", "whitespace", "html_entities", "mojibake", "id_format"}


def _row_keys(df: pd.DataFrame, pk: list[str]) -> pd.Series:
    return df[pk].astype(str).agg("|".join, axis=1)


def _same(a, b, minute: bool = False) -> bool:
    if (a is None or (isinstance(a, float) and pd.isna(a))) and (b is None or (isinstance(b, float) and pd.isna(b))):
        return True
    sa, sb = str(a), str(b)
    if minute:
        return sa[:16] == sb[:16]
    if sa == sb:
        return True
    try:
        return abs(float(sa) - float(sb)) < 1e-6
    except ValueError:
        return False


def evaluate(result, raw: dict, defects: pd.DataFrame, contracts: dict) -> dict:
    d = defects.copy()
    for col in ("original_value", "injected_value"):
        d[col] = d[col].astype(object).where(d[col].notna(), None)
    changed = d["original_value"].astype(str) != d["injected_value"].astype(str)
    structural = d["defect_type"].isin(["duplicate_row", "near_duplicate", "spam_review", "inconsistent_timestamps"])
    d = d[changed | structural].copy()

    # The injector logs a row's key at injection time; if a later defect re-keyed the row (e.g. product_id -> P9999 on
    # an order line that already had a bad quantity) the logged key no longer exists in the feed. Such entries cannot
    # be matched by key and are excluded (they are still caught under the row's new key).
    raw_keys = {t: set(_row_keys(raw[t], contracts["tables"][t]["primary_key"])) if len(raw[t]) else set() for t in raw}
    d = d[[k in raw_keys[t] or k == "*" for t, k in zip(d["table"], d["row_key"], strict=True)]].copy()

    # PII is only checkable where the contact detail survived other defects (e.g. empty_text wipes it).
    fb_raw = raw["feedback"].set_index("feedback_id")["feedback_text"]
    tk_raw = raw["support_tickets"].set_index("ticket_id")["ticket_text"]

    def pii_survived(r):
        src = fb_raw if r["table"] == "feedback" else tk_raw
        v = src.get(r["row_key"])
        return isinstance(v, str) and T.has_pii(v)

    is_pii = d["defect_type"].str.startswith("pii_")
    d = d[~is_pii | d[is_pii].apply(pii_survived, axis=1).reindex(d.index, fill_value=True)]

    audit = result.audit
    seen = set(zip(audit["table"], audit["row_key"], audit["rule"], strict=True))
    d["detected"] = [
        any((t, k, rule) in seen for rule in FAMILY.get(dt, {dt}))
        for t, k, dt in zip(d["table"], d["row_key"], d["defect_type"], strict=True)
    ]

    # ---- repair accuracy
    pk = {t: contracts["tables"][t]["primary_key"] for t in contracts["tables"]}
    lookup = {t: result.tables[t].set_index(_row_keys(result.tables[t], pk[t])) for t in result.tables}
    acc_rows = []
    for r in d[d["defect_type"].isin(REPAIR_CLAIMED) & d["detected"]].itertuples():
        frame = lookup[r.table]
        if r.row_key not in frame.index or r.column not in frame.columns:
            continue
        got = frame.at[r.row_key, r.column] if not frame.index.duplicated().any() else frame.loc[r.row_key, r.column]
        if isinstance(got, pd.Series):
            got = got.iloc[0]
        want = r.original_value
        if r.table in ("feedback", "support_tickets") and r.column.endswith("_text"):
            want = T.mask_pii(str(want))[0] if want is not None else want
        minute = (
            r.defect_type == "date_format" and contracts["tables"][r.table]["fields"][r.column]["type"] == "datetime"
        )
        acc_rows.append((r.defect_type, _same(got, want, minute)))
    accuracy = (
        pd.DataFrame(acc_rows, columns=["defect_type", "correct"])
        .groupby("defect_type")["correct"]
        .agg(["mean", "size"])
        if acc_rows
        else pd.DataFrame(columns=["mean", "size"])
    )

    # swapped timestamps: post-condition
    t = result.tables["support_tickets"]
    swap_ok = float(
        (pd.to_datetime(t["resolved_ts"]) >= pd.to_datetime(t["created_ts"]))
        .where(t["resolved_ts"].notna(), True)
        .mean()
    )

    table = (
        d.groupby("defect_type")["detected"]
        .agg(effective="size", detected="sum")
        .assign(recall=lambda x: (x["detected"] / x["effective"]).round(4))
    ).join(accuracy.rename(columns={"mean": "repair_accuracy", "size": "repairs_checked"}))
    table["repairs_checked"] = table["repairs_checked"].astype("Int64")

    # ---- false positives: engine actions on rows with no injected defect of any kind
    defective = set(zip(defects["table"], defects["row_key"], strict=True))
    acts = audit[(audit["rule"] != "cascade_parent_quarantined") & (audit["action"] != "masked")]
    fp_mask = [(a, b) not in defective for a, b in zip(acts["table"], acts["row_key"], strict=True)]
    fps = acts[fp_mask]
    fp_summary = fps.groupby(["table", "rule", "action"]).size().rename("count").reset_index()

    # ---- PII leakage in clean output
    leaks = 0
    for tbl, col in (("feedback", "feedback_text"), ("support_tickets", "ticket_text")):
        leaks += int(result.tables[tbl][col].dropna().map(T.has_pii).sum())

    return {
        "table": table.reset_index(),
        "false_positives": fp_summary,
        "false_positive_rows": int(len(fps)),
        "pii_leaks": leaks,
        "timestamp_order_ok": swap_ok,
        "micro_recall": round(float(d["detected"].mean()), 4),
        "effective_defects": int(len(d)),
        "_detail": d,
        "_fps": fps,
    }

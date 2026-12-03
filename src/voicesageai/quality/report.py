"""Renders the data-quality report (Markdown) for one pipeline run."""

from __future__ import annotations

import pandas as pd


def _md(df: pd.DataFrame, floatfmt: str = "{:.4f}") -> str:
    if df is None or not len(df):
        return "_none_\n"
    cols = list(df.columns)
    head = "| " + " | ".join(cols) + " |\n|" + "|".join("---" for _ in cols) + "|\n"
    rows = []
    for _, r in df.iterrows():
        cells = []
        for col, v in zip(cols, r, strict=True):
            if isinstance(v, float):
                if pd.isna(v):
                    cells.append("")
                elif col in ("recall", "repair_accuracy"):
                    cells.append(f"{v:.4f}")
                else:
                    cells.append(f"{v:,.2f}".rstrip("0").rstrip("."))
            else:
                cells.append(str(v))
        rows.append("| " + " | ".join(cells) + " |")
    return head + "\n".join(rows) + "\n"


def render(summary: dict, result, evaluation: dict | None, wh_tests: pd.DataFrame | None) -> str:
    out = [f"# Data-Quality Report: run `{summary['run_id']}`", ""]
    out += [f"_Engine: {summary.get('engine', '-')} | landed: {summary.get('landed_at_utc', '-')}_", ""]
    out += ["## 1. Row reconciliation (nothing is dropped silently)", "", _md(result.reconciliation()), ""]
    out += ["## 2. Contract pass rate (rows with zero violations)", "", _md(pd.DataFrame(summary["pass_rates"])), ""]
    parts = [d.assign(table=t) for t, d in result.quarantine.items() if len(d)]
    qs = (
        pd.concat(parts, ignore_index=True).groupby(["table", "dq_rule"]).size().rename("rows").reset_index()
        if parts
        else pd.DataFrame()
    )
    out += ["## 3. Quarantined rows by reason", "", _md(qs), ""]
    a = result.audit
    rs = a.groupby(["rule", "action"]).size().rename("events").reset_index() if len(a) else pd.DataFrame()
    out += ["## 4. Audit trail: every repair, null-out, mask and rejection", "", _md(rs), ""]
    if evaluation is not None:
        out += ["## 5. Scored against the injected-defect answer key", ""]
        out += [
            f"- Effective injected defects: **{evaluation['effective_defects']:,}**",
            f"- Micro recall: **{evaluation['micro_recall']:.2%}**",
            f"- False-positive rows (actions on rows with no injected defect): **{evaluation['false_positive_rows']}**",
            f"- Personal data left in clean free text: **{evaluation['pii_leaks']}**",
            f"- Tickets with resolved before created after cleaning: **{1 - evaluation['timestamp_order_ok']:.2%}**",
            "",
            _md(evaluation["table"]),
        ]
        if len(evaluation["false_positives"]):
            out += ["False positives by rule:", "", _md(evaluation["false_positives"]), ""]
    if wh_tests is not None:
        ok = int(wh_tests["passed"].sum())
        out += [f"## 6. Warehouse data tests: {ok}/{len(wh_tests)} passed", ""]
        bad = wh_tests[~wh_tests["passed"]]
        out += [_md(bad) if len(bad) else "All tests passed.", ""]
        out += ["Warehouse row counts:", "", _md(pd.DataFrame(summary["warehouse_rows"]))]
    return "\n".join(out)

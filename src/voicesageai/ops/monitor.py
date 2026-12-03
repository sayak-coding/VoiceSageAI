"""Data-freshness, data-quality and model-drift monitoring for each pipeline run.

Every check returns one row: check, status (OK / INFO / WARN / ALERT), value, threshold, detail. The run's overall status is the
worst row. Metrics are appended to a history file so the next run can compare with this one.

Drift is measured on the model's INPUTS and BEHAVIOUR (language mix, text length, share of unseen words, prediction
confidence), not only on its outputs: a jump in the theme mix can be a real new problem (that is what alerts are for), whereas a
jump in unseen words or low-confidence predictions says the model itself is going stale.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from ..contracts import contract_path

ORDER = {"OK": 0, "INFO": 1, "WARN": 2, "ALERT": 3}


def load_config(path: str | Path | None = None) -> dict:
    p = Path(path) if path else contract_path("monitoring.yaml")
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def psi(reference: pd.Series, recent: pd.Series, eps: float = 1e-4) -> float:
    """Population stability index between two categorical samples. 0 = identical; > 0.25 is a large shift."""
    cats = sorted(set(reference.unique()) | set(recent.unique()))
    a = reference.value_counts(normalize=True).reindex(cats).fillna(0).clip(lower=eps)
    b = recent.value_counts(normalize=True).reindex(cats).fillna(0).clip(lower=eps)
    return float(((b - a) * np.log(b / a)).sum())


def _row(check, status, value, threshold, detail):
    return {"check": check, "status": status, "value": value, "threshold": threshold, "detail": detail}


def _band(v, warn, alert):
    return "ALERT" if v >= alert else "WARN" if v >= warn else "OK"


def worst(rows) -> str:
    return max((r["status"] for r in rows), key=lambda s: ORDER[s], default="OK")


# ---------------------------------------------------------------------------------------------------- checks
def check_freshness(max_dates: dict, cfg: dict, now: datetime | None = None) -> list[dict]:
    f, rows = cfg["freshness"], []
    ds = {k: pd.Timestamp(v) for k, v in max_dates.items() if v is not None}
    if len(ds) > 1:
        lag = (max(ds.values()) - min(ds.values())).days
        lagging = min(ds, key=ds.get)
        rows.append(_row("source sync lag (days)", "OK" if lag <= f["max_source_lag_days"] else "ALERT", lag, f["max_source_lag_days"],
                         f"newest {', '.join(f'{k} {v.date()}' for k, v in ds.items())}; behind: {lagging}"))  # fmt: skip
    newest = max(ds.values()) if ds else None
    if newest is not None:
        age = ((now or datetime.now(timezone.utc)).replace(tzinfo=None) - newest.to_pydatetime()).days
        if f["check_wall_clock"]:
            rows.append(
                _row(
                    "data age (days)",
                    "OK" if age <= f["max_age_days"] else "ALERT",
                    age,
                    f["max_age_days"],
                    f"newest record {newest.date()}",
                )
            )
        else:
            rows.append(
                _row(
                    "data age (days)",
                    "INFO",
                    age,
                    "not enforced",
                    f"newest record {newest.date()}; wall-clock check is off for historic data",
                )
            )
    return rows


def check_volume(rows_now: dict, previous: dict | None, weekly: pd.Series, cfg: dict) -> list[dict]:
    v, out = cfg["volume"], []
    if previous:
        for t, n in rows_now.items():
            p = previous.get(t)
            if not p:
                continue
            chg = abs(n - p) / p * 100
            out.append(
                _row(
                    f"rows {t} vs previous run (%)",
                    _band(chg, v["warn_pct"], v["alert_pct"]),
                    round(chg, 1),
                    f"{v['warn_pct']}/{v['alert_pct']}",
                    f"{p:,} to {n:,}",
                )
            )
    else:
        out.append(_row("rows vs previous run", "INFO", None, None, "first run: no baseline yet"))
    if len(weekly) >= 14:
        last, base = weekly.iloc[-2], weekly.iloc[-14:-2].median()  # -1 is the (possibly partial) current week
        chg = abs(last - base) / base * 100 if base else 0.0
        out.append(
            _row(
                "weekly feedback volume vs 12-week median (%)",
                "WARN" if chg >= v["weekly_warn_pct"] else "OK",
                round(chg, 1),
                v["weekly_warn_pct"],
                f"last full week {int(last)} vs median {base:.0f}",
            )
        )
    return out


def check_quality(input_rows: dict, quarantined: dict, previous: dict | None, cfg: dict) -> list[dict]:
    q, out = cfg["quality"], []
    for t, n in input_rows.items():
        rate = quarantined.get(t, 0) / n * 100 if n else 0.0
        status = _band(rate, q["quarantine_warn_pct"], q["quarantine_alert_pct"])
        detail = f"{quarantined.get(t, 0):,} of {n:,} rejected"
        if previous and t in previous:
            d = rate - previous[t]
            detail += f"; {d:+.1f} pts vs previous run"
            if d >= q["delta_warn_pts"] and status == "OK":
                status = "WARN"
        out.append(
            _row(
                f"quarantine rate {t} (%)",
                status,
                round(rate, 2),
                f"{q['quarantine_warn_pct']}/{q['quarantine_alert_pct']}",
                detail,
            )
        )
    return out


def _words(texts: pd.Series, vocab: set) -> float:
    from ..nlp.preprocess import normalize

    toks = [w for t in texts for w in normalize(t).split()]
    return float(np.mean([w not in vocab for w in toks])) * 100 if toks else 0.0


def check_drift(frame: pd.DataFrame, vocab: set | None, challenge_acc: float | None, cfg: dict) -> list[dict]:
    d, m, out = cfg["drift"], cfg["model"], []
    end = frame["date"].max()
    cut = end - pd.Timedelta(days=d["window_days"])
    ref, rec = frame[frame["date"] <= cut], frame[frame["date"] > cut]
    if len(ref) < d["min_rows"] or len(rec) < d["min_rows"]:
        return [
            _row(
                "drift checks",
                "INFO",
                None,
                None,
                f"skipped: need {d['min_rows']} rows in both windows (have {len(ref)} and {len(rec)})",
            )
        ]
    for name, col in (("language mix PSI", "language_detected"), ("sentiment mix PSI", "sentiment")):
        v = psi(ref[col], rec[col])
        out.append(
            _row(
                name,
                _band(v, d["psi_warn"], d["psi_alert"]),
                round(v, 3),
                f"{d['psi_warn']}/{d['psi_alert']}",
                f"last {d['window_days']} days vs earlier",
            )
        )
    v = psi(ref["theme"], rec["theme"])
    out.append(_row("theme mix PSI (a real shift, not necessarily a model fault)", "INFO" if v < d["psi_warn"] else "WARN", round(v, 3), f"{d['psi_warn']}", "see surge alerts for which theme moved"))  # fmt: skip
    lc = m["low_conf_cut"]
    lr, lc_rec = (ref["sentiment_conf"] < lc).mean() * 100, (rec["sentiment_conf"] < lc).mean() * 100
    out.append(_row("low-confidence share rise (pts)", "WARN" if lc_rec - lr >= m["low_conf_warn_increase_pts"] else "OK", round(lc_rec - lr, 2), m["low_conf_warn_increase_pts"], f"{lr:.1f}% earlier, {lc_rec:.1f}% recent"))  # fmt: skip
    tl = rec["feedback_text"].str.len().median() / max(ref["feedback_text"].str.len().median(), 1)
    out.append(
        _row(
            "median text length ratio",
            "WARN" if abs(np.log(tl)) > np.log(1.5) else "OK",
            round(float(tl), 2),
            "within 1.5x",
            "recent vs earlier",
        )
    )
    if vocab:
        orr, orc = (
            _words(ref["feedback_text"].sample(min(len(ref), 2000), random_state=0), vocab),
            _words(rec["feedback_text"].sample(min(len(rec), 2000), random_state=0), vocab),
        )
        out.append(_row("unseen-word share rise (pts)", "WARN" if orc - orr >= m["oov_warn_increase_pts"] else "OK", round(orc - orr, 2), m["oov_warn_increase_pts"], f"{orr:.1f}% earlier, {orc:.1f}% recent"))  # fmt: skip
    if challenge_acc is not None:
        out.append(_row("challenge-set sentiment accuracy", "ALERT" if challenge_acc < m["challenge_min_accuracy"] else "OK", challenge_acc, f">= {m['challenge_min_accuracy']}", "independent hand-written regression test"))  # fmt: skip
    return out


# ---------------------------------------------------------------------------------------------------- orchestration
def read_history(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def assess(run_id: str, summary: dict, frame: pd.DataFrame | None, max_dates: dict, vocab: set | None, history_path: Path,
           cfg: dict | None = None, now: datetime | None = None) -> dict:  # fmt: skip
    cfg = cfg or load_config()
    hist = read_history(history_path)
    prev = hist[-1] if hist else None
    rows = check_freshness(max_dates, cfg, now)
    weekly = pd.Series(dtype=float)
    if frame is not None and len(frame):
        weekly = frame.groupby("week_start").size().sort_index()
    rows += check_volume(summary["clean_rows"], prev["clean_rows"] if prev else None, weekly, cfg)
    qr = {t: summary["quarantined_rows"].get(t, 0) / n * 100 if n else 0.0 for t, n in summary["input_rows"].items()}
    rows += check_quality(
        summary["input_rows"], summary["quarantined_rows"], prev["quarantine_rate"] if prev else None, cfg
    )
    nlp = summary.get("nlp")
    chal = nlp.get("challenge_sentiment_accuracy") if isinstance(nlp, dict) else None
    if frame is not None and len(frame):
        rows += check_drift(frame, vocab, chal, cfg)
    rows.append(_row("warehouse data tests", "OK" if summary["warehouse_tests_passed"] == summary["warehouse_tests_total"] else "ALERT",
                     f"{summary['warehouse_tests_passed']}/{summary['warehouse_tests_total']}", "all pass", ""))  # fmt: skip
    status = worst(rows)
    status = "OK" if status == "INFO" else status
    rec = {"run_id": run_id, "at_utc": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"), "status": status,
           "clean_rows": summary["clean_rows"], "quarantine_rate": qr, "checks": rows}  # fmt: skip
    history_path.parent.mkdir(parents=True, exist_ok=True)
    with history_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps({k: rec[k] for k in ("run_id", "at_utc", "status", "clean_rows", "quarantine_rate")}) + "\n")
    return rec


def render(rec: dict) -> str:
    from ..quality.report import _md

    df = pd.DataFrame(rec["checks"])
    df["value"] = df["value"].astype(str)
    df["threshold"] = df["threshold"].astype(str)
    out = [f"# Monitoring report: run {rec['run_id']}", "", f"Overall status: **{rec['status']}** ({rec['at_utc']})", "",
           "OK means within thresholds; INFO is context; WARN means look at it this week; ALERT means act before trusting the numbers.", "",
           _md(df), "", "Thresholds live in `contracts/monitoring.yaml`.", ""]  # fmt: skip
    return "\n".join(out)

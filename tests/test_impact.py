"""Did the fix work? Before/after comparison, fix windows from issue history, and the dated status change."""

import sqlite3
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from voicesageai.api.issues import IssueStore
from voicesageai.decision import impact

MON = date(2025, 1, 6)  # a Monday


def weekly(rate_by_week, other_by_week=None, reviews=200, seed=1):
    """Synthetic weekly counts: `rate_by_week[i]` is the chance a review mentions the theme in week i."""
    rng = np.random.default_rng(seed)
    rows = []
    for i, rt in enumerate(rate_by_week):
        w = MON + timedelta(weeks=i)
        rows.append({"week_start": w, "theme": "late", "k": int(rng.binomial(reviews, rt))})
        ro = (other_by_week or [0.1] * len(rate_by_week))[i]
        rows.append({"week_start": w, "theme": "other", "k": int(rng.binomial(reviews, ro))})
    wk = pd.DataFrame(rows)
    return wk, wk.groupby("week_start")["k"].sum().rename("tot").pipe(lambda s: s * 0 + reviews)


def verdict(rates, fix_week, end_week=None, **kw):
    wk, tot = weekly(rates, **kw)
    data_end = MON + timedelta(weeks=len(rates)) - timedelta(days=1)
    start = MON + timedelta(weeks=fix_week)
    end = MON + timedelta(weeks=end_week) if end_week else None
    return impact.assess(wk, tot, "late", ["other"], start, end, data_end)


def test_a_clear_drop_is_improved_and_a_flat_series_is_not():
    r = verdict([0.12] * 10 + [0.04] * 8, 10)
    assert r["verdict"] == "improved" and r["ratio"] < 0.6 and r["ci_high"] < 1 and r["p_value"] < 0.05
    assert impact.sentence(r, "Late delivery").startswith("Late delivery: mentions fell")
    assert verdict([0.08] * 18, 10)["verdict"] == "no_clear_change"


def test_a_rise_is_reported_as_worse():
    assert verdict([0.04] * 10 + [0.12] * 8, 10)["verdict"] == "worse"


def test_it_waits_for_enough_weeks_and_enough_mentions():
    assert verdict([0.12] * 10 + [0.03] * 2, 10)["verdict"] == "too_early"  # only 2 complete weeks after
    assert verdict([0.002] * 10 + [0.0] * 8, 10)["verdict"] == "too_few"  # almost nothing to compare


def test_rollout_weeks_are_left_out_of_both_windows():
    wk, tot = weekly([0.12] * 8 + [0.12] * 4 + [0.03] * 8)
    data_end = MON + timedelta(weeks=20) - timedelta(days=1)
    r = impact.assess(wk, tot, "late", ["other"], MON + timedelta(weeks=8), MON + timedelta(weeks=12), data_end)
    assert r["weeks_before"] == 8 and r["weeks_after"] == 8 and r["verdict"] == "improved"


def test_a_general_shift_is_flagged_as_confounded():
    rates = [0.12] * 10 + [0.06] * 8
    others = [0.20] * 10 + [0.10] * 8  # everything else halves too
    r = verdict(rates, 10, other_by_week=others)
    assert r["verdict"] == "improved" and r["confounded"]
    assert "general shift" in impact.sentence(r, "Late delivery")
    assert not verdict(rates, 10)["confounded"]


def test_the_newest_incomplete_week_is_never_used():
    wk, tot = weekly([0.1] * 12)
    assert (
        len(impact.complete_weeks(wk, MON + timedelta(weeks=12) - timedelta(days=3))) == 11
    )  # last week is not complete


def hist(*events):
    return [{"new_status": s, "changed_at": f"{d}T10:00:00+00:00", "effective_date": e} for s, d, e in events]


def test_fix_window_comes_from_the_issue_history():
    h = hist(("in_process", "2026-03-10", None), ("resolved", "2026-04-20", None))
    assert impact.fix_window(h, "resolved") == (date(2026, 3, 10), date(2026, 4, 20))
    assert impact.fix_window(h[:1], "in_process") == (date(2026, 3, 10), None)
    # recorded late: the effective dates win
    h = hist(("in_process", "2026-06-01", "2026-03-01"), ("resolved", "2026-06-02", "2026-04-01"))
    assert impact.fix_window(h, "resolved") == (date(2026, 3, 1), date(2026, 4, 1))
    # resolved straight away: start = end
    assert impact.fix_window(hist(("resolved", "2026-05-05", None)), "resolved") == (date(2026, 5, 5), date(2026, 5, 5))
    # reopened and fixed again: only the latest cycle counts
    h = hist(
        ("in_process", "2026-01-01", None),
        ("resolved", "2026-02-01", None),
        ("in_process", "2026-05-01", None),
        ("resolved", "2026-06-01", None),
    )
    assert impact.fix_window(h, "resolved") == (date(2026, 5, 1), date(2026, 6, 1))
    assert impact.fix_window(h, "pending") is None


def test_status_change_takes_a_validated_effective_date_and_old_files_are_upgraded(tmp_path):
    old = tmp_path / "issues.db"
    con = sqlite3.connect(old)
    con.executescript("""
    CREATE TABLE issue_status (theme TEXT PRIMARY KEY, status TEXT NOT NULL, updated_by TEXT, updated_by_name TEXT, updated_at TEXT, note TEXT,
        resolved_by TEXT, resolved_by_name TEXT, resolved_at TEXT);
    CREATE TABLE issue_history (id INTEGER PRIMARY KEY AUTOINCREMENT, theme TEXT NOT NULL, department TEXT, old_status TEXT, new_status TEXT NOT NULL,
        changed_by TEXT NOT NULL, changed_by_name TEXT, changed_at TEXT NOT NULL, note TEXT);""")
    con.commit()
    con.close()
    st = IssueStore(old)  # an issues.db made before this feature
    st.set_status("delivery_delay", "in_process", "ada", "Ada", "Logistics", "", "2026-03-01")
    assert st.timeline("delivery_delay")[0]["effective_date"] == "2026-03-01"
    for bad in ("2999-01-01", "not-a-date", "1999-01-01"):
        with pytest.raises(ValueError):
            st.set_status("delivery_delay", "resolved", "ada", "Ada", "Logistics", "", bad)
    st.set_status("delivery_delay", "resolved", "ada", "Ada", "Logistics")
    assert [h["new_status"] for h in st.timeline("delivery_delay")] == ["in_process", "resolved"]

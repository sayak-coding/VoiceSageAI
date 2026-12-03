"""Date-range intelligence computed on demand.

The pipeline publishes priority, risk and recommendation tables for the whole history. The dashboard lets people look at any
window (30 days, 6 months, a year, any range), so the same numbers are recomputed here for the chosen window from the warehouse:

  * volume, mix, negative rate and momentum come from the window itself;
  * the retention gap (how much less likely a customer is to buy again after raising a theme) is the one measured on ALL history
    by the pipeline. It needs hundreds of orders with a known 90-day outcome, which a 30-day window cannot supply, so the window
    sets "how many people are affected now" and the history sets "what that costs per person";
  * revenue at risk = orders with the theme per month in the window x 12 x gap x average order value in the window, the same
    formula as the pipeline (which uses the last 6 months).
The full frame is loaded once per published run and cached; results are cached per window.
"""

from __future__ import annotations

import threading

import pandas as pd

from ..intelligence import recommend, risk
from ..intelligence.join import SQL as FRAME_SQL
from ..intelligence.run import negative_themes, taxonomy

MONTH_DAYS = 30.4375


def _ts(v) -> pd.Timestamp | None:
    return None if v is None else pd.Timestamp(v)


class Live:
    def __init__(self, db):
        self.db = db
        self._lock = threading.RLock()
        self._fp = None
        self._frame: pd.DataFrame | None = None
        self._gaps: pd.DataFrame | None = None
        self._alerts: pd.DataFrame | None = None
        self._cache: dict = {}
        self.tx = taxonomy()
        self.themes = negative_themes(self.tx)

    # ------------------------------------------------------------------ data
    def _load(self) -> None:
        self.db.refresh()
        fp = (str(self.db.warehouse), self.db.info.get("run_id"))
        with self._lock:
            if fp == self._fp and self._frame is not None:
                return
            d = pd.DataFrame(self.db.rows(FRAME_SQL))
            d["date"] = pd.to_datetime(d["date"])
            d["week_start"] = pd.to_datetime(d["week_start"])
            for c in ("sentiment_conf", "theme_conf", "order_revenue", "repeat_90d", "repeat_90d_eligible"):
                d[c] = pd.to_numeric(d[c], errors="coerce")
            self._frame = d
            self._gaps = pd.DataFrame(self.db.rows("SELECT * FROM revenue_at_risk")).set_index("theme")
            self._alerts = pd.DataFrame(self.db.rows("SELECT * FROM emerging_alerts"))
            self._cache, self._fp = {}, fp

    def frame(self) -> pd.DataFrame:
        self._load()
        return self._frame

    def bounds(self) -> tuple[pd.Timestamp, pd.Timestamp]:
        d = self.frame()
        return d["date"].min(), d["date"].max()

    def window(self, start=None, end=None, themes: list[str] | None = None) -> pd.DataFrame:
        d = self.frame()
        if start is not None:
            d = d[d["date"] >= _ts(start)]
        if end is not None:
            d = d[d["date"] <= _ts(end)]
        if themes is not None:
            d = d[d["theme"].isin(themes)]
        return d

    def alerts(self, start=None, end=None, themes: list[str] | None = None) -> pd.DataFrame:
        self._load()
        a = self._alerts
        if not len(a):
            return a
        when = pd.to_datetime(a["alert_date"])
        keep = pd.Series(True, index=a.index)
        if start is not None:
            keep &= when >= _ts(start)
        if end is not None:
            keep &= when <= _ts(end)
        if themes is not None:
            keep &= a["theme"].isin(themes)
        return a[keep]

    # ------------------------------------------------------------------ priorities / risk
    def compute(self, start=None, end=None) -> dict:
        """prio, risk and segment risk for all 17 complaint themes in the window [start, end]."""
        self._load()
        dmin, dmax = self.bounds()
        s, e = _ts(start) or dmin, _ts(end) or dmax
        key = (s, e)
        with self._lock:
            if key in self._cache:
                return self._cache[key]
        d = self.window(s, e)
        days = (e - s).days + 1
        months = max(days / MONTH_DAYS, 0.25)
        prev_start = s - (e - s) - pd.Timedelta(days=1)
        prev = self.window(prev_start, s - pd.Timedelta(days=1)) if prev_start >= dmin else d.iloc[0:0]
        risk_rows, seg_rows, prio_rows = [], [], []
        mode = risk.risk_mode()  # 'exposure' for datasets whose customers rarely buy twice (see intelligence/risk.py)
        for th in self.themes:
            spec, base = self.tx[th], self._gaps.loc[th]
            gap, lo, hi = float(base["gap"]), float(base["ci_low"]), float(base["ci_high"])
            t = d[(d["theme"] == th) & d["order_id"].notna()]
            monthly = len(t) / months
            aov = float(t["order_revenue"].mean()) if len(t) else 0.0

            def rar(g, monthly=monthly, aov=aov):
                return risk._rar(monthly, aov, g, mode)

            risk_rows.append({"theme": th, "label": spec["label"], "n_treated": int(base["n_treated"]), "n_reference": int(base["n_reference"]),
                              "treated_rate": base["treated_rate"], "reference_rate": base["reference_rate"],
                              "gap": gap, "ci_low": lo, "ci_high": hi, "orders_per_month": round(monthly, 1),
                              "avg_order_revenue": round(aov, 0), "rar_annual": rar(gap), "rar_low": rar(lo), "rar_high": rar(hi)})  # fmt: skip
            for seg, g in t.groupby("rfm_segment"):
                m, a = len(g) / months, float(g["order_revenue"].mean())
                seg_rows.append({"theme": th, "segment": seg, "orders_per_month": round(m, 1), "avg_order_revenue": round(a, 0),
                                 "rar_annual": risk._rar(m, a, gap, mode)})  # fmt: skip
            mentions = d[d["theme"] == th]
            neg_rate = float((mentions["sentiment"] == "negative").mean()) if len(mentions) else 0.0
            p_now = float((d["theme"] == th).mean()) if len(d) else 0.0
            p_prev = float((prev["theme"] == th).mean()) if len(prev) else 0.0
            prio_rows.append({"theme": th, "label": spec["label"], "issue_category": spec["issue_category"], "fixability": spec["fixability"],
                              "mentions": int(len(mentions)), "prevalence_90d": round(p_now * 100, 2),
                              "momentum": round(p_now / p_prev, 2) if p_prev > 0 else float("nan"),
                              "negative_rate": round(neg_rate, 3), "rar_annual": rar(gap),
                              "raw": rar(gap) * neg_rate * spec["fixability"] / 3})  # fmt: skip
        prio = pd.DataFrame(prio_rows)
        mx = prio["raw"].max() if len(prio) else 0
        prio["priority_score"] = (100 * prio["raw"] / mx).round(1) if mx and mx > 0 else 0.0
        prio = (
            prio.drop(columns="raw")
            .sort_values(["priority_score", "rar_annual"], ascending=False)
            .reset_index(drop=True)
        )
        prio.insert(0, "rank", range(1, len(prio) + 1))
        out = {"prio": prio, "risk": pd.DataFrame(risk_rows), "seg": pd.DataFrame(seg_rows, columns=["theme", "segment", "orders_per_month", "avg_order_revenue", "rar_annual"]), "months": months,
               "start": s, "end": e, "rows": int(len(d))}  # fmt: skip
        with self._lock:
            if len(self._cache) > 64:
                self._cache.clear()
            self._cache[key] = out
        return out

    def recommendations(self, start=None, end=None, themes: list[str] | None = None, top: int = 10) -> pd.DataFrame:
        c = self.compute(start, end)
        key = ("recs", c["start"], c["end"], None if themes is None else tuple(themes), top)
        with self._lock:
            if key in self._cache:
                return self._cache[key]
        d = self.window(c["start"], c["end"])
        prio = c["prio"] if themes is None else c["prio"][c["prio"]["theme"].isin(themes)]
        out = (
            pd.DataFrame()
            if not len(d) or not len(prio)
            else recommend.recommend(d, prio, c["risk"], self.alerts(c["start"], c["end"]), top=top)
        )
        with self._lock:
            self._cache[key] = out
        return out

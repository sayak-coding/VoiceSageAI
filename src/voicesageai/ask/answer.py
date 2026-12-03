"""Run a Plan for one user. Every answer says how the question was read, shows its numbers and names the tables they came from."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Callable

import pandas as pd

from .understand import Plan

LABELS = {
    "priority": "what to fix first", "risk": "revenue at risk", "alerts": "emerging alerts", "forecast": "forecast",
    "rootcause": "where it concentrates", "causal": "effect on repeat purchases", "whatif": "what if we fix it",
    "quotes": "customer quotes", "kpi": "KPI", "sentiment": "sentiment", "theme_share": "how often it is mentioned",
    "trend": "trend", "impact": "did the fix work", "theme_summary": "summary of one problem", "none": "not understood",
}  # fmt: skip


@dataclass
class Ctx:
    db: Any  # api.db.Db
    tx: dict  # theme taxonomy
    allowed: list[str] | None  # themes this user may see; None = all
    scopes: list[str]
    sym: str = "₹"
    risk_basis: str = "retention_gap"
    quote_index: Callable[[], Any] | None = None
    impact: Callable[[], list] | None = None
    unit_of: dict = field(default_factory=dict)

    def label(self, t: str) -> str:
        return self.tx.get(t, {}).get("label", t)

    def ok(self, t: str) -> bool:
        return self.allowed is None or t in self.allowed

    def have(self, *names: str) -> bool:
        return set(names) <= self.db.tables()


def money(v, sym="₹") -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "n/a"
    v = float(v)
    a = abs(v)
    if a >= 1e7:
        return f"{sym}{v / 1e7:.2f} crore"
    if a >= 1e5:
        return f"{sym}{v / 1e5:.1f} lakh"
    return f"{sym}{v:,.0f}"


def _x(ratio) -> str:
    return "far above normal (10x or more)" if ratio is not None and ratio >= 10 else f"{ratio:.1f}x its usual level"


def complete_months(ctx: Ctx) -> tuple[list[str], str | None]:
    """Months with a full feed, and the newest month if it is still in progress (well under the previous month's volume)."""
    rows = ctx.db.rows(
        "SELECT DISTINCT year_month, total FROM theme_monthly WHERE dimension='overall' AND suppressed=0 ORDER BY 1"
    )
    ms = [r["year_month"] for r in rows]
    if len(rows) > 1 and rows[-1]["total"] < 0.6 * rows[-2]["total"]:
        return ms[:-1], ms[-1]
    return ms, None


def _in(ctx: Ctx, col: str = "theme") -> tuple[str, list]:
    if ctx.allowed is None:
        return "", []
    return f" AND {col} IN ({','.join('?' * len(ctx.allowed))})", list(ctx.allowed) or [""]


def _res(plan: Plan, ctx: Ctx, text: str, table=None, source=(), caveats=(), understood: str | None = None) -> dict:
    bits = [LABELS.get(plan.intent, plan.intent)]
    if plan.theme and plan.intent not in ("priority", "alerts", "kpi", "sentiment"):
        bits.append(ctx.label(plan.theme))
    if plan.kpi and plan.intent == "kpi":
        bits.append(plan.kpi)
    bits += [f"{k} = {v}" for k, v in plan.filters.items()]
    if plan.months:
        bits.append(f"last {plan.months} month{'s' if plan.months > 1 else ''}")
    return {"intent": plan.intent, "understood": understood or " · ".join(bits), "answer": text, "table": table,
            "source": list(source), "caveats": list(caveats), "suggestions": plan.suggestions[:3]}  # fmt: skip


def _need_theme(plan: Plan, ctx: Ctx, what: str) -> dict | None:
    if plan.theme is None:
        names = ", ".join(ctx.label(t) for t in list(ctx.tx)[:4] if ctx.ok(t))
        return _res(plan, ctx, f"Which problem do you mean? For {what} please name one, for example: {names}.")
    if not ctx.ok(plan.theme):
        return _res(
            plan, ctx, f"{ctx.label(plan.theme)} belongs to another department, so it is not available to your account."
        )
    return None


def _basis_word(ctx: Ctx) -> str:
    return "of revenue exposed" if ctx.risk_basis == "exposure" else "of repeat-purchase revenue at risk"


def _missing(plan: Plan, ctx: Ctx, what: str) -> dict:
    return _res(
        plan,
        ctx,
        f"The {what} is not in this run yet. Refresh the data (Refresh button or the scheduler) and ask again.",
    )


# --------------------------------------------------------------------------- intents
def priority(plan: Plan, ctx: Ctx) -> dict:
    if not ctx.have("priority_scores"):
        return _missing(plan, ctx, "priority table")
    q, p = _in(ctx)
    rows = ctx.db.rows(
        f"SELECT rank, theme, label, rar_annual, momentum, priority_score FROM priority_scores WHERE 1=1{q} ORDER BY rank",
        p,
    )
    rows = [r for r in rows if r["priority_score"] is None or r["priority_score"] > 0]
    if not rows:
        return _res(plan, ctx, "No problem stands out right now.", source=["priority_scores"])
    if plan.theme and ctx.ok(plan.theme):
        r = next((x for x in rows if x["theme"] == plan.theme), None)
        if r:
            pos = rows.index(r) + 1
            return _res(plan, ctx, f"{r['label']} is priority {pos} of {len(rows)}, with {money(r['rar_annual'], ctx.sym)} a year {_basis_word(ctx)}.",
                        {"columns": ["Rank", "Problem", "Revenue a year", "Momentum"], "rows": [[pos, r["label"], money(r["rar_annual"], ctx.sym), None if r["momentum"] is None else round(r["momentum"], 2)]]},
                        ["priority_scores"])  # fmt: skip
    top = rows[: plan.n]
    lead = top[0]
    text = f"Fix {lead['label']} first: about {money(lead['rar_annual'], ctx.sym)} a year {_basis_word(ctx)}"
    if lead["momentum"] and lead["momentum"] > 1.15:
        text += f", and it is growing ({lead['momentum']:.2f}x the previous period)"
    text += "."
    if len(top) > 1:
        text += " Next: " + "; ".join(f"{r['label']} ({money(r['rar_annual'], ctx.sym)})" for r in top[1:]) + "."
    tab = {"columns": ["Rank", "Problem", "Revenue a year", "Momentum"], "rows": [[i + 1, r["label"], money(r["rar_annual"], ctx.sym), None if r["momentum"] is None else round(r["momentum"], 2)] for i, r in enumerate(top)]}  # fmt: skip
    return _res(
        plan,
        ctx,
        text,
        tab,
        ["priority_scores"],
        ["The ranking weighs revenue impact, growth, how common the problem is and how fixable it is."],
    )


def risk(plan: Plan, ctx: Ctx) -> dict:
    if not ctx.have("revenue_at_risk"):
        return _missing(plan, ctx, "revenue table")
    cav = ["This is the lost repeat-purchase revenue linked to the problem, with a confidence range." if ctx.risk_basis != "exposure"
           else "For this dataset this is revenue exposed (orders whose feedback voiced the problem), not a prediction of loss."]  # fmt: skip
    if plan.theme:
        bad = _need_theme(plan, ctx, "revenue at risk")
        if bad:
            return bad
        r = ctx.db.one(
            "SELECT rar_annual, rar_low, rar_high, orders_per_month FROM revenue_at_risk WHERE theme = ?", [plan.theme]
        )
        if not r:
            return _res(plan, ctx, f"No revenue figure for {ctx.label(plan.theme)}.", source=["revenue_at_risk"])
        return _res(plan, ctx, f"{ctx.label(plan.theme)} puts about {money(r['rar_annual'], ctx.sym)} a year {_basis_word(ctx)} (range {money(r['rar_low'], ctx.sym)} to {money(r['rar_high'], ctx.sym)}), across roughly {r['orders_per_month']:.0f} affected orders a month.",
                    None, ["revenue_at_risk"], cav)  # fmt: skip
    q, p = _in(ctx)
    rows = ctx.db.rows(f"SELECT theme, rar_annual FROM revenue_at_risk WHERE 1=1{q} ORDER BY rar_annual DESC", p)
    tot = sum(r["rar_annual"] or 0 for r in rows)
    tab = {
        "columns": ["Problem", "Revenue a year"],
        "rows": [[ctx.label(r["theme"]), money(r["rar_annual"], ctx.sym)] for r in rows[:5]],
    }
    return _res(plan, ctx, f"All problems together put about {money(tot, ctx.sym)} a year {_basis_word(ctx)}. The biggest is {ctx.label(rows[0]['theme'])}." if rows else "No revenue figures yet.", tab, ["revenue_at_risk"], cav)  # fmt: skip


def alerts(plan: Plan, ctx: Ctx) -> dict:
    if not ctx.have("emerging_alerts"):
        return _missing(plan, ctx, "alerts table")
    dmax = ctx.db.scalar("SELECT MAX(alert_date) FROM emerging_alerts")
    if not dmax:
        return _res(plan, ctx, "No alerts have been raised.", source=["emerging_alerts"])
    days = max(7, (plan.months or 1) * 30) if plan.months else 30
    since = (date.fromisoformat(str(dmax)[:10]) - timedelta(days=days)).isoformat()
    q, p = _in(ctx, "a.theme")
    sql = ("SELECT a.theme, COUNT(*) AS n, MAX(a.alert_date) AS last, MAX(a.ratio) AS ratio FROM emerging_alerts a "
           f"WHERE a.alert_date >= ?{q} " + ("AND a.theme = ? " if plan.theme else "") + "GROUP BY a.theme ORDER BY ratio DESC")  # fmt: skip
    params = [since] + p + ([plan.theme] if plan.theme else [])
    rows = ctx.db.rows(sql, params)
    if not rows:
        what = f" for {ctx.label(plan.theme)}" if plan.theme else ""
        return _res(
            plan,
            ctx,
            f"No surge alerts{what} in the last {days} days (data through {str(dmax)[:10]}).",
            source=["emerging_alerts"],
        )
    tab = {
        "columns": ["Problem", "Alerts", "Latest", "Peak vs normal"],
        "rows": [
            [ctx.label(r["theme"]), r["n"], str(r["last"])[:10], _x(r["ratio"]).replace(" its usual level", "")]
            for r in rows[:6]
        ],
    }
    return _res(plan, ctx, f"{len(rows)} problem{'s are' if len(rows) > 1 else ' is'} surging faster than normal in the last {days} days. The sharpest is {ctx.label(rows[0]['theme'])} ({_x(rows[0]['ratio'])}).",
                tab, ["emerging_alerts"], ["An alert means the count is unusually high for the time of year, not that the cause is known."])  # fmt: skip


def forecast(plan: Plan, ctx: Ctx) -> dict:
    if not ctx.have("theme_forecast"):
        return _missing(plan, ctx, "forecast table")
    cav = [
        "Forecasts cannot see a brand-new problem coming, and for noisy themes they are no better than assuming nothing changes."
    ]
    if plan.theme:
        bad = _need_theme(plan, ctx, "a forecast")
        if bad:
            return bad
        r = ctx.db.one("SELECT * FROM theme_forecast WHERE theme = ?", [plan.theme])
        if not r:
            return _res(
                plan,
                ctx,
                f"There is not enough weekly history to forecast {ctx.label(plan.theme)}.",
                source=["theme_forecast"],
            )
        verb = (
            "a surge is likely"
            if r["warning"]
            else {"rising": "it is trending up", "falling": "it is trending down"}.get(r["trend"], "it looks steady")
        )
        t = (f"{ctx.label(plan.theme)} averaged {r['recent_4w_avg']:.1f} mentions a week over the last 4 weeks and is expected to average "
             f"{r['forecast_next4_avg']:.1f} over the next 4 ({r['change_pct']:+.0f}%): {verb}.")  # fmt: skip
        if r["recent_4w_avg"] < 3:
            cav.append("Weekly volume is very small, so a percentage change here is mostly noise.")
        if r["skill"] is not None and r["skill"] <= 0:
            cav.append(
                "For this problem the model did not beat a naive guess in testing, so treat the number as a rough guide."
            )
        return _res(plan, ctx, t, None, ["theme_forecast"], cav)
    q, p = _in(ctx)
    rows = ctx.db.rows(
        f"SELECT theme, recent_4w_avg, forecast_next4_avg, change_pct, warning FROM theme_forecast WHERE 1=1{q} ORDER BY warning DESC, change_pct DESC",
        p,
    )
    warn = [r for r in rows if r["warning"]]
    tab = {
        "columns": ["Problem", "Last 4 weeks (per week)", "Next 4 weeks (per week)", "Change"],
        "rows": [
            [ctx.label(r["theme"]), r["recent_4w_avg"], r["forecast_next4_avg"], f"{r['change_pct']:+.0f}%"]
            for r in rows[:6]
        ],
    }
    t = (f"A surge looks likely for: {', '.join(ctx.label(r['theme']) for r in warn)}." if warn
         else "No surge is expected. " + (f"The fastest-growing problem is {ctx.label(rows[0]['theme'])} ({rows[0]['change_pct']:+.0f}%)." if rows else ""))  # fmt: skip
    return _res(plan, ctx, t, tab, ["theme_forecast"], cav)


def rootcause(plan: Plan, ctx: Ctx) -> dict:
    from ..decision.rootcause import sentence

    if not ctx.have("root_causes"):
        return _missing(plan, ctx, "root-cause table")
    cav = [
        "This shows where the problem is concentrated, which is where to look first. It does not prove who is at fault."
    ]
    if not plan.theme:
        q, p = _in(ctx)
        rows = ctx.db.rows(f"SELECT * FROM root_causes WHERE 1=1{q} ORDER BY excess DESC LIMIT 5", p)
        if not rows:
            return _res(plan, ctx, "No clear concentration was found for any problem.", source=["root_causes"])
        tab = {
            "columns": ["Problem", "Where", "Lift", "Extra complaints"],
            "rows": [[ctx.label(r["theme"]), r["segment"], f"{r['lift']:.1f}x", round(r["excess"])] for r in rows],
        }
        return _res(
            plan,
            ctx,
            f"The strongest concentration is {ctx.label(rows[0]['theme'])} in {rows[0]['segment']}. Name a problem to drill into it.",
            tab,
            ["root_causes"],
            cav,
        )
    bad = _need_theme(plan, ctx, "a root cause")
    if bad:
        return bad
    sql, p = "SELECT * FROM root_causes WHERE theme = ?", [plan.theme]
    if plan.dimension:
        sql, p = sql + " AND dimension LIKE ?", p + [f"%{plan.dimension}%"]
    rows = ctx.db.rows(sql + " ORDER BY excess DESC LIMIT 4", p)
    if not rows:
        extra = f" involving {plan.dimension}" if plan.dimension else ""
        return _res(
            plan,
            ctx,
            f"{ctx.label(plan.theme)} is spread evenly: no place{extra} stands out beyond chance.",
            source=["root_causes"],
            caveats=cav,
        )
    tab = {
        "columns": ["Where", "Share of this problem", "Lift", "Extra complaints"],
        "rows": [
            [
                f"{r['segment']} ({r['dimension']})",
                f"{r['share_of_theme'] * 100:.0f}%",
                f"{r['lift']:.1f}x",
                round(r["excess"]),
            ]
            for r in rows
        ],
    }
    return _res(
        plan,
        ctx,
        f"{ctx.label(plan.theme)} is most concentrated in {rows[0]['segment']} ({rows[0]['dimension']}): "
        + sentence(pd.Series(rows[0])).split(": ", 1)[1],
        tab,
        ["root_causes"],
        cav,
    )


def causal(plan: Plan, ctx: Ctx) -> dict:
    if not ctx.have("causal_effects"):
        return _missing(plan, ctx, "causal table")
    if ctx.risk_basis == "exposure":
        return _res(
            plan,
            ctx,
            "In this dataset almost nobody buys twice, so the effect of a problem on repeat purchases cannot be measured. Revenue exposed is shown instead.",
            source=["causal_effects"],
        )
    bad = _need_theme(plan, ctx, "its effect on repeat purchases")
    if bad:
        return bad
    r = ctx.db.one("SELECT * FROM causal_effects WHERE theme = ?", [plan.theme])
    if not r or r["effect"] is None:
        return _res(
            plan,
            ctx,
            f"Too few affected orders to measure the effect of {ctx.label(plan.theme)}.",
            source=["causal_effects"],
        )
    t = (f"Customers who hit {ctx.label(plan.theme)} are about {100 * r['effect']:.1f} percentage points less likely to buy again within 90 days than similar customers who did not "
         f"(range {100 * r['ci_low']:.1f} to {100 * r['ci_high']:.1f}).")  # fmt: skip
    cav = [
        "Customers were compared on region, channel, category, order size and past behaviour. A hidden factor could still explain part of the gap."
    ]
    if r["evalue"]:
        cav.append(
            f"Robustness {r['evalue']:.1f}: a hidden factor would need to be about that strong to erase the effect."
        )
    return _res(plan, ctx, t, None, ["causal_effects"], cav)


def whatif(plan: Plan, ctx: Ctx) -> dict:
    from ..decision import whatif as W

    bad = _need_theme(plan, ctx, "a what-if")
    if bad:
        return bad
    rk = ctx.db.one("SELECT orders_per_month, avg_order_revenue FROM revenue_at_risk WHERE theme = ?", [plan.theme])
    if not rk:
        return _missing(plan, ctx, "revenue table")
    ce = (
        ctx.db.one("SELECT effect, ci_low, ci_high FROM causal_effects WHERE theme = ?", [plan.theme])
        if ctx.have("causal_effects")
        else None
    )
    fix = plan.fix if plan.fix is not None else 0.5
    out = W.simulate((ce or {}).get("effect"), (ce or {}).get("ci_low"), (ce or {}).get("ci_high"), float(rk["orders_per_month"] or 0), 6,
                     float(rk["avg_order_revenue"] or 0), fix, 1.0, None, exposure_mode=ctx.risk_basis == "exposure")  # fmt: skip
    ra = out["recovered_annual"]
    t = (f"Fixing {fix * 100:.0f}% of {ctx.label(plan.theme)} orders would recover about {money(ra['mean'], ctx.sym)} a year "
         f"(likely range {money(ra['p10'], ctx.sym)} to {money(ra['p90'], ctx.sym)}).")  # fmt: skip
    cav = [
        "Assumes the fix removes the problem for that share of orders and the measured loss then disappears. Use the Decisions page to add a cost."
    ]
    return _res(plan, ctx, t, None, ["revenue_at_risk", "causal_effects"], cav)


def quotes(plan: Plan, ctx: Ctx) -> dict:
    if "text" not in ctx.scopes:
        return _res(
            plan, ctx, "Showing customer quotes needs the review-text permission, which your account does not have."
        )
    if plan.theme and not ctx.ok(plan.theme):
        return _need_theme(plan, ctx, "quotes")  # type: ignore[return-value]
    if ctx.quote_index is None:
        return _missing(plan, ctx, "review index")
    pol = ctx.tx.get(plan.theme, {}).get("polarity") if plan.theme else plan.polarity
    res = ctx.quote_index().find(plan.question if not plan.theme else None, theme=plan.theme, sentiment=pol if pol in ("positive", "negative") else None,
                                 region=plan.filters.get("region"), channel=plan.filters.get("channel"), category=plan.filters.get("category"),
                                 allowed_themes=ctx.allowed, k=3)  # fmt: skip
    qs = res["quotes"]
    if not qs:
        return _res(plan, ctx, "No matching reviews found.", source=["fact_feedback_nlp"])
    return _res(plan, ctx, f"{res['matched']:,} matching reviews. A few representative ones:",
                {"columns": ["Date", "Review"], "rows": [[q["date"], q["text"]] for q in qs]}, ["fact_feedback_nlp"],
                [f"Matched by {res['method']}. Personal data is already masked."])  # fmt: skip


def _fmt_kpi(v, unit) -> str:
    if v is None:
        return "n/a"
    return {
        "percent": f"{v:.1f}%",
        "stars": f"{v:.2f} stars",
        "hours": f"{v:.1f} hours",
        "points": f"{v:.0f} points",
        "INR": None,
    }.get(unit) or f"{v:,.1f}"


def kpi(plan: Plan, ctx: Ctx) -> dict:
    if "company" not in ctx.scopes:
        return _res(plan, ctx, "Company-wide KPIs are not available to your account.")
    dim, mem = "overall", "All"
    for d in ("region", "channel", "category"):
        if d in plan.filters:
            dim, mem = d, plan.filters[d]
            break
    metas = {m["kpi"]: m for m in ctx.db.rows("SELECT kpi, label, unit, good_direction FROM dim_kpi")}
    if not plan.kpi:
        rows = []
        for k, m in metas.items():
            v = ctx.db.one(
                "SELECT year_month, value FROM kpi_monthly WHERE kpi=? AND dimension='overall' AND member='All' AND suppressed=0 ORDER BY year_month DESC LIMIT 1",
                [k],
            )
            if v:
                rows.append(
                    [
                        m["label"],
                        v["year_month"],
                        money(v["value"], ctx.sym) if m["unit"] == "INR" else _fmt_kpi(v["value"], m["unit"]),
                    ]
                )
        return _res(
            plan,
            ctx,
            "Here are the latest values of every KPI. Name one for its trend.",
            {"columns": ["KPI", "Month", "Value"], "rows": rows},
            ["kpi_monthly"],
        )
    m = metas[plan.kpi]
    pts = ctx.db.rows(
        "SELECT year_month, value, n FROM kpi_monthly WHERE kpi=? AND dimension=? AND member=? AND suppressed=0 ORDER BY year_month DESC LIMIT 7",
        [plan.kpi, dim, mem],
    )
    if not pts:
        return _res(plan, ctx, f"No {m['label']} figure for {mem}.", source=["kpi_monthly"])

    def show(v):
        return money(v, ctx.sym) if m["unit"] == "INR" else _fmt_kpi(v, m["unit"])

    note = []
    _, partial = complete_months(ctx)
    if partial and pts[0]["year_month"] == partial and len(pts) > 1:
        note.append(f"{partial} is still in progress, so the latest full month is used.")
        pts = pts[1:]
    cur = pts[0]
    t = f"{m['label']}{'' if dim == 'overall' else ' for ' + mem} in {cur['year_month']} was {show(cur['value'])}"
    if len(pts) > 1:
        d = cur["value"] - pts[1]["value"]
        better = (d > 0) == (m["good_direction"] == "up")
        t += (
            f", {'up' if d > 0 else 'down'} from {show(pts[1]['value'])} in {pts[1]['year_month']} ({'better' if better else 'worse'})"
            if d
            else f", unchanged from {pts[1]['year_month']}"
        )
    t += "."
    tab = {"columns": ["Month", m["label"]], "rows": [[x["year_month"], show(x["value"])] for x in pts]}
    return _res(plan, ctx, t, tab, ["kpi_monthly"], note)


def sentiment(plan: Plan, ctx: Ctx) -> dict:
    if ctx.allowed is not None:
        return _res(
            plan,
            ctx,
            "Overall sentiment covers every department, so it is not shown for a department account. Ask about one of your problems instead.",
        )
    n = plan.months or 1
    full, partial = complete_months(ctx)
    months = full[-n:]
    ym = months[-1] if months else ""
    where, p = f"e.year_month IN ({','.join('?' * len(months))})", list(months)
    for col in ("region", "channel", "category"):
        if col in plan.filters:
            where, p = where + f" AND e.{col} = ?", p + [plan.filters[col]]
    rows = ctx.db.rows(
        f"SELECT n.sentiment, COUNT(*) AS c FROM v_feedback_enriched e JOIN fact_feedback_nlp n ON n.feedback_id = e.feedback_id WHERE {where} GROUP BY 1",
        p,
    )  # noqa: S608
    tot = sum(r["c"] for r in rows) or 1
    share = {r["sentiment"]: 100 * r["c"] / tot for r in rows}
    t = (f"In {'the latest month' if n == 1 else f'the last {n} months'} (through {ym}): {share.get('positive', 0):.0f}% of reviews were positive, "
         f"{share.get('neutral', 0):.0f}% neutral and {share.get('negative', 0):.0f}% negative ({tot:,} reviews).")  # fmt: skip
    note = [f"{partial} is still in progress and is left out."] if partial else []
    return _res(plan, ctx, t, None, ["fact_feedback_nlp"], note)


def theme_share(plan: Plan, ctx: Ctx) -> dict:
    n = plan.months or 3
    ms, partial = complete_months(ctx)
    pnote = [f"{partial} is still in progress and is left out."] if partial else []
    if len(ms) < n:
        return _res(plan, ctx, "Not enough months of data for that period.")
    cur, prev = ms[-n:], ms[-2 * n : -n]

    def agg(window):
        if not window:
            return {}, 0.0
        ph = ",".join("?" * len(window))
        rows = ctx.db.rows(
            f"SELECT theme, SUM(mentions) AS m FROM theme_monthly WHERE dimension='overall' AND year_month IN ({ph}) GROUP BY theme",
            window,
        )  # noqa: S608
        tot = ctx.db.scalar(
            f"SELECT SUM(total) FROM (SELECT DISTINCT year_month, total FROM theme_monthly WHERE dimension='overall' AND year_month IN ({ph}))",
            window,
        )  # noqa: S608
        return {r["theme"]: r["m"] for r in rows}, float(tot or 0)

    (c, ct), (p, pt) = agg(cur), agg(prev)
    span = f"{cur[0]} to {cur[-1]}" if n > 1 else cur[0]
    if plan.theme:
        bad = _need_theme(plan, ctx, "mentions")
        if bad:
            return bad
        share = 100 * c.get(plan.theme, 0) / ct if ct else 0
        pshare = 100 * p.get(plan.theme, 0) / pt if pt and p else None
        t = f"{ctx.label(plan.theme)} appeared in {share:.1f}% of reviews ({int(c.get(plan.theme, 0)):,} mentions) in {span}"
        if pshare:
            t += f", {'up' if share > pshare else 'down'} from {pshare:.1f}% in the previous {n} month{'s' if n > 1 else ''}"
        return _res(
            plan,
            ctx,
            t + ".",
            None,
            ["theme_monthly"],
            ["Reviews can mention more than one problem, so shares add up to more than 100%.", *pnote],
        )
    rows = [
        (k, 100 * v / ct)
        for k, v in c.items()
        if ct and ctx.ok(k) and (plan.polarity is None or ctx.tx.get(k, {}).get("polarity") == plan.polarity)
    ]
    rows = sorted(rows, key=lambda x: -x[1])[: plan.n + 2]
    tab = {"columns": ["Topic", "Share of reviews"], "rows": [[ctx.label(k), f"{s:.1f}%"] for k, s in rows]}
    return _res(
        plan,
        ctx,
        f"The most mentioned in {span} is {ctx.label(rows[0][0])} ({rows[0][1]:.1f}% of reviews)."
        if rows
        else "Nothing to report.",
        tab,
        ["theme_monthly"],
        pnote,
    )


def impact(plan: Plan, ctx: Ctx) -> dict:
    cav = [
        "Before-and-after comparison, not an experiment: anything else that changed at the same time is invisible here."
    ]
    rows = ctx.impact() if ctx.impact else []
    rows = [r for r in rows if ctx.ok(r["theme"])]
    none_yet = "Set a status on the Issues page, with the date the fix took effect, and I can check whether it helped."
    if plan.theme:
        bad = _need_theme(plan, ctx, "a fix check")
        if bad:
            return bad
        rows = [r for r in rows if r["theme"] == plan.theme]
        if not rows:
            return _res(
                plan,
                ctx,
                f"{ctx.label(plan.theme)} is not marked In process or Resolved yet, so there is no fix to check. {none_yet}",
                source=["issue_history"],
            )
    if not rows:
        return _res(plan, ctx, f"No issue is marked In process or Resolved yet. {none_yet}", source=["issue_history"])
    tab = {
        "columns": ["Problem", "Before (per 100 reviews)", "After (per 100 reviews)", "Verdict"],
        "rows": [[r["label"], r["per100_before"], r["per100_after"], r["verdict"].replace("_", " ")] for r in rows],
    }
    if len(rows) <= 3:
        text = " ".join(r["sentence"] for r in rows)
    else:
        counts = [
            (v, sum(r["verdict"] == v for r in rows))
            for v in ("improved", "no_clear_change", "worse", "too_early", "too_few")
        ]
        text = f"{len(rows)} fixes checked: " + ", ".join(f"{n} {v.replace('_', ' ')}" for v, n in counts if n) + "."
    return _res(plan, ctx, text, tab, ["fact_feedback_nlp", "issue_history"], cav)


def theme_summary(plan: Plan, ctx: Ctx) -> dict:
    bad = _need_theme(plan, ctx, "a summary")
    if bad:
        return bad
    parts, src = [], []
    for fn in (theme_share, risk, forecast, rootcause):
        r = fn(plan, ctx)
        parts.append(r["answer"])
        src += r["source"]
    return _res(
        plan,
        ctx,
        " ".join(parts),
        None,
        sorted(set(src)),
        ["Each sentence comes from a different table; ask a narrower question for the caveats of each."],
    )


def none(plan: Plan, ctx: Ctx) -> dict:
    return _res(
        plan,
        ctx,
        "I could not tell what you want to know. I can answer questions about priorities, revenue at risk, alerts, forecasts, where a problem concentrates, its effect on repeat purchases, what-if fixes, customer quotes, KPIs and sentiment. Try naming a problem such as late delivery or slow refund.",
        understood="not understood",
    )


INTENTS = {
    f.__name__: f
    for f in (
        impact,
        priority,
        risk,
        alerts,
        forecast,
        rootcause,
        causal,
        whatif,
        quotes,
        kpi,
        sentiment,
        theme_share,
        theme_summary,
        none,
    )
}
INTENTS["trend"] = lambda plan, ctx: kpi(plan, ctx) if plan.kpi and not plan.theme else theme_share(plan, ctx)


def answer(plan: Plan, ctx: Ctx) -> dict:
    fn = INTENTS.get(plan.intent, none)
    if plan.intent in ("theme_share", "trend", "theme_summary") and not plan.theme and plan.kpi:
        fn = kpi
    try:
        return fn(plan, ctx)
    except Exception as e:  # a bad table must not become a stack trace for the person asking
        return _res(
            plan,
            ctx,
            f"I understood the question ({LABELS.get(plan.intent)}) but could not answer it from this run's data ({type(e).__name__}).",
        )

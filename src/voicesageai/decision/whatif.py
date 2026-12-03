"""What-if simulator: "if we fix this theme for X% of customers, what do we get back?"

The model is the same chain the revenue-at-risk figure uses, with its uncertainty carried through instead of a single number:

    avoided affected orders a month = fix share x orders a month that voiced the theme x reach
    extra repeat customers a month  = avoided orders x causal effect (the repurchase lift from not having the problem)
    revenue recovered, annual       = extra repeat customers a month x 12 x average order revenue

`reach` scales voicing customers up to all affected customers (default 1.0 = only the customers who spoke up, a lower bound;
2.0 would mean half of the affected customers voice it). The causal effect carries its 95% interval from decision/causal.py and
the order count carries Poisson noise, so the answer is a distribution: mean, 80% range and 95% range from 4,000 draws.
If a cost is given, net value, return on cost and the break-even fix share follow.

For datasets whose customers rarely buy twice (risk mode "exposure", e.g. Olist) a repurchase effect cannot be measured, so the
simulator reports revenue exposure instead (the annual value of the orders no longer touched by the problem) and says so.
"""

from __future__ import annotations

import numpy as np

DRAWS = 4000


def simulate(effect: float | None, ci_low: float | None, ci_high: float | None, orders_per_month: float, months: int,
             avg_order_revenue: float, fix_share: float, reach: float = 1.0, cost: float | None = None,
             exposure_mode: bool = False, seed: int = 42) -> dict:  # fmt: skip
    fix_share, reach = float(np.clip(fix_share, 0.0, 1.0)), max(float(reach), 1.0)
    rng = np.random.default_rng(seed)
    count = max(orders_per_month * months, 1e-9)
    monthly = rng.gamma(shape=max(count, 1e-3), scale=1.0 / months, size=DRAWS)  # posterior of the monthly rate
    avoided = fix_share * reach * monthly
    out = {"fix_share": fix_share, "reach": reach, "orders_per_month": round(orders_per_month, 1),
           "avoided_orders_per_month": round(float(avoided.mean()), 1), "basis": "exposure" if exposure_mode else "causal"}  # fmt: skip
    if exposure_mode or effect is None or effect != effect:
        revenue = avoided * 12 * avg_order_revenue
        out["basis"] = "exposure"
        out["note"] = ("Repurchase effect not measurable for this data; this is the annual revenue of the orders that would no longer "
                       "be touched by the problem, not extra repeat revenue.")  # fmt: skip
    else:
        se = max((ci_high - ci_low) / (2 * 1.96), 1e-6)
        lift = np.clip(rng.normal(effect, se, DRAWS), 0.0, 1.0)  # a fix cannot make customers worse off than no problem
        extra = avoided * lift
        out["extra_repeat_customers_per_month"] = round(float(extra.mean()), 2)
        revenue = extra * 12 * avg_order_revenue
        out["note"] = ("Annual run-rate. Uses the matched causal repurchase lift; assumes each recovered customer is worth one average "
                       "order a year, the same convention as revenue at risk.")  # fmt: skip
    out["recovered_annual"] = {"mean": round(float(revenue.mean()), 0), "p10": round(float(np.percentile(revenue, 10)), 0),
                               "p90": round(float(np.percentile(revenue, 90)), 0), "p2_5": round(float(np.percentile(revenue, 2.5)), 0),
                               "p97_5": round(float(np.percentile(revenue, 97.5)), 0)}  # fmt: skip
    if cost is not None:
        net = revenue - cost
        out["cost"] = float(cost)
        out["net_annual"] = {"mean": round(float(net.mean()), 0), "p10": round(float(np.percentile(net, 10)), 0),
                             "p90": round(float(np.percentile(net, 90)), 0)}  # fmt: skip
        out["return_on_cost"] = round(float(revenue.mean() / cost), 2) if cost > 0 else None
        out["probability_positive"] = round(float((net > 0).mean()), 3)
        full = out["recovered_annual"]["mean"] / fix_share if fix_share > 0 else 0.0
        out["break_even_fix_share"] = round(cost / full, 3) if full > 0 and cost / full <= 1 else None
    return out


def rank_fixes(rows: list[dict], fix_share: float = 0.5, reach: float = 1.0, months: int = 6) -> list[dict]:
    """The same fix share applied to every theme, ranked by expected recovered revenue. `rows` merge the causal and risk tables."""
    out = []
    for r in rows:
        s = simulate(r.get("effect"), r.get("ci_low"), r.get("ci_high"), float(r.get("orders_per_month") or 0), months,
                     float(r.get("avg_order_revenue") or 0), fix_share, reach, exposure_mode=bool(r.get("exposure_mode")))  # fmt: skip
        out.append({"theme": r["theme"], "label": r.get("label", r["theme"]), "recovered_mean": s["recovered_annual"]["mean"],
                    "recovered_p10": s["recovered_annual"]["p10"], "recovered_p90": s["recovered_annual"]["p90"], "basis": s["basis"]})  # fmt: skip
    return sorted(out, key=lambda x: -x["recovered_mean"])

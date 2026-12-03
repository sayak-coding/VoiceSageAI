"""Customer segmentation: business-readable RFM segments plus data-driven behavioural clusters (k-means, numpy only).

Both are computed from the warehouse only. The hidden archetypes of the synthetic world are used solely by
`score_clusters`, to measure how well the clusters recover them.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..contracts import load_contracts
from ..warehouse.engine import Warehouse

# The five product groups behind the shopper-type features. A dataset may name other categories for the same five slots
# in its source contract (`segmentation_categories`); Olist does.
DEFAULT_SLOT_CATEGORIES = {"electronics": "Electronics", "fashion": "Fashion", "grocery": "Grocery",
                           "home_kitchen": "Home & Kitchen", "beauty": "Beauty & Personal Care"}  # fmt: skip

FEATURES_SQL = """
WITH o AS (
    SELECT customer_key, COUNT(*) AS orders, SUM(order_value) AS gross, SUM(net_revenue) AS net_revenue,
           SUM(discount) AS discount, SUM(return_flag) AS returns, MAX(date_key) AS last_date_key,
           MIN(date_key) AS first_date_key,
           SUM(CASE WHEN days_late > 0 THEN 1 ELSE 0 END) AS late_orders,
           SUM(CASE WHEN delivered_date_key IS NOT NULL THEN 1 ELSE 0 END) AS delivered_orders
    FROM fact_orders WHERE status <> 'Cancelled' AND customer_key <> -1 GROUP BY customer_key
), c AS (
    SELECT i.customer_key,
           SUM(CASE WHEN p.category = '{cat_electronics}' THEN i.line_amount ELSE 0 END) AS electronics,
           SUM(CASE WHEN p.category = '{cat_fashion}' THEN i.line_amount ELSE 0 END) AS fashion,
           SUM(CASE WHEN p.category = '{cat_grocery}' THEN i.line_amount ELSE 0 END) AS grocery,
           SUM(CASE WHEN p.category = '{cat_home_kitchen}' THEN i.line_amount ELSE 0 END) AS home_kitchen,
           SUM(CASE WHEN p.category = '{cat_beauty}' THEN i.line_amount ELSE 0 END) AS beauty,
           SUM(i.line_amount) AS line_total
    FROM fact_order_items i JOIN dim_product p ON p.product_key = i.product_key
    GROUP BY i.customer_key
), t AS (
    SELECT customer_key, COUNT(*) AS tickets FROM fact_tickets GROUP BY customer_key
)
SELECT cu.customer_key, cu.customer_id, cu.region, cu.city_tier, cu.loyalty_tier,
       o.orders, o.gross, o.net_revenue, o.discount, o.returns, o.last_date_key, o.first_date_key,
       o.late_orders, o.delivered_orders,
       c.electronics, c.fashion, c.grocery, c.home_kitchen, c.beauty, c.line_total,
       COALESCE(t.tickets, 0) AS tickets
FROM o JOIN dim_customer cu ON cu.customer_key = o.customer_key
LEFT JOIN c ON c.customer_key = o.customer_key
LEFT JOIN t ON t.customer_key = o.customer_key
"""
CATS = ["electronics", "fashion", "grocery", "home_kitchen", "beauty"]


def customer_features(wh: Warehouse) -> pd.DataFrame:
    slots = {**DEFAULT_SLOT_CATEGORIES, **(load_contracts().get("segmentation_categories") or {})}
    df = wh.query(FEATURES_SQL.format(**{f"cat_{k}": v.replace("'", "''") for k, v in slots.items()}))
    d = pd.to_datetime(df["last_date_key"].astype(str), format="%Y%m%d")
    df["recency_days"] = (d.max() - d).dt.days
    df["aov"] = df["gross"] / df["orders"]
    df["discount_rate"] = (df["discount"] / df["gross"]).fillna(0)
    df["return_rate"] = (df["returns"] / df["delivered_orders"].clip(lower=1)).fillna(0)
    df["late_rate"] = (df["late_orders"] / df["delivered_orders"].clip(lower=1)).fillna(0)
    tot = df["line_total"].replace(0, np.nan)
    for c in CATS:
        df[f"share_{c}"] = (df[c] / tot).fillna(0)
    return df


# ---------------------------------------------------------------- RFM
def _quintile(s: pd.Series, ascending: bool = True) -> pd.Series:
    """1..5 by rank (rank-based so heavy ties, e.g. many one-order customers, still split evenly)."""
    r = s.rank(method="first", ascending=ascending)
    return pd.qcut(r, 5, labels=[1, 2, 3, 4, 5]).astype(int)


def rfm(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["r"] = _quintile(out["recency_days"], ascending=False)  # recent = 5
    out["f"] = _quintile(out["orders"])
    out["m"] = _quintile(out["net_revenue"])

    def name(r, f, m):
        if r >= 4 and f >= 4 and m >= 4:
            return "Champions"
        if f >= 4 and r >= 3:
            return "Loyal"
        if r >= 4 and f >= 2:
            return "Potential loyalists"
        if r == 5 and f == 1:
            return "New customers"
        if r <= 2 and f >= 3:
            return "At risk"
        if r <= 2:
            return "Hibernating"
        return "Needs attention"

    out["rfm_segment"] = [name(r, f, m) for r, f, m in zip(out["r"], out["f"], out["m"], strict=True)]
    return out


# ---------------------------------------------------------------- k-means
CLUSTER_FEATURES = ["log_orders", "log_aov", "discount_rate", "return_rate"] + [f"share_{c}" for c in CATS]


def _matrix(df: pd.DataFrame) -> np.ndarray:
    x = pd.DataFrame(
        {
            "log_orders": np.log1p(df["orders"]),
            "log_aov": np.log(df["aov"].clip(lower=1)),
            "discount_rate": df["discount_rate"],
            "return_rate": df["return_rate"],
            **{f"share_{c}": df[f"share_{c}"] for c in CATS},
        }
    )[CLUSTER_FEATURES]
    return ((x - x.mean()) / x.std(ddof=0).replace(0, 1)).to_numpy()


def kmeans(x: np.ndarray, k: int, seed: int = 42, restarts: int = 8, iters: int = 100):
    """Lloyd's algorithm with k-means++ seeding; best of several restarts. Deterministic for a given seed."""
    rng = np.random.default_rng(seed)
    best = (np.inf, None, None)
    for _ in range(restarts):
        centers = [x[rng.integers(len(x))]]
        for _ in range(k - 1):
            d2 = np.min(((x[:, None, :] - np.array(centers)[None]) ** 2).sum(-1), axis=1)
            centers.append(x[rng.choice(len(x), p=d2 / d2.sum())])
        c = np.array(centers)
        for _ in range(iters):
            lab = ((x[:, None, :] - c[None]) ** 2).sum(-1).argmin(1)
            new = np.array([x[lab == j].mean(0) if (lab == j).any() else c[j] for j in range(k)])
            if np.allclose(new, c):
                break
            c = new
        inertia = float(((x - c[lab]) ** 2).sum())
        if inertia < best[0]:
            best = (inertia, lab, c)
    return best


def elbow(x: np.ndarray, ks=range(2, 9), seed: int = 42) -> pd.DataFrame:
    return pd.DataFrame([{"k": k, "inertia": round(kmeans(x, k, seed, restarts=3)[0], 1)} for k in ks])


def _label(centroids: pd.DataFrame) -> list[str]:
    """Name each cluster after the feature on which it stands out most (z-scored centroid), deterministic."""
    names = {
        "share_electronics": "Tech buyers", "share_fashion": "Fashion shoppers", "share_grocery": "Grocery stockers",
        "share_home_kitchen": "Home makers", "share_beauty": "Beauty buyers", "discount_rate": "Deal seekers",
        "log_orders": "Frequent buyers", "log_aov": "Big-basket buyers", "return_rate": "Frequent returners",
    }  # fmt: skip
    z = (centroids - centroids.mean()) / centroids.std(ddof=0).replace(0, 1)
    used, labels = {}, []
    for j in range(len(z)):
        order = z.iloc[j].sort_values(ascending=False).index
        lab = next((names[f] for f in order if names[f] not in used.values()), f"Cluster {j}")
        used[j] = lab
        labels.append(lab)
    return labels


def segment(df: pd.DataFrame, k: int = 5, seed: int = 42):
    x = _matrix(df)
    inertia, lab, cent = kmeans(x, k, seed)
    out = rfm(df)
    out["cluster"] = lab
    cdf = pd.DataFrame(cent, columns=CLUSTER_FEATURES)
    labels = _label(cdf)
    out["cluster_label"] = [labels[i] for i in lab]
    return out, cdf.assign(label=labels), elbow(x, seed=seed)


def adjusted_rand(a, b) -> float:
    ct = pd.crosstab(pd.Series(a, name="a"), pd.Series(b, name="b")).to_numpy()
    comb = lambda n: n * (n - 1) / 2  # noqa: E731
    s = comb(ct).sum()
    sa, sb = comb(ct.sum(1)).sum(), comb(ct.sum(0)).sum()
    exp = sa * sb / comb(ct.sum())
    mx = (sa + sb) / 2
    return float((s - exp) / (mx - exp)) if mx != exp else 1.0


def score_clusters(seg: pd.DataFrame, truth: pd.DataFrame) -> dict:
    """Recovery of the hidden archetypes: adjusted Rand index and purity (answer key used only here)."""
    m = seg.merge(truth[["customer_id", "archetype"]], on="customer_id")
    ct = pd.crosstab(m["cluster_label"], m["archetype"])
    per = (ct.max(axis=0) / ct.sum(axis=0)).round(3).rename("share_in_best_cluster")
    return {
        "per_archetype": per,
        "adjusted_rand": round(adjusted_rand(m["cluster"], m["archetype"]), 3),
        "purity": round(float(ct.max(axis=1).sum() / ct.to_numpy().sum()), 3),
        "crosstab": ct,
        "n": int(len(m)),
    }


def summarise(seg: pd.DataFrame, by: str) -> pd.DataFrame:
    g = seg.groupby(by)
    s = g.agg(customers=("customer_key", "size"), avg_orders=("orders", "mean"), avg_order_value=("aov", "mean"),
              net_revenue=("net_revenue", "sum"), discount_rate=("discount_rate", "mean"),
              return_rate=("return_rate", "mean"), late_rate=("late_rate", "mean"),
              recency_days=("recency_days", "mean"), tickets_per_customer=("tickets", "mean"))  # fmt: skip
    s["revenue_share_pct"] = 100 * s["net_revenue"] / s["net_revenue"].sum()
    return s.round(3).reset_index().sort_values("net_revenue", ascending=False)


def build_segments(wh: Warehouse, k: int = 5, seed: int = 42):
    seg, centroids, el = segment(customer_features(wh), k, seed)
    keep = ["customer_key", "customer_id", "orders", "net_revenue", "aov", "recency_days", "discount_rate",
            "return_rate", "late_rate", "tickets", "r", "f", "m", "rfm_segment", "cluster", "cluster_label"]  # fmt: skip
    wh.load("customer_segments", seg[keep])
    return seg, centroids, el

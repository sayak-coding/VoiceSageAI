"""Builds the star-schema warehouse from the clean layer and verifies it with SQL data tests."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml

from ..contracts import contract_path, load_contracts
from .engine import Warehouse

REPO_ROOT = Path(__file__).resolve().parents[3]
SQL_DIR = REPO_ROOT / "warehouse"


def derive(clean: dict) -> dict:
    """Portable derived measures (durations) computed once in Python so the SQL stays engine-neutral."""
    out = {t: df.copy() for t, df in clean.items()}
    d = out["deliveries"]
    prom, deliv = pd.to_datetime(d["promised_date"]), pd.to_datetime(d["delivered_date"])
    d["days_late"] = (deliv - prom).dt.days.astype("Int64")
    t = out["support_tickets"]
    delta = pd.to_datetime(t["resolved_ts"]) - pd.to_datetime(t["created_ts"])
    t["resolution_hours"] = (delta.dt.total_seconds() / 3600).round(2)
    t["reopened_flag"] = t["reopened_flag"].astype(int)
    d["return_flag"] = d["return_flag"].astype(int)
    out["orders"] = _repeat_purchase(out["orders"], d)
    return out


def _repeat_purchase(orders: pd.DataFrame, deliveries: pd.DataFrame) -> pd.DataFrame:
    """KPI 6 inputs. For every delivered order: is there another delivered order by the same customer within the
    next 90 days (``repeat_90d``), and is the 90-day window fully observable (``repeat_90d_eligible``)?"""
    o = orders.copy()
    day = pd.to_datetime(o["order_ts"]).dt.normalize()
    delivered = o["order_id"].isin(deliveries.loc[deliveries["delivered_date"].notna(), "order_id"])
    tmp = pd.DataFrame({"customer_id": o["customer_id"], "day": day, "ok": delivered, "i": o.index})
    tmp = tmp[tmp["ok"]].sort_values(["customer_id", "day", "i"])
    nxt = tmp.groupby("customer_id")["day"].shift(-1)
    tmp["repeat"] = ((nxt - tmp["day"]).dt.days <= 90).astype(int)
    tmp["eligible"] = (tmp["day"] <= day.max() - pd.Timedelta(days=90)).astype(int)
    o["repeat_90d"] = pd.Series(pd.NA, index=o.index, dtype="Int64")
    o["repeat_90d_eligible"] = 0
    o.loc[tmp["i"], "repeat_90d"] = tmp["repeat"].to_numpy()
    o.loc[tmp["i"], "repeat_90d_eligible"] = tmp["eligible"].to_numpy()
    return o


def date_dimension(clean: dict) -> pd.DataFrame:
    cols = [
        ("orders", "order_ts"), ("deliveries", "promised_date"), ("deliveries", "delivered_date"),
        ("support_tickets", "created_ts"), ("support_tickets", "resolved_ts"), ("feedback", "created_ts"),
        ("customers", "signup_date"),
    ]  # fmt: skip
    vals = pd.concat([pd.to_datetime(clean[t][c], errors="coerce") for t, c in cols]).dropna()
    days = pd.date_range(vals.min().normalize(), vals.max().normalize() + pd.Timedelta(days=1), freq="D")
    return pd.DataFrame(
        {
            "date_key": days.strftime("%Y%m%d").astype(int),
            "date": days.strftime("%Y-%m-%d"),
            "year": days.year,
            "quarter": days.quarter,
            "month": days.month,
            "month_name": days.strftime("%B"),
            "year_month": days.strftime("%Y-%m"),
            "week_start": (days - pd.to_timedelta(days.weekday, unit="D")).strftime("%Y-%m-%d"),  # Monday
            "day_of_week": days.weekday + 1,
            "day_name": days.strftime("%A"),
            "is_weekend": (days.weekday >= 5).astype(int),
        }
    )


def reference_dimensions(contracts: dict) -> dict:
    ref = contracts["reference_values"]

    def simple(key, name, values):
        df = pd.DataFrame({key: range(1, len(values) + 1), name: list(values)})
        return pd.concat([pd.DataFrame({key: [-1], name: ["Unknown"]}), df], ignore_index=True)

    tax = yaml.safe_load((contract_path("theme_taxonomy.yaml")).read_text(encoding="utf-8"))["themes"]
    theme = pd.DataFrame(
        [
            dict(theme_key=i, theme=k, label=v["label"], issue_category=v["issue_category"], polarity=v["polarity"],
                 stage=v["stage"], fixability=v["fixability"])
            for i, (k, v) in enumerate(tax.items(), start=1)
        ]
    )  # fmt: skip
    return {
        "dim_channel": simple("channel_key", "channel", ref["channel"]),
        "dim_region": simple("region_key", "region", ref["region"]),
        "dim_source": simple("source_key", "source", ref["feedback_source"]),
        "dim_language": simple("language_key", "language", ref["language"]),
        "dim_theme": theme,
    }


def build(clean: dict, path: str | Path, engine: str = "auto", contracts: dict | None = None) -> Warehouse:
    c = contracts or load_contracts()
    wh = Warehouse(path, engine)
    data = derive(clean)
    for name, df in data.items():
        wh.load(f"clean_{name}", df)
    wh.load("dim_date", date_dimension(clean))
    for name, df in reference_dimensions(c).items():
        wh.load(name, df)
    wh.run_sql_files(SQL_DIR / "staging")
    wh.run_sql_files(SQL_DIR / "marts")
    return wh

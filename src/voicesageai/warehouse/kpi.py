"""Compiles contracts/kpi_definitions.yaml into the `kpi_monthly` table (the single KPI semantic layer)."""

from __future__ import annotations

import pandas as pd
import yaml

from ..contracts import contract_path
from .engine import Warehouse


def load_kpis() -> dict:
    return yaml.safe_load((contract_path("kpi_definitions.yaml")).read_text(encoding="utf-8"))


def _select(k: dict, dim: str, member: str) -> str:
    scale = k.get("scale", 1)
    return (
        f"SELECT {k['id']} AS kpi_id, '{k['name']}' AS kpi, d.year_month, '{dim}' AS dimension, "
        f"{member} AS member, SUM({k['num']}) * 1.0 AS numerator, SUM({k['den']}) * 1.0 AS denominator, "
        f"COUNT(*) AS n, {scale} AS scale, {1 if k.get('ratio', True) else 0} AS is_ratio "
        f"FROM {k['from']} WHERE {k['where']} GROUP BY d.year_month" + ("" if dim == "overall" else f", {member}")
    )


def kpi_sql(spec: dict | None = None) -> str:
    spec = spec or load_kpis()
    parts = []
    for k in spec["kpis"]:
        parts.append(_select(k, "overall", "'All'"))
        for dim, expr in k["dims"].items():
            parts.append(_select(k, dim, expr))
    union = "\nUNION ALL\n".join(parts)
    n = int(spec["min_cell_n"])
    return f"""DROP TABLE IF EXISTS kpi_monthly;
CREATE TABLE kpi_monthly AS
WITH u AS (
{union}
)
SELECT kpi_id, kpi, year_month, dimension, member, numerator, denominator, n,
       CASE WHEN n < {n} THEN 1 ELSE 0 END AS suppressed,
       CASE WHEN n < {n} THEN NULL
            WHEN is_ratio = 1 THEN scale * numerator / denominator
            ELSE numerator END AS value
FROM u;
"""


def build_kpis(wh: Warehouse) -> pd.DataFrame:
    spec = load_kpis()
    have = set(wh.tables())
    spec["kpis"] = [k for k in spec["kpis"] if k.get("requires") is None or k["requires"] in have]
    wh.execute(kpi_sql(spec))
    meta = pd.DataFrame(
        [
            dict(kpi_id=k["id"], kpi=k["name"], label=k["label"], unit=k["unit"], good_direction=k["good"])
            for k in spec["kpis"]
        ]
    )
    wh.load("dim_kpi", meta)
    return meta

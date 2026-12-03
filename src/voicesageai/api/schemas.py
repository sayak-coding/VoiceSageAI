"""Response models: the contract the dashboard (and any other client) can rely on."""

from __future__ import annotations

from pydantic import BaseModel


class Health(BaseModel):
    status: str
    engine: str
    version: str
    tables_missing: list[str]
    data_through: str | None
    run_id: str | None = None
    monitoring_status: str | None = None
    auth: str = "open"
    sso: bool = False


class Headline(BaseModel):
    kpi: str
    label: str
    unit: str
    good_direction: str
    latest_month: str
    value: float | None
    previous: float | None
    change: float | None
    status: str  # better | worse | flat | unknown
    spark: list[float | None]


class Summary(BaseModel):
    data_through: str
    feedback_rows: int
    sentiment_share: dict[str, float]
    revenue_at_risk_total: float
    urgent_recommendations: int
    alerts_last_90d: int
    top_priority: str | None
    headlines: list[Headline]
    alerts_in_window: int = 0
    department: str | None = None
    issue_counts: dict[str, int] = {}
    window_start: str | None = None
    window_end: str | None = None


class KpiMeta(BaseModel):
    kpi: str
    label: str
    unit: str
    good_direction: str
    dimensions: list[str]


class Point(BaseModel):
    year_month: str
    value: float | None
    n: int
    suppressed: bool


class KpiSeries(BaseModel):
    kpi: str
    label: str
    unit: str
    dimension: str
    member: str
    points: list[Point]


class ThemeRow(BaseModel):
    theme: str
    label: str
    issue_category: str
    polarity: str
    mentions: int
    share_pct: float
    previous_share_pct: float | None
    momentum: float | None


class ThemePoint(BaseModel):
    year_month: str
    share_pct: float | None
    mentions: int
    suppressed: bool


class FeedbackItem(BaseModel):
    feedback_id: str
    date: str
    source: str
    language: str
    region: str | None
    channel: str | None
    category: str | None
    sentiment: str
    sentiment_conf: float
    theme: str
    theme_label: str
    rating: float | None
    text: str


class FeedbackPage(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[FeedbackItem]


class Dimensions(BaseModel):
    regions: list[str]
    channels: list[str]
    categories: list[str]
    languages: list[str]
    sources: list[str]
    themes: list[dict]
    months: list[str]
    date_min: str | None = None
    date_max: str | None = None

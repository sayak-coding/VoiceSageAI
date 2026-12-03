"""FastAPI application factory.

Everything is a GET under /api/v1 except sign-in/out, issue status changes (department heads) and user administration (admins).
Every analytical endpoint accepts `from` and `to` (YYYY-MM-DD) to look at any window; department roles are always limited to
the complaint themes of their own department, enforced here and not only in the dashboard.
"""

from __future__ import annotations

import io
import json
import os
import threading
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import yaml
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..contracts import contract_path
from ..intelligence.recommend import load_actions
from ..ops import users as usermod
from ..org import department_of, departments, role_options, themes_of
from . import schemas as S
from .auth import AccessMiddleware, Keyring, token_from
from .datasets import NoRefresh, Registry
from .issues import LABELS, STATUSES
from .refresh_job import RefreshJob
from .sso import Sso, SsoError

VERSION = "1.3.0"
REQUIRED = ["kpi_monthly", "dim_kpi", "theme_monthly", "fact_feedback_nlp", "priority_scores", "revenue_at_risk",
            "revenue_at_risk_segment", "emerging_alerts", "recommendations", "customer_segments", "v_feedback_enriched"]  # fmt: skip
KPI_DIMENSIONS = {"overall", "region", "channel", "category", "source", "language", "courier"}
THEME_DIMENSIONS = {"overall", "region", "channel", "category"}
EXPORTABLE = {"priority_scores", "recommendations", "emerging_alerts", "revenue_at_risk", "revenue_at_risk_segment",
              "theme_monthly", "kpi_monthly"}  # fmt: skip
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATE_RE = r"^\d{4}-\d{2}-\d{2}$"


class DashboardFiles(StaticFiles):
    """The built dashboard. Hashed files under /assets never change, so the browser may keep them for a year; index.html is
    always revalidated so a new build is picked up at once."""

    async def get_response(self, path, scope):
        resp = await super().get_response(path, scope)
        resp.headers["Cache-Control"] = ("public, max-age=31536000, immutable" if path.startswith("assets/") and resp.status_code == 200
                                         else "no-cache")  # fmt: skip
        return resp


def _taxonomy() -> dict:
    return yaml.safe_load((contract_path("theme_taxonomy.yaml")).read_text(encoding="utf-8"))["themes"]


class Range:
    """An optional date window. start/end are Timestamps or None (= open ended)."""

    def __init__(self, start: pd.Timestamp | None, end: pd.Timestamp | None):
        self.start, self.end = start, end

    @property
    def given(self) -> bool:
        return self.start is not None or self.end is not None

    @property
    def ym(self) -> tuple[str | None, str | None]:
        return (self.start.strftime("%Y-%m") if self.start is not None else None,
                self.end.strftime("%Y-%m") if self.end is not None else None)  # fmt: skip

    def iso(self) -> tuple[str | None, str | None]:
        return (
            None if self.start is None else self.start.date().isoformat(),
            None if self.end is None else self.end.date().isoformat(),
        )


def rng(
    date_from: str | None = Query(None, alias="from", pattern=DATE_RE),
    date_to: str | None = Query(None, alias="to", pattern=DATE_RE),
) -> Range:
    try:
        s = pd.Timestamp(date_from) if date_from else None
        e = pd.Timestamp(date_to) if date_to else None
    except ValueError as err:
        raise HTTPException(422, f"not a calendar date: {err}") from err
    if s is not None and e is not None and s > e:
        raise HTTPException(422, "'from' must not be after 'to'")
    return Range(s, e)


class LoginIn(BaseModel):
    username: str
    password: str


class StatusIn(BaseModel):
    status: str
    note: str = Field("", max_length=500)
    effective_date: str | None = Field(None, max_length=10, description="the day the fix took effect, YYYY-MM-DD")


class NewUser(BaseModel):
    username: str
    password: str
    role: str
    department: str | None = None
    full_name: str = ""


class UserPatch(BaseModel):
    role: str | None = None
    department: str | None = None
    full_name: str | None = None
    disabled: bool | None = None
    password: str | None = None


def _records(df: pd.DataFrame) -> list[dict]:
    """DataFrame -> JSON-safe rows (NaN becomes null)."""
    return json.loads(df.to_json(orient="records")) if len(df) else []


def _ph(n: int) -> str:
    return ",".join("?" * n)


def create_app(db_path: str | Path | None = None, static_dir: str | Path | None = None, keys_path: str | Path | None = None,
               users_path: str | Path | None = None, audit_path: str | Path | None = None, rate_limit: int | None = None,
               issues_path: str | Path | None = None, warm: bool = False, refresh_command=None, datasets: dict | None = None,
               sso_path: str | Path | None = None, sessions_path: str | Path | None = None) -> FastAPI:  # fmt: skip
    db_path = db_path or os.environ.get("VOICESAGE_DB") or "data/current.json"
    registry = Registry(db_path, issues_path or os.environ.get("VOICESAGE_ISSUES"), datasets)
    db, live, store = registry.proxy("db"), registry.proxy("live"), registry.proxy("store")
    root = registry.primary.root
    users_file = Path(users_path or os.environ.get("VOICESAGE_USERS") or root / "users.json")
    sso = Sso.load(root, sso_path)
    sessions_file = Path(sessions_path or os.environ.get("VOICESAGE_SESSIONS") or root / "sessions.db")
    keyring = Keyring(
        keys_path or os.environ.get("VOICESAGE_KEYS") or root / "api_keys.json", users_file, sessions_file
    )
    audit_file = Path(audit_path) if audit_path else root / "audit.log"
    tx = _taxonomy()
    actions = load_actions()
    app = FastAPI(title="VoiceSageAI API", version=VERSION,
                  description="Customer-voice intelligence: KPIs, themes, risk, alerts, recommendations and issue tracking.")  # fmt: skip
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                       allow_methods=["GET", "POST", "PATCH"], allow_headers=["*"])  # fmt: skip

    @app.middleware("http")
    async def pick_dataset(request: Request, call_next):
        """Route the request to the dataset named by the X-Dataset header (default: the primary one)."""
        ds = registry.get(request.headers.get("x-dataset") or request.query_params.get("dataset"))
        if ds is None:
            return JSONResponse({"detail": "unknown dataset"}, status_code=404)
        with registry.use(ds):
            return await call_next(request)

    app.add_middleware(AccessMiddleware, keyring=keyring, audit_path=audit_file, rate_limit=rate_limit)
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    r = APIRouter(prefix="/api/v1")

    # ---------------------------------------------------------------- caches
    # Values that only change when a new run is published are computed once per run and kept. A new run (a changed
    # current.json) empties the cache on the next request.
    _memo_lock = threading.Lock()

    def memo(key, fn):
        _memo = registry.current().memo  # one cache per dataset
        db.refresh()
        fp = (str(db.warehouse), db.info.get("run_id"))
        with _memo_lock:
            if _memo["fp"] != fp:
                _memo["fp"], _memo["v"] = fp, {}
            if key in _memo["v"]:
                return _memo["v"][key]
        val = fn()
        with _memo_lock:
            if _memo["fp"] == fp:
                _memo["v"][key] = val
        return val

    def warm_up(only=None) -> None:
        """Load the data frame and the dimension lists now, so the first visitor does not wait for them."""
        for ds in [only] if only is not None else registry.all():
            try:
                with registry.use(ds):
                    db.refresh()
                    live.bounds()
                    dimension_lists()
                    headlines_all()
            except Exception:  # best effort: a request will surface a real problem
                pass

    for ds in registry.all():
        ds.job = (RefreshJob(ds.root, lambda ds=ds: ds.db.engine, on_done=lambda ds=ds: warm_up(ds), command=refresh_command)
                  if ds.meta.get("refreshable") else NoRefresh(ds.meta))  # fmt: skip
    job = registry.proxy("job")

    # ---------------------------------------------------------------- helpers
    def who(request: Request) -> dict:
        return getattr(request.state, "principal", None) or {}

    def scoped(request: Request) -> list[str] | None:
        """The themes a department user may see, or None for company-wide roles."""
        return who(request).get("themes")

    def need_theme(request: Request, theme: str) -> None:
        t = scoped(request)
        if t is not None and theme not in t:
            raise HTTPException(403, "that theme belongs to another department")

    def label(theme: str) -> str:
        return tx.get(theme, {}).get("label", theme)

    def latest_month() -> str:
        m = db.scalar(
            "SELECT MAX(year_month) FROM kpi_monthly WHERE kpi='avg_rating' AND dimension='overall' AND suppressed=0"
        )
        if not m:
            raise HTTPException(503, "no KPI data: run the pipeline first")
        return m

    def with_dept(rows: list[dict]) -> list[dict]:
        for x in rows:
            x["department"] = department_of(x.get("theme"))
        return rows

    def prio_frames(request: Request, rg: Range) -> tuple[pd.DataFrame, pd.DataFrame]:
        """(priority, risk) for the window, limited to the user's department. No window = the pipeline's published tables."""
        themes = scoped(request)
        if rg.given:
            c = live.compute(rg.start, rg.end)
            prio, risk = c["prio"], c["risk"]
        else:
            prio = pd.DataFrame(db.rows("SELECT * FROM priority_scores ORDER BY rank"))
            risk = pd.DataFrame(
                db.rows(
                    "SELECT r.*, p.label FROM revenue_at_risk r JOIN priority_scores p ON p.theme = r.theme ORDER BY r.rar_annual DESC"
                )
            )
        if themes is not None:
            prio, risk = prio[prio["theme"].isin(themes)], risk[risk["theme"].isin(themes)]
        return prio, risk

    # ---------------------------------------------------------------- health / identity
    @r.get("/health", response_model=S.Health)
    def health():
        have = db.tables()
        missing = [t for t in REQUIRED if t not in have]
        through = db.scalar("SELECT MAX(year_month) FROM kpi_monthly") if "kpi_monthly" in have else None
        return S.Health(status="ok" if not missing else "degraded", engine=db.engine, version=VERSION, tables_missing=missing,
                        data_through=through, run_id=db.info.get("run_id"), monitoring_status=db.info.get("monitoring_status"),
                        auth="login" if keyring.enabled else "open", sso=sso is not None)  # fmt: skip

    def public(p: dict) -> dict:
        return {k: p.get(k) for k in ("name", "full_name", "role", "role_label", "scopes", "department")}

    @r.get("/me")
    def me(request: Request):
        return {**public(who(request)), "auth": "login" if keyring.enabled else "open"}

    @r.post("/login")
    def login(body: LoginIn, request: Request):
        request.state.login_user = body.username.strip().lower()[:40]
        client = request.client.host if request.client else "?"
        sess, wait = keyring.login(body.username, body.password, client)
        if wait:
            raise HTTPException(429, "too many wrong passwords; try again later", headers={"Retry-After": str(wait)})
        if not sess:
            raise HTTPException(401, "wrong user name or password")
        return {**public(sess), "token": sess["token"], "expires_in": sess["expires_in"]}

    @r.get("/sso/login")
    def sso_login():
        if sso is None:
            raise HTTPException(404, "single sign-on is not set up")
        try:
            return RedirectResponse(sso.begin(), status_code=302)
        except Exception:  # noqa: BLE001 - the provider is down or mis-set; say so without details
            return RedirectResponse(
                "/#sso_error=" + quote("The identity provider could not be reached."), status_code=302
            )

    @r.get("/sso/callback")
    def sso_callback(request: Request, code: str | None = None, state: str | None = None, error: str | None = None):
        if sso is None:
            raise HTTPException(404, "single sign-on is not set up")

        def back(msg: str):
            request.state.login_user = "sso"
            return RedirectResponse("/#sso_error=" + quote(msg), status_code=302)

        if error or not code:
            return back("The identity provider did not complete the sign-in.")
        try:
            email = sso.finish(code, state or "")
        except SsoError as e:
            return back(str(e))
        u = keyring.user_by_email(email)
        if not u:
            request.state.login_user = "sso:" + email[:60]
            return back("No active VoiceSageAI account is linked to that email address. Ask an admin to link it.")
        request.state.login_user = u["username"]
        sess = keyring.issue(u)
        # the token travels in the address fragment, which browsers never send to any server or write to logs
        return RedirectResponse("/#sso_token=" + sess["token"], status_code=302)

    @r.post("/logout")
    def logout(request: Request):
        keyring.logout(token_from(request))
        return {"signed_out": True}

    def dimension_lists() -> dict:
        def build():
            def col(c):
                return [
                    x[c]
                    for x in db.rows(
                        f"SELECT DISTINCT {c} FROM v_feedback_enriched WHERE {c} IS NOT NULL AND {c} <> 'Unknown' ORDER BY 1"
                    )
                ]  # noqa: S608

            return {"regions": col("region"), "channels": col("channel"), "categories": col("category"), "languages": col("language"),
                    "sources": col("source"),
                    "months": [x["year_month"] for x in db.rows("SELECT DISTINCT year_month FROM theme_monthly ORDER BY 1")]}  # fmt: skip

        return memo("dimension_lists", build)

    @r.get("/dimensions", response_model=S.Dimensions)
    def dimensions(request: Request):
        allowed = scoped(request)
        themes = [{"theme": k, "label": v["label"], "polarity": v["polarity"], "issue_category": v["issue_category"]}
                  for k, v in tx.items() if allowed is None or k in allowed]  # fmt: skip
        lo, hi = live.bounds()
        return S.Dimensions(
            **dimension_lists(), themes=themes, date_min=lo.date().isoformat(), date_max=hi.date().isoformat()
        )

    def dataset_card(ds) -> dict:
        m = dict(ds.meta)
        m.pop("contracts", None)
        try:
            m["data_through"] = ds.db.scalar("SELECT MAX(year_month) FROM kpi_monthly")
        except Exception:
            m["data_through"] = None
        m["primary"] = ds is registry.primary
        return m

    @r.get("/datasets")
    def list_datasets():
        """The datasets this installation holds (simulated and, when built, real). Any signed-in user."""
        return {"default": registry.primary.id, "datasets": [dataset_card(d) for d in registry.all()]}

    @r.get("/data/status")
    def data_status():
        """What data is being served and whether a refresh is running (any signed-in user)."""
        lo, hi = live.bounds()
        return {"dataset": dataset_card(registry.current()), "run_id": db.info.get("run_id"), "published_at": db.info.get("published_at"), "monitoring_status": db.info.get("monitoring_status"),
                "engine": db.engine, "date_min": lo.date().isoformat(), "date_max": hi.date().isoformat(),
                "data_through": hi.date().isoformat(), "refresh": job.status()}  # fmt: skip

    # ---------------------------------------------------------------- summary
    def headlines(rg: Range) -> list[S.Headline]:
        return memo(("headlines", rg.ym), lambda: _headlines(rg))

    def headlines_all() -> list[S.Headline]:
        return headlines(Range(None, None))

    def hidden_kpis() -> set:
        """KPIs this dataset cannot support: no value in any month (Olist has no tickets or NPS), or named in its dataset card
        (Olist records no returns, so a 0% return rate would be a false claim)."""

        def build():
            have = {
                x["kpi"]
                for x in db.rows("SELECT DISTINCT kpi FROM kpi_monthly WHERE dimension='overall' AND value IS NOT NULL")
            }
            allk = {x["kpi"] for x in db.rows("SELECT kpi FROM dim_kpi")}
            return (allk - have) | set(registry.current().meta.get("unavailable_kpis") or [])

        return memo("hidden_kpis", build)

    def _headlines(rg: Range) -> list[S.Headline]:
        month = latest_month()
        _, end_ym = rg.ym
        if end_ym:
            month = min(month, end_ym)
        start_ym, _ = rg.ym
        out = []
        skip = hidden_kpis()
        for m in db.rows("SELECT kpi, label, unit, good_direction FROM dim_kpi ORDER BY kpi_id"):
            if m["kpi"] in skip:
                continue
            series = db.rows(
                "SELECT year_month, value FROM kpi_monthly WHERE kpi=? AND dimension='overall' AND member='All' AND year_month<=? ORDER BY year_month",
                [m["kpi"], month],
            )
            known = [
                s for s in series if s["value"] is not None
            ]  # a KPI may lag (90-day repeat needs 90 days to mature)
            if not known:
                out.append(
                    S.Headline(
                        **m, latest_month=month, value=None, previous=None, change=None, status="unknown", spark=[]
                    )
                )
                continue
            cur, prev = known[-1]["value"], (known[-2]["value"] if len(known) > 1 else None)
            change = None if cur is None or prev is None else cur - prev
            status = "unknown"
            if change is not None:
                if abs(change) <= 0.01 * abs(prev if prev else 1):
                    status = "flat"
                else:
                    status = "better" if (change > 0) == (m["good_direction"] == "up") else "worse"
            inside = [s["value"] for s in known if not start_ym or s["year_month"] >= start_ym]
            out.append(S.Headline(**m, latest_month=known[-1]["year_month"], value=cur, previous=prev, change=change, status=status,
                                  spark=(inside if len(inside) >= 2 else [s["value"] for s in known[-6:]])[-12:]))  # fmt: skip
        return out

    @r.get("/summary", response_model=S.Summary)
    def summary(request: Request, rg: Range = Depends(rng)):
        themes = scoped(request)
        use_live = rg.given or themes is not None
        counts = {s: 0 for s in STATUSES}
        for t, row in store.all().items():
            if themes is None or t in themes:
                counts[row["status"]] += 1
        counts["pending"] = (
            (len(themes) if themes is not None else len(live.themes)) - counts["in_process"] - counts["resolved"]
        )
        if not use_live:
            sent = db.rows("SELECT sentiment, COUNT(*) AS n FROM fact_feedback_nlp GROUP BY 1")
            total = sum(x["n"] for x in sent) or 1
            share = {x["sentiment"]: round(x["n"] / total * 100, 1) for x in sent}
            rows_n = int(sum(x["n"] for x in sent))
            rar = float(db.scalar("SELECT COALESCE(SUM(rar_annual),0) FROM revenue_at_risk"))
            urgent = int(
                (
                    db.one("SELECT COALESCE(SUM(CASE WHEN urgent THEN 1 ELSE 0 END),0) AS u FROM recommendations")
                    or {"u": 0}
                )["u"]
            )
            end = db.scalar("SELECT MAX(date) FROM v_feedback_enriched")
            q = ("SELECT COUNT(*) FROM emerging_alerts WHERE alert_date > CAST(CAST(? AS DATE) - 90 AS VARCHAR)" if db.engine == "duckdb"
                 else "SELECT COUNT(*) FROM emerging_alerts WHERE alert_date > date(?, '-90 day')")  # fmt: skip
            n_alerts = int(db.scalar(q, [end]) or 0)
            top = db.one("SELECT label FROM priority_scores ORDER BY rank LIMIT 1")
            top_label = top["label"] if top else None
            lo, hi = live.bounds()
            win = (lo, hi)
        else:
            c = live.compute(rg.start, rg.end)
            win = (c["start"], c["end"])
            d = live.window(c["start"], c["end"], themes)
            total = len(d) or 1
            share = {k: round(float(v) / total * 100, 1) for k, v in d["sentiment"].value_counts().items()}
            rows_n = int(len(d))
            prio, risk = prio_frames(request, rg)
            rar = float(risk["rar_annual"].sum()) if len(risk) else 0.0
            recs = live.recommendations(c["start"], c["end"], themes)
            urgent = int(recs["urgent"].sum()) if len(recs) else 0
            n_alerts = int(len(live.alerts(c["start"], c["end"], themes)))
            top_label = prio.iloc[0]["label"] if len(prio) and prio.iloc[0]["priority_score"] > 0 else None
            end = c["end"]
        return S.Summary(data_through=str(end)[:10], feedback_rows=rows_n, sentiment_share=share, revenue_at_risk_total=rar,
                         urgent_recommendations=urgent, alerts_last_90d=n_alerts, alerts_in_window=n_alerts, top_priority=top_label,
                         headlines=[] if themes is not None else headlines(rg), department=who(request).get("department"),
                         issue_counts=counts, window_start=win[0].date().isoformat(), window_end=win[1].date().isoformat())  # fmt: skip

    # ---------------------------------------------------------------- KPIs (company-wide scope)
    @r.get("/kpis", response_model=list[S.KpiMeta])
    def kpis():
        return memo("kpi_meta", _kpi_meta)

    def _kpi_meta() -> list[S.KpiMeta]:
        out, skip = [], hidden_kpis()
        for m in db.rows("SELECT kpi, label, unit, good_direction FROM dim_kpi ORDER BY kpi_id"):
            if m["kpi"] in skip:
                continue
            dims = [
                x["dimension"]
                for x in db.rows("SELECT DISTINCT dimension FROM kpi_monthly WHERE kpi=? ORDER BY 1", [m["kpi"]])
            ]
            out.append(S.KpiMeta(**m, dimensions=dims))
        return out

    @r.get("/kpis/{kpi}", response_model=S.KpiSeries)
    def kpi_series(kpi: str, dimension: str = "overall", member: str = "All", rg: Range = Depends(rng)):
        if dimension not in KPI_DIMENSIONS:
            raise HTTPException(422, f"dimension must be one of {sorted(KPI_DIMENSIONS)}")
        meta = db.one("SELECT kpi, label, unit FROM dim_kpi WHERE kpi=?", [kpi])
        if not meta:
            raise HTTPException(404, f"unknown KPI {kpi}")
        sql, p = (
            "SELECT year_month, value, n, suppressed FROM kpi_monthly WHERE kpi=? AND dimension=? AND member=?",
            [kpi, dimension, member],
        )
        lo, hi = rg.ym
        if lo:
            sql, p = sql + " AND year_month >= ?", p + [lo]
        if hi:
            sql, p = sql + " AND year_month <= ?", p + [hi]
        pts = db.rows(sql + " ORDER BY year_month", p)
        if not pts and not rg.given:
            raise HTTPException(404, f"no data for {kpi} / {dimension} / {member}")
        return S.KpiSeries(kpi=kpi, label=meta["label"], unit=meta["unit"], dimension=dimension, member=member,
                           points=[S.Point(year_month=x["year_month"], value=x["value"], n=int(x["n"]), suppressed=bool(x["suppressed"])) for x in pts])  # fmt: skip

    @r.get("/kpis/{kpi}/members")
    def kpi_members(kpi: str, dimension: str):
        if dimension not in KPI_DIMENSIONS:
            raise HTTPException(422, "unknown dimension")
        return [
            x["member"]
            for x in db.rows(
                "SELECT DISTINCT member FROM kpi_monthly WHERE kpi=? AND dimension=? ORDER BY 1", [kpi, dimension]
            )
        ]

    # ---------------------------------------------------------------- themes
    @r.get("/themes", response_model=list[S.ThemeRow])
    def themes(
        request: Request, months: int = Query(3, ge=1, le=12), polarity: str | None = None, rg: Range = Depends(rng)
    ):
        allowed = scoped(request)
        ms = [
            x["year_month"]
            for x in db.rows(
                "SELECT DISTINCT year_month FROM theme_monthly WHERE dimension='overall' AND suppressed=0 ORDER BY 1"
            )
        ]
        if rg.given:
            lo, hi = rg.ym
            cur = [m for m in ms if (not lo or m >= lo) and (not hi or m <= hi)]
            if not cur:
                raise HTTPException(404, "no complete months of data in that range; widen it")
            first = ms.index(cur[0])
            prev = ms[max(0, first - len(cur)) : first]
        else:
            if len(ms) < months:
                raise HTTPException(503, "not enough months of data")
            cur, prev = ms[-months:], ms[-2 * months : -months]

        def agg(window):
            if not window:
                return {}, 0
            ph = _ph(len(window))
            rows = db.rows(
                f"SELECT theme, SUM(mentions) AS m FROM theme_monthly WHERE dimension='overall' AND year_month IN ({ph}) GROUP BY theme",
                window,
            )  # noqa: S608
            tot = db.scalar(
                f"SELECT SUM(total) FROM (SELECT DISTINCT year_month, total FROM theme_monthly WHERE dimension='overall' AND year_month IN ({ph}))",
                window,
            )  # noqa: S608
            return {x["theme"]: x["m"] for x in rows}, float(tot or 0)

        (c, ct), (p, pt) = agg(cur), agg(prev)
        out = []
        for th, spec in tx.items():
            if (polarity and spec["polarity"] != polarity) or (allowed is not None and th not in allowed):
                continue
            share = c.get(th, 0) / ct * 100 if ct else 0.0
            pshare = p.get(th, 0) / pt * 100 if pt else None
            out.append(S.ThemeRow(theme=th, label=spec["label"], issue_category=spec["issue_category"], polarity=spec["polarity"],
                                  mentions=int(c.get(th, 0)), share_pct=round(share, 2),
                                  previous_share_pct=None if pshare is None else round(pshare, 2),
                                  momentum=round(share / pshare, 2) if pshare else None))  # fmt: skip
        return sorted(out, key=lambda x: -x.share_pct)

    @r.get("/themes/{theme}/trend", response_model=list[S.ThemePoint])
    def theme_trend(
        theme: str, request: Request, dimension: str = "overall", member: str = "All", rg: Range = Depends(rng)
    ):
        if theme not in tx:
            raise HTTPException(404, f"unknown theme {theme}")
        need_theme(request, theme)
        if dimension not in THEME_DIMENSIONS:
            raise HTTPException(422, f"dimension must be one of {sorted(THEME_DIMENSIONS)}")
        sql, p = (
            "SELECT year_month, share, mentions, suppressed FROM theme_monthly WHERE theme=? AND dimension=? AND member=?",
            [theme, dimension, member],
        )
        lo, hi = rg.ym
        if lo:
            sql, p = sql + " AND year_month >= ?", p + [lo]
        if hi:
            sql, p = sql + " AND year_month <= ?", p + [hi]
        rows = db.rows(sql + " ORDER BY year_month", p)
        return [S.ThemePoint(year_month=x["year_month"], share_pct=None if x["share"] is None else round(x["share"] * 100, 2),
                             mentions=int(x["mentions"]), suppressed=bool(x["suppressed"])) for x in rows]  # fmt: skip

    # ---------------------------------------------------------------- intelligence
    @r.get("/priorities")
    def priorities(request: Request, rg: Range = Depends(rng)):
        prio, _ = prio_frames(request, rg)
        return with_dept(_records(prio))

    @r.get("/risk")
    def risk(request: Request, rg: Range = Depends(rng)):
        _, rk = prio_frames(request, rg)
        return with_dept(_records(rk.sort_values("rar_annual", ascending=False)))

    @r.get("/risk/segments")
    def risk_segments(rg: Range = Depends(rng)):
        if rg.given:
            seg = live.compute(rg.start, rg.end)["seg"]
            if not len(seg):
                return []
            return _records(
                seg.groupby("segment", as_index=False)[["rar_annual", "orders_per_month"]]
                .sum()
                .sort_values("rar_annual", ascending=False)
            )
        return db.rows(
            "SELECT segment, SUM(rar_annual) AS rar_annual, SUM(orders_per_month) AS orders_per_month FROM revenue_at_risk_segment GROUP BY segment ORDER BY rar_annual DESC"
        )

    @r.get("/alerts")
    def alerts(request: Request, theme: str | None = None, since: str | None = None, min_observed: int = Query(0, ge=0),
               limit: int = Query(200, ge=1, le=1000), rg: Range = Depends(rng)):  # fmt: skip
        if theme:
            need_theme(request, theme)
        sql = "SELECT a.*, COALESCE(pr.label, a.theme) AS label FROM emerging_alerts a LEFT JOIN priority_scores pr ON pr.theme = a.theme WHERE a.observed >= ?"
        p: list = [min_observed]
        if theme:
            sql, p = sql + " AND a.theme = ?", p + [theme]
        if since:
            sql, p = sql + " AND a.alert_date >= ?", p + [since]
        s, e = rg.iso()
        if s:
            sql, p = sql + " AND a.alert_date >= ?", p + [s]
        if e:
            sql, p = sql + " AND a.alert_date <= ?", p + [e]
        allowed = scoped(request)
        if allowed is not None:
            sql, p = sql + f" AND a.theme IN ({_ph(len(allowed))})", p + list(allowed)
        return with_dept(db.rows(sql + " ORDER BY a.alert_date DESC, a.min_p LIMIT ?", p + [limit]))

    def rec_rows(request: Request, rg: Range) -> list[dict]:
        allowed = scoped(request)
        if rg.given or allowed is not None:
            c = live.compute(rg.start, rg.end)
            df = live.recommendations(c["start"], c["end"], allowed)
            rows = _records(df)
        else:
            rows = db.rows("SELECT * FROM recommendations ORDER BY rank")
        can_read_text = "text" in who(request).get("scopes", [])
        st = store.all()
        for x in rows:
            x["verbatims"] = [v for v in (x.get("verbatims") or "").split(" || ") if v] if can_read_text else []
            x["urgent"] = bool(x["urgent"])
            x["status"] = st.get(x["theme"], {}).get("status", "pending")
            x["department"] = department_of(x["theme"])
        return rows

    @r.get("/recommendations")
    def recommendations(request: Request, rg: Range = Depends(rng)):
        return rec_rows(request, rg)

    @r.get("/segments")
    def segments(rg: Range = Depends(rng)):
        if not rg.given:
            rfm = db.rows(
                "SELECT rfm_segment AS segment, COUNT(*) AS customers, ROUND(AVG(aov),0) AS aov, ROUND(AVG(orders),1) AS orders, ROUND(SUM(net_revenue),0) AS revenue, ROUND(AVG(recency_days),0) AS recency_days FROM customer_segments GROUP BY 1 ORDER BY revenue DESC"
            )
            clu = db.rows(
                "SELECT cluster_label AS segment, COUNT(*) AS customers, ROUND(AVG(aov),0) AS aov, ROUND(AVG(orders),1) AS orders, ROUND(SUM(net_revenue),0) AS revenue, ROUND(AVG(return_rate)*100,1) AS return_rate_pct FROM customer_segments GROUP BY 1 ORDER BY revenue DESC"
            )
            return {"rfm": rfm, "clusters": clu}
        lo, hi = live.bounds()
        s, e = (rg.start or lo).date().isoformat(), (rg.end or hi).date().isoformat()
        win = ("WITH w AS (SELECT o.customer_key, COUNT(*) AS n, SUM(o.net_revenue) AS rev, SUM(o.order_value) AS ov FROM fact_orders o "
               "JOIN dim_date d ON d.date_key = o.date_key WHERE d.date >= ? AND d.date <= ? GROUP BY o.customer_key) ")  # fmt: skip
        rfm = db.rows(win + "SELECT s.rfm_segment AS segment, COUNT(*) AS customers, ROUND(SUM(w.ov) * 1.0 / SUM(w.n), 0) AS aov, ROUND(AVG(w.n), 1) AS orders, "
                      "ROUND(SUM(w.rev), 0) AS revenue, ROUND(AVG(s.recency_days), 0) AS recency_days FROM w JOIN customer_segments s ON s.customer_key = w.customer_key GROUP BY 1 ORDER BY revenue DESC", [s, e])  # fmt: skip
        clu = db.rows(win + "SELECT s.cluster_label AS segment, COUNT(*) AS customers, ROUND(SUM(w.ov) * 1.0 / SUM(w.n), 0) AS aov, ROUND(AVG(w.n), 1) AS orders, "
                      "ROUND(SUM(w.rev), 0) AS revenue, ROUND(AVG(s.return_rate) * 100, 1) AS return_rate_pct FROM w JOIN customer_segments s ON s.customer_key = w.customer_key GROUP BY 1 ORDER BY revenue DESC", [s, e])  # fmt: skip
        return {"rfm": rfm, "clusters": clu}

    # ---------------------------------------------------------------- decision logic (causal, what-if, forecast, root causes, quotes)
    def have(*names: str) -> bool:
        return set(names) <= db.tables()

    def risk_basis() -> str:
        from ..intelligence import risk as _risk

        return _risk.risk_mode()

    def label_join(table: str) -> str:
        return f"SELECT t.*, COALESCE(pr.label, t.theme) AS label FROM {table} t LEFT JOIN priority_scores pr ON pr.theme = t.theme"

    def scoped_rows(
        sql: str, request: Request, params: list | None = None, col: str = "t.theme", order: str = ""
    ) -> list[dict]:
        allowed, p = scoped(request), list(params or [])
        where = ""
        if allowed is not None:
            where = (
                f" WHERE {col} IN ({_ph(len(allowed))})"
                if " WHERE " not in sql
                else f" AND {col} IN ({_ph(len(allowed))})"
            )
            p += list(allowed)
        return db.rows(sql + where + order, p)

    @r.get("/decision/causal")
    def decision_causal(request: Request):
        if not have("causal_effects"):
            return {
                "available": False,
                "basis": risk_basis(),
                "rows": [],
                "reason": "run the pipeline again to build the causal table",
            }
        rows = scoped_rows(label_join("causal_effects"), request, order=" ORDER BY t.effect DESC")
        return {"available": True, "basis": risk_basis(), "rows": with_dept(rows)}

    def _whatif_inputs(theme: str) -> dict:
        rk = db.one("SELECT orders_per_month, avg_order_revenue FROM revenue_at_risk WHERE theme = ?", [theme])
        if rk is None:
            raise HTTPException(404, "unknown theme")
        ce = (
            db.one("SELECT effect, ci_low, ci_high FROM causal_effects WHERE theme = ?", [theme])
            if have("causal_effects")
            else None
        )
        return {"theme": theme, "label": label(theme), "orders_per_month": rk["orders_per_month"], "avg_order_revenue": rk["avg_order_revenue"],
                "effect": (ce or {}).get("effect"), "ci_low": (ce or {}).get("ci_low"), "ci_high": (ce or {}).get("ci_high"),
                "exposure_mode": risk_basis() == "exposure"}  # fmt: skip

    @r.get("/decision/whatif")
    def decision_whatif(request: Request, theme: str, fix: float = Query(0.5, ge=0, le=1), reach: float = Query(1.0, ge=1, le=10),
                        cost: float | None = Query(None, ge=0)):  # fmt: skip
        from ..decision import whatif as _whatif

        need_theme(request, theme)
        i = _whatif_inputs(theme)
        out = _whatif.simulate(i["effect"], i["ci_low"], i["ci_high"], float(i["orders_per_month"] or 0), 6, float(i["avg_order_revenue"] or 0),
                               fix, reach, cost, exposure_mode=i["exposure_mode"])  # fmt: skip
        return {
            **out,
            "theme": theme,
            "label": i["label"],
            "inputs": {k: i[k] for k in ("orders_per_month", "avg_order_revenue", "effect", "ci_low", "ci_high")},
        }

    @r.get("/decision/whatif/rank")
    def decision_whatif_rank(
        request: Request, fix: float = Query(0.5, ge=0, le=1), reach: float = Query(1.0, ge=1, le=10)
    ):
        from ..decision import whatif as _whatif

        allowed = scoped(request)
        themes = [x["theme"] for x in db.rows("SELECT theme FROM revenue_at_risk")]
        rows = [_whatif_inputs(t) for t in themes if allowed is None or t in allowed]
        return _whatif.rank_fixes(rows, fix, reach)

    @r.get("/decision/forecast")
    def decision_forecast(request: Request):
        if not have("theme_forecast"):
            return {"available": False, "rows": []}
        return {
            "available": True,
            "rows": with_dept(scoped_rows(label_join("theme_forecast"), request, order=" ORDER BY t.change_pct DESC")),
        }

    @r.get("/decision/forecast/series")
    def decision_forecast_series(request: Request, theme: str):
        need_theme(request, theme)
        if not have("theme_forecast_series"):
            return []
        return db.rows(
            "SELECT week_start, kind, value, lo, hi FROM theme_forecast_series WHERE theme = ? ORDER BY week_start",
            [theme],
        )

    @r.get("/decision/rootcauses")
    def decision_rootcauses(request: Request, theme: str | None = None):
        from ..decision.rootcause import sentence

        if theme:
            need_theme(request, theme)
        if not have("root_causes"):
            return {"available": False, "rows": []}
        sql, p = label_join("root_causes"), []
        if theme:
            sql, p = sql + " WHERE t.theme = ?", [theme]
        rows = scoped_rows(sql, request, p, order=" ORDER BY t.theme, t.excess DESC")
        for x in rows:
            x["sentence"] = sentence(pd.Series(x))
        return {"available": True, "rows": with_dept(rows)}

    def _quote_index():
        from ..decision import quotes as _quotes

        return memo("quote_index", lambda: _quotes.load_index(db, db.run_dir()))

    @r.get("/decision/quotes")
    def decision_quotes(request: Request, q: str | None = Query(None, max_length=200), theme: str | None = None, sentiment: str | None = None,
                        region: str | None = None, channel: str | None = None, category: str | None = None, language: str | None = None,
                        since: str | None = None, until: str | None = None, k: int = Query(5, ge=1, le=15)):  # fmt: skip
        if theme:
            need_theme(request, theme)
        return _quote_index().find(q, theme=theme, sentiment=sentiment, region=region, channel=channel, category=category, language=language,
                                   since=since, until=until, allowed_themes=scoped(request), k=k)  # fmt: skip

    # ---------------------------------------------------------------- ask your data
    def _ask_vocab():
        from ..ask import Vocab

        def build():
            kp = {
                m["kpi"]: m["label"] for m in db.rows("SELECT kpi, label FROM dim_kpi") if m["kpi"] not in hidden_kpis()
            }
            dl = dimension_lists()
            return Vocab(
                themes=tx,
                kpis=kp,
                members={"region": dl["regions"], "channel": dl["channels"], "category": dl["categories"]},
            )

        return memo("ask_vocab", build)

    @r.get("/ask")
    def ask(request: Request, q: str = Query(..., min_length=2, max_length=300)):
        from ..ask import answer as _answer
        from ..ask import understand as _understand
        from ..ask.answer import Ctx

        plan = _understand(q, _ask_vocab())
        ctx = Ctx(db=db, tx=tx, allowed=scoped(request), scopes=who(request).get("scopes", []), risk_basis=risk_basis(),
                  sym=registry.current().meta.get("currency_symbol", "\u20b9"), quote_index=_quote_index,
                  impact=lambda: impact_rows(request))  # fmt: skip
        out = _answer(plan, ctx)
        out["question"] = plan.question
        return out

    # ---------------------------------------------------------------- verbatims
    @r.get("/feedback", response_model=S.FeedbackPage)
    def feedback(request: Request, theme: str | None = None, sentiment: str | None = None, region: str | None = None, channel: str | None = None,
                 category: str | None = None, language: str | None = None, month: str | None = None, q: str | None = Query(None, max_length=80),
                 limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0), rg: Range = Depends(rng)):  # fmt: skip
        if theme:
            need_theme(request, theme)
        where, p = ["1=1"], []
        for col, val in (("n.theme", theme), ("n.sentiment", sentiment), ("e.region", region), ("e.channel", channel),
                         ("e.category", category), ("e.language", language), ("e.year_month", month)):  # fmt: skip
            if val:
                where.append(f"{col} = ?")
                p.append(val)
        s, e = rg.iso()
        if s:
            where.append("e.date >= ?")
            p.append(s)
        if e:
            where.append("e.date <= ?")
            p.append(e)
        allowed = scoped(request)
        if allowed is not None:
            where.append(f"n.theme IN ({_ph(len(allowed))})")
            p += list(allowed)
        if q:
            where.append("LOWER(e.feedback_text) LIKE ?")
            p.append(f"%{q.lower()}%")
        base = (
            "FROM v_feedback_enriched e JOIN fact_feedback_nlp n ON n.feedback_id = e.feedback_id WHERE "
            + " AND ".join(where)
        )
        total = int(db.scalar("SELECT COUNT(*) " + base, p) or 0)
        rows = db.rows(
            "SELECT e.feedback_id, e.date, e.source, e.language, e.region, e.channel, e.category, n.sentiment, n.sentiment_conf, n.theme, e.rating, e.feedback_text AS text "
            + base
            + " ORDER BY e.date DESC, e.feedback_id LIMIT ? OFFSET ?",
            p + [limit, offset],
        )  # noqa: S608
        items = [S.FeedbackItem(**{**x, "date": str(x["date"])[:10], "theme_label": label(x["theme"])}) for x in rows]
        return S.FeedbackPage(total=total, limit=limit, offset=offset, items=items)

    # ---------------------------------------------------------------- issues (status tracking)
    def issue_rows(request: Request, rg: Range) -> list[dict]:
        allowed = scoped(request)
        prio, _ = prio_frames(request, rg)
        st = store.all()
        scopes = who(request).get("scopes", [])
        mine = who(request).get("department")
        out = []
        for x in _records(prio):
            th = x["theme"]
            a = actions.get(th, {})
            s = st.get(th, {})
            dept = a.get("department")
            out.append({**x, "department": dept, "owner": a.get("owner"), "action": a.get("action"), "success_metric": a.get("metric"),
                        "status": s.get("status", "pending"), "status_label": LABELS[s.get("status", "pending")],
                        "updated_by": s.get("updated_by_name"), "updated_at": s.get("updated_at"), "note": s.get("note") or "",
                        "resolved_by": s.get("resolved_by_name"), "resolved_at": s.get("resolved_at"),
                        "can_edit": "resolve" in scopes and (allowed is None and mine is None or dept == mine)})  # fmt: skip
        return out

    @r.get("/issues")
    def issues(request: Request, rg: Range = Depends(rng)):
        return issue_rows(request, rg)

    @r.get("/issues/history")
    def issue_history(request: Request, theme: str | None = None, limit: int = Query(100, ge=1, le=500)):
        allowed = scoped(request)
        if theme:
            need_theme(request, theme)
        rows = store.history(themes=allowed, theme=theme, limit=limit)
        for x in rows:
            x["label"] = label(x["theme"])
            x["status_label"] = LABELS.get(x["new_status"], x["new_status"])
        return rows

    @r.post("/issues/{theme}/status")
    def set_issue_status(theme: str, body: StatusIn, request: Request):
        p = who(request)
        if theme not in actions:
            raise HTTPException(404, f"unknown issue {theme}")
        if "resolve" not in p.get("scopes", []):
            raise HTTPException(403, "only department heads can change an issue's status")
        if p.get("department") and department_of(theme) != p["department"]:
            raise HTTPException(403, "that issue belongs to another department")
        if body.status not in STATUSES:
            raise HTTPException(422, f"status must be one of {list(STATUSES)}")
        try:
            row = store.set_status(
                theme,
                body.status,
                p.get("name", "?"),
                p.get("full_name") or p.get("name", "?"),
                department_of(theme),
                body.note,
                body.effective_date,
            )
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        return {**row, "status_label": LABELS[row["status"]], "label": label(theme), "department": department_of(theme)}

    # ---------------------------------------------------------------- did the fix work?
    def impact_rows(request: Request) -> list[dict]:
        from ..decision import impact as _impact

        allowed = scoped(request)
        sts = {
            t: s["status"]
            for t, s in store.all().items()
            if s["status"] in ("in_process", "resolved") and (allowed is None or t in allowed)
        }
        if not sts or "fact_feedback_nlp" not in db.tables():
            return []
        data_end = db.scalar("SELECT MAX(date) FROM v_feedback_enriched")
        rows = _impact.run(db.rows, tx, store.timeline, sts, data_end)
        for x in rows:
            x["department"] = department_of(x["theme"])
        return rows

    @r.get("/decision/impact")
    def decision_impact(request: Request, theme: str | None = None):
        if theme:
            need_theme(request, theme)
        rows = impact_rows(request)
        return [x for x in rows if not theme or x["theme"] == theme]

    # ---------------------------------------------------------------- export
    @r.get("/export/{table}.csv")
    def export(table: str, rg: Range = Depends(rng)):
        if table not in EXPORTABLE:
            raise HTTPException(404, f"cannot export {table}; choose from {sorted(EXPORTABLE)}")
        lo, hi = rg.ym
        s, e = rg.iso()
        if rg.given and table in {"priority_scores", "revenue_at_risk", "recommendations", "revenue_at_risk_segment"}:
            c = live.compute(rg.start, rg.end)
            df = {"priority_scores": c["prio"].drop(columns=["mentions"]), "revenue_at_risk": c["risk"], "revenue_at_risk_segment": c["seg"],
                  "recommendations": live.recommendations(c["start"], c["end"])}[table]  # fmt: skip
        else:
            sql, p, where = f"SELECT * FROM {table}", [], []  # noqa: S608 - table is whitelisted
            if table == "emerging_alerts":
                col = "alert_date"
                where += [f"{col} >= ?"] * bool(s) + [f"{col} <= ?"] * bool(e)
                p += [v for v in (s, e) if v]
            elif table in ("theme_monthly", "kpi_monthly"):
                where += ["year_month >= ?"] * bool(lo) + ["year_month <= ?"] * bool(hi)
                p += [v for v in (lo, hi) if v]
            df = pd.DataFrame(db.rows(sql + (" WHERE " + " AND ".join(where) if where else ""), p))
        buf = io.StringIO()
        df.to_csv(buf, index=False)
        return Response(
            buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={table}.csv"}
        )

    # ---------------------------------------------------------------- admin
    def _tail(path: Path, n: int) -> list[dict]:
        if not path.exists():
            return []
        out = []
        for line in path.read_text(encoding="utf-8").splitlines()[-n:]:
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
        return out[::-1]

    @r.post("/admin/refresh", status_code=202)
    def admin_refresh(request: Request):
        """Bring the data up to now: regenerate the feed through this moment and run the pipeline (admins only)."""
        try:
            return job.start(who(request).get("name", "?"))
        except RuntimeError as err:
            raise HTTPException(409, str(err)) from err

    @r.get("/admin/monitoring")
    def admin_monitoring():
        rd = db.run_dir()
        f = rd / "monitoring.json" if rd else None
        if not f or not f.exists():
            raise HTTPException(404, "no monitoring report for the data being served")
        return json.loads(f.read_text(encoding="utf-8"))

    @r.get("/admin/benchmark/india")
    def admin_benchmark_india():
        """The real Indian-language sentiment benchmark (python -m voicesageai.realdata india), shared by all datasets."""
        f = (
            Path(os.environ.get("VOICESAGE_BENCHMARK") or root.parent / "data_real" / "india_benchmark")
            / "benchmark.json"
        )
        if not f.exists():
            raise HTTPException(404, "not run yet: python -m voicesageai.realdata india")
        return json.loads(f.read_text(encoding="utf-8"))

    @r.get("/admin/runs")
    def admin_runs(limit: int = Query(50, ge=1, le=500)):
        return {"serving": db.info or {"warehouse": str(db.warehouse)}, "events": _tail(root / "ops.log", limit),
                "history": _tail(root / "monitoring" / "history.jsonl", 20)}  # fmt: skip

    @r.get("/admin/audit")
    def admin_audit(limit: int = Query(100, ge=1, le=1000)):
        return _tail(audit_file, limit)

    @r.get("/admin/directory")
    def directory():
        """Roles an admin can assign and the departments with their themes (for the user form)."""
        return {
            "roles": role_options(),
            "departments": [
                {"name": d, "themes": [{"theme": t, "label": label(t)} for t in themes_of(d)]} for d in departments()
            ],
        }

    def _user_view(u: dict) -> dict:
        from ..org import role_label

        return {**u, "role_label": role_label(u["role"])}

    @r.get("/admin/users")
    def admin_users():
        return [_user_view(u) for u in usermod.list_users(users_file)]

    def _need_login_mode(request: Request) -> None:
        if who(request).get("role") == "open":
            raise HTTPException(409, "the API is running without sign-in; create the first admin from the command line "
                                     "(python -m voicesageai.ops.users create --username <name> --role admin), then restart")  # fmt: skip

    @r.post("/admin/users", status_code=201)
    def admin_create_user(body: NewUser, request: Request):
        _need_login_mode(request)
        try:
            u = usermod.create_user(
                users_file,
                body.username,
                body.role,
                body.password,
                body.department,
                body.full_name,
                created_by=who(request).get("name"),
            )
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        return _user_view(u)

    @r.patch("/admin/users/{username}")
    def admin_update_user(username: str, body: UserPatch, request: Request):
        _need_login_mode(request)
        me_name = who(request).get("name")
        if username.strip().lower() == me_name and (
            body.disabled or (body.role and body.role != who(request).get("role"))
        ):
            raise HTTPException(409, "you cannot disable or change the role of your own account; ask another admin")
        try:
            u = usermod.update_user(users_file, username, role=body.role, department=body.department, full_name=body.full_name,
                                    disabled=body.disabled, password=body.password)  # fmt: skip
        except ValueError as err:
            raise HTTPException(422, str(err)) from err
        if u is None:
            raise HTTPException(404, "no such user")
        return _user_view(u)

    app.include_router(r)
    static = Path(static_dir) if static_dir else PROJECT_ROOT / "dashboard" / "dist"
    if static.exists():
        app.mount("/", DashboardFiles(directory=static, html=True), name="dashboard")
    app.state.db = db
    app.state.keyring = keyring
    app.state.issues = store
    app.state.live = live
    app.state.refresh = job
    app.state.registry = registry
    if warm:
        threading.Thread(target=warm_up, name="voicesage-warm", daemon=True).start()
    return app

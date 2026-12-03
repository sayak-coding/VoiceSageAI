import re

import pandas as pd
import pytest

pytest.importorskip("sklearn")
pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from voicesageai import pipeline  # noqa: E402
from voicesageai.api import create_app  # noqa: E402
from voicesageai.generator.cli import write  # noqa: E402
from voicesageai.generator.config import GeneratorConfig  # noqa: E402
from voicesageai.nlp.annotate import make_annotations  # noqa: E402


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    feed = tmp_path_factory.mktemp("feed")
    write(GeneratorConfig(scale="default", seed=42, dirty_rate=0.02), feed)
    out = tmp_path_factory.mktemp("out")
    (out / "annotations").mkdir()
    labels = pd.read_csv(feed / "ground_truth" / "feedback_labels.csv")
    make_annotations(labels, n=4000, noise=0.04, seed=42).to_csv(out / "annotations" / "annotations.csv", index=False)
    pipeline.run(
        feed / "raw", out, feed / "ground_truth", engine="sqlite", run_id="api"
    )  # also exercises the SQLite path
    static = tmp_path_factory.mktemp("static")
    (static / "index.html").write_text("<html><body>dashboard</body></html>", encoding="utf-8")
    app = create_app(out / "warehouse.sqlite", static_dir=static)
    return TestClient(app), app.state.db


def test_health_reports_complete_warehouse(api):
    c, _ = api
    h = c.get("/api/v1/health").json()
    assert h["status"] == "ok" and h["tables_missing"] == [] and h["engine"] == "sqlite"


def test_headline_kpi_equals_direct_computation_from_facts(api):
    """Exit criterion: each KPI shown equals the semantic-layer value, which equals the facts."""
    c, db = api
    s = c.get("/api/v1/summary").json()
    head = next(h for h in s["headlines"] if h["kpi"] == "avg_rating")
    direct = db.scalar(
        "SELECT AVG(rating) FROM v_feedback_enriched WHERE rating IS NOT NULL AND year_month = ?",
        [head["latest_month"]],
    )
    assert head["value"] == pytest.approx(direct, rel=1e-9)
    series = c.get("/api/v1/kpis/avg_rating").json()["points"]
    assert next(p for p in series if p["year_month"] == head["latest_month"])["value"] == pytest.approx(
        direct, rel=1e-9
    )
    assert len(s["headlines"]) >= 10 and s["feedback_rows"] > 10000 and s["top_priority"]


def test_lagging_kpi_uses_latest_available_month(api):
    c, _ = api
    s = c.get("/api/v1/summary").json()
    rep = next(h for h in s["headlines"] if h["kpi"] == "repeat_purchase_90d")
    assert rep["value"] is not None and rep["latest_month"] <= s["data_through"][:7]


def test_unknown_kpi_and_bad_dimension_are_rejected(api):
    c, _ = api
    assert c.get("/api/v1/kpis/nope").status_code == 404
    assert c.get("/api/v1/kpis/avg_rating", params={"dimension": "region; DROP TABLE kpi_monthly"}).status_code == 422
    assert c.get("/api/v1/themes/nope/trend").status_code == 404


def test_search_text_cannot_inject_sql(api):
    c, db = api
    r = c.get("/api/v1/feedback", params={"q": "x'; DROP TABLE fact_feedback_nlp; --"})
    assert r.status_code == 200 and r.json()["total"] == 0
    assert "fact_feedback_nlp" in db.tables()


def test_feedback_filters_pagination_and_limits(api):
    c, _ = api
    a = c.get("/api/v1/feedback", params={"theme": "app_crash", "limit": 5, "offset": 0}).json()
    b = c.get("/api/v1/feedback", params={"theme": "app_crash", "limit": 5, "offset": 5}).json()
    assert a["total"] > 10 and len(a["items"]) == 5
    assert all(i["theme"] == "app_crash" for i in a["items"])
    assert not {i["feedback_id"] for i in a["items"]} & {i["feedback_id"] for i in b["items"]}
    assert c.get("/api/v1/feedback", params={"limit": 101}).status_code == 422


def test_feedback_text_has_no_personal_data(api):
    c, _ = api
    items = c.get("/api/v1/feedback", params={"limit": 100}).json()["items"]
    text = " ".join(i["text"] for i in items)
    assert not re.search(r"[\w.]+@[\w-]+\.\w+", text) and not re.search(r"\b\d{10}\b", text)


def test_theme_shares_sum_to_one_hundred(api):
    c, _ = api
    rows = c.get("/api/v1/themes").json()
    assert sum(r["share_pct"] for r in rows) == pytest.approx(100, abs=0.5)
    assert c.get("/api/v1/themes", params={"polarity": "negative"}).json()[0]["polarity"] == "negative"


def test_intelligence_endpoints(api):
    c, _ = api
    pr = c.get("/api/v1/priorities").json()
    assert [p["rank"] for p in pr] == list(range(1, len(pr) + 1))
    assert all(r["label"] for r in c.get("/api/v1/risk").json())
    rec = c.get("/api/v1/recommendations").json()
    assert len(rec) == 10 and all(isinstance(r["verbatims"], list) and r["verbatims"] for r in rec)
    assert c.get("/api/v1/alerts", params={"min_observed": 8}).status_code == 200
    seg = c.get("/api/v1/segments").json()
    assert seg["rfm"] and seg["clusters"]


def test_export_is_whitelisted(api):
    c, _ = api
    r = c.get("/api/v1/export/priority_scores.csv")
    assert r.status_code == 200 and r.text.startswith("rank,theme")
    assert c.get("/api/v1/export/fact_orders.csv").status_code == 404
    assert c.get("/api/v1/export/dim_customer.csv").status_code == 404


def test_api_is_read_only_and_serves_the_dashboard(api):
    c, _ = api
    assert c.post("/api/v1/feedback", json={}).status_code == 405
    assert c.delete("/api/v1/priorities").status_code == 405
    r = c.get("/")
    assert r.status_code == 200 and "dashboard" in r.text


def test_missing_warehouse_fails_clearly(tmp_path):
    with pytest.raises(FileNotFoundError, match="run the pipeline"):
        create_app(tmp_path / "nope.duckdb")


def test_decision_endpoints(api):
    c, _ = api
    ca = c.get("/api/v1/decision/causal").json()
    assert ca["available"] and ca["rows"] and {"effect", "ci_low", "ci_high", "verdict"} <= set(ca["rows"][0])
    fc = c.get("/api/v1/decision/forecast").json()
    assert fc["available"] and fc["rows"]
    theme = next((x["theme"] for x in ca["rows"] if x.get("effect") is not None), ca["rows"][0]["theme"])
    w = c.get("/api/v1/decision/whatif", params={"theme": theme, "fix": 0.5}).json()
    w2 = c.get("/api/v1/decision/whatif", params={"theme": theme, "fix": 1.0}).json()
    assert w["theme"] == theme and "recovered_annual" in w
    assert w2["recovered_annual"]["mean"] >= w["recovered_annual"]["mean"]
    assert c.get("/api/v1/decision/whatif", params={"theme": "nope"}).status_code in (403, 404)
    assert isinstance(c.get("/api/v1/decision/whatif/rank").json(), (list, dict))
    ser = c.get("/api/v1/decision/forecast/series", params={"theme": theme}).json()
    assert isinstance(ser, list)
    rc = c.get("/api/v1/decision/rootcauses").json()
    assert rc["available"] and all("sentence" in x for x in rc["rows"])
    q = c.get("/api/v1/decision/quotes", params={"q": "late delivery", "k": 3}).json()
    assert q["quotes"] if isinstance(q, dict) and "quotes" in q else q is not None


def test_ask_endpoint_answers_and_shows_its_source(api):
    c, _ = api
    a = c.get("/api/v1/ask", params={"q": "What should we fix first?"}).json()
    assert a["intent"] == "priority" and a["source"] == ["priority_scores"] and a["answer"] and a["table"]["rows"]
    top = c.get("/api/v1/priorities").json()[0]["label"]
    assert top in a["answer"]
    r = c.get("/api/v1/ask", params={"q": "how much revenue is at risk from late delivery"}).json()
    assert r["intent"] == "risk" and "late delivery" in r["understood"].lower()
    w = c.get("/api/v1/ask", params={"q": "what if we fix half of late delivery"}).json()
    assert w["intent"] == "whatif" and "50%" in w["answer"]
    k = c.get("/api/v1/ask", params={"q": "what is the average rating this month"}).json()
    assert k["intent"] == "kpi" and k["source"] == ["kpi_monthly"]
    n = c.get("/api/v1/ask", params={"q": "blah blah"}).json()
    assert n["intent"] == "none" and n["suggestions"]
    assert c.get("/api/v1/ask", params={"q": "x"}).status_code == 422


def test_did_the_fix_work_endpoint_and_ask(api):
    from datetime import date, timedelta

    c, db = api
    end = date.fromisoformat(str(db.scalar("SELECT MAX(date) FROM v_feedback_enriched"))[:10])
    assert c.get("/api/v1/decision/impact").json() == []  # nothing marked yet
    a = c.get("/api/v1/ask", params={"q": "did fixing late delivery work"}).json()
    assert a["intent"] == "impact" and "not marked" in a["answer"]
    post = "/api/v1/issues/delivery_delay/status"
    assert c.post(post, json={"status": "in_process", "effective_date": "2999-01-01"}).status_code == 422
    assert c.post(post, json={"status": "in_process", "effective_date": "soon"}).status_code == 422
    assert (
        c.post(
            post, json={"status": "in_process", "effective_date": (end - timedelta(days=120)).isoformat()}
        ).status_code
        == 200
    )
    assert (
        c.post(post, json={"status": "resolved", "effective_date": (end - timedelta(days=90)).isoformat()}).status_code
        == 200
    )
    rows = c.get("/api/v1/decision/impact").json()
    r = next(x for x in rows if x["theme"] == "delivery_delay")
    assert r["verdict"] in {"improved", "worse", "no_clear_change", "too_few"} and r["weeks_after"] >= 3
    assert r["fix_start"] < r["fix_end"] and r["sentence"].startswith("Late delivery")
    assert c.get("/api/v1/decision/impact", params={"theme": "delivery_delay"}).json()[0]["theme"] == "delivery_delay"
    ask = c.get("/api/v1/ask", params={"q": "did fixing late delivery work"}).json()
    assert ask["intent"] == "impact" and ask["answer"].startswith("Late delivery") and ask["table"]["rows"]
    assert c.post(post, json={"status": "pending"}).status_code == 200  # leave the shared fixture as found

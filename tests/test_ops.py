import json
import shutil
import sqlite3
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from voicesageai.ops import keys as keymod
from voicesageai.ops import monitor, scheduler

CFG = monitor.load_config()


# ---------------------------------------------------------------- monitoring: unit tests
def test_psi_is_zero_for_identical_and_large_for_shifted_mixes():
    a = pd.Series(["en"] * 700 + ["hi"] * 300)
    assert monitor.psi(a, a.sample(frac=1, random_state=1)) < 0.001
    b = pd.Series(["en"] * 300 + ["hi"] * 700)
    assert monitor.psi(a, b) > 0.25


def test_freshness_flags_a_feed_that_stopped_and_stale_data_only_when_enforced():
    stopped = monitor.check_freshness({"orders": "2025-12-31", "tickets": "2025-12-30", "feedback": "2025-10-01"}, CFG)
    assert next(r for r in stopped if r["check"].startswith("source sync"))["status"] == "ALERT"
    ok = monitor.check_freshness({"orders": "2025-12-31", "tickets": "2025-12-31", "feedback": "2025-12-30"}, CFG)
    assert next(r for r in ok if r["check"].startswith("source sync"))["status"] == "OK"
    assert next(r for r in ok if r["check"].startswith("data age"))["status"] == "INFO"  # historic data not enforced
    strict = {**CFG, "freshness": {**CFG["freshness"], "check_wall_clock": True}}
    now = datetime(2026, 1, 20, tzinfo=timezone.utc)
    assert (
        next(
            r
            for r in monitor.check_freshness({"orders": "2025-12-31"}, strict, now)
            if r["check"].startswith("data age")
        )["status"]
        == "ALERT"
    )


def test_volume_check_compares_with_previous_run():
    weekly = pd.Series(np.full(20, 100.0))
    first = monitor.check_volume({"orders": 1000}, None, weekly, CFG)
    assert first[0]["status"] == "INFO"
    drop = monitor.check_volume({"orders": 400}, {"orders": 1000}, weekly, CFG)
    assert next(r for r in drop if r["check"].startswith("rows orders"))["status"] == "ALERT"
    steady = monitor.check_volume({"orders": 1020}, {"orders": 1000}, weekly, CFG)
    assert next(r for r in steady if r["check"].startswith("rows orders"))["status"] == "OK"
    spike = weekly.copy()
    spike.iloc[-2] = 200
    assert (
        next(
            r
            for r in monitor.check_volume({"orders": 1000}, {"orders": 1000}, spike, CFG)
            if r["check"].startswith("weekly")
        )["status"]
        == "WARN"
    )


def test_quality_check_uses_level_and_rise():
    r = monitor.check_quality({"orders": 1000}, {"orders": 120}, None, CFG)[0]
    assert r["status"] == "ALERT"
    r = monitor.check_quality({"orders": 1000}, {"orders": 40}, {"orders": 1.0}, CFG)[0]
    assert r["status"] == "WARN" and "+3.0 pts" in r["detail"]  # under the level threshold but up 3 points
    assert monitor.check_quality({"orders": 1000}, {"orders": 10}, {"orders": 1.0}, CFG)[0]["status"] == "OK"


def _frame(n_ref=600, n_rec=400, drift=False, seed=0):
    rng = np.random.default_rng(seed)
    days = pd.date_range("2025-01-01", periods=n_ref + n_rec, freq="6h")
    f = pd.DataFrame({"date": days, "week_start": days.to_period("W").start_time})
    rec = np.arange(len(f)) >= n_ref
    f["language_detected"] = np.where(rng.random(len(f)) < 0.7, "en", "hi")
    f["sentiment"] = rng.choice(["negative", "neutral", "positive"], len(f))
    f["theme"] = rng.choice(["a", "b", "c"], len(f))
    f["sentiment_conf"] = rng.uniform(0.7, 1.0, len(f))
    f["feedback_text"] = "the delivery was late and the parcel was damaged"
    if drift:
        f.loc[rec, "language_detected"] = "hinglish"
        f.loc[rec, "sentiment_conf"] = 0.3
        f.loc[rec, "feedback_text"] = "quantum zorblax flibber snarf wibble"
    return f


def test_drift_checks_stay_quiet_without_drift_and_fire_with_it():
    cfg = {**CFG, "drift": {**CFG["drift"], "window_days": 100}}
    vocab = {"the", "delivery", "was", "late", "and", "parcel", "damaged"}
    f = _frame()
    f = f[f["date"] <= f["date"].max()]
    quiet = monitor.check_drift(f, vocab, 0.85, {**cfg, "drift": {**cfg["drift"], "window_days": 100}})
    assert monitor.worst([r for r in quiet if not r["check"].startswith("theme mix")]) == "OK"
    bad = monitor.check_drift(_frame(drift=True), vocab, 0.60, {**cfg, "drift": {**cfg["drift"], "window_days": 100}})
    status = {r["check"]: r["status"] for r in bad}
    assert status["language mix PSI"] == "ALERT"
    assert status["low-confidence share rise (pts)"] == "WARN"
    assert status["unseen-word share rise (pts)"] == "WARN"
    assert status["challenge-set sentiment accuracy"] == "ALERT"


def test_drift_is_skipped_not_guessed_when_data_is_thin():
    r = monitor.check_drift(_frame(30, 20), None, None, CFG)
    assert len(r) == 1 and r[0]["status"] == "INFO" and "skipped" in r[0]["detail"]


# ---------------------------------------------------------------- keys
def test_keys_are_hashed_roles_validated_and_revocable(tmp_path):
    f = tmp_path / "keys.json"
    key, rec = keymod.create_key(f, "alice", "analyst")
    assert key.startswith("vsk_") and key not in f.read_text() and rec["hash"] == keymod.hash_key(key)
    with pytest.raises(ValueError):
        keymod.create_key(f, "bob", "superuser")
    assert keymod.list_keys(f)[0]["name"] == "alice" and "hash" not in keymod.list_keys(f)[0]
    assert keymod.revoke_key(f, rec["id"]) and not keymod.revoke_key(f, rec["id"])


# ---------------------------------------------------------------- scheduler (stubbed pipeline: fast)
def _stub(statuses, fail_times=0):
    state = {"calls": 0}

    def run(raw, out, truth, engine, run_id, strict, annotations, history):
        state["calls"] += 1
        if state["calls"] <= fail_times:
            raise RuntimeError("source unreachable")
        out.mkdir(parents=True, exist_ok=True)
        (out / "warehouse.duckdb").write_text("x")
        (out / "processed" / f"run_{run_id}").mkdir(parents=True)
        return {"monitoring": statuses}

    return run, state


def test_scheduler_publishes_atomically_and_prunes_old_runs(tmp_path):
    run, _ = _stub("OK")
    for i in range(4):
        (tmp_path / "runs" / f"2020010{i}T000000Z").mkdir(parents=True)
    r = scheduler.run_scheduled("raw", tmp_path, pipeline_run=run, keep=2)
    assert r["status"] == "published" and r["code"] == 0
    ptr = json.loads((tmp_path / "current.json").read_text())
    assert ptr["run_id"] == r["run_id"] and (tmp_path / ptr["warehouse"]).exists()
    assert len(list((tmp_path / "runs").iterdir())) == 2 and (tmp_path / "runs" / r["run_id"]).exists()
    assert not (tmp_path / ".pipeline.lock").exists()
    events = [json.loads(x)["event"] for x in (tmp_path / "ops.log").read_text().splitlines()]
    assert events == ["started", "published"]


def test_scheduler_retries_with_exponential_backoff_then_succeeds(tmp_path):
    run, state = _stub("OK", fail_times=2)
    waits = []
    r = scheduler.run_scheduled("raw", tmp_path, pipeline_run=run, retries=3, backoff=10, sleep=waits.append)
    assert r["status"] == "published" and state["calls"] == 3 and waits == [10, 20]
    assert r["run_id"].endswith("_r2")  # each attempt uses its own folder


def test_scheduler_reports_failure_and_leaves_served_data_untouched(tmp_path):
    (tmp_path / "current.json").write_text('{"run_id": "good", "warehouse": "runs/good/warehouse.duckdb"}')
    run, state = _stub("OK", fail_times=99)
    r = scheduler.run_scheduled("raw", tmp_path, pipeline_run=run, retries=1, backoff=0, sleep=lambda s: None)
    assert r["status"] == "failed" and r["code"] == 1 and state["calls"] == 2
    assert json.loads((tmp_path / "current.json").read_text())["run_id"] == "good"
    assert not (tmp_path / ".pipeline.lock").exists()  # lock released even on failure


def test_scheduler_holds_back_a_run_that_monitoring_rejects(tmp_path):
    run, _ = _stub("ALERT")
    r = scheduler.run_scheduled("raw", tmp_path, pipeline_run=run)
    assert r["status"] == "held" and r["code"] == 2 and not (tmp_path / "current.json").exists()
    run, _ = _stub("ALERT")
    assert scheduler.run_scheduled("raw", tmp_path, pipeline_run=run, force=True)["status"] == "published"


def test_scheduler_refuses_concurrent_runs_and_takes_over_stale_locks(tmp_path):
    run, _ = _stub("OK")
    lock = scheduler.Lock(tmp_path / ".pipeline.lock")
    assert lock.acquire(tmp_path)
    assert scheduler.run_scheduled("raw", tmp_path, pipeline_run=run)["code"] == 3
    import os
    import time

    old = time.time() - 7 * 3600
    os.utime(tmp_path / ".pipeline.lock", (old, old))
    assert scheduler.run_scheduled("raw", tmp_path, pipeline_run=run)["status"] == "published"
    assert "stale_lock_taken_over" in (tmp_path / "ops.log").read_text()


# ---------------------------------------------------------------- end to end on a real run
@pytest.fixture(scope="module")
def built(tmp_path_factory):
    pytest.importorskip("sklearn")
    pytest.importorskip("fastapi")
    from voicesageai import pipeline
    from voicesageai.generator.cli import write
    from voicesageai.generator.config import GeneratorConfig
    from voicesageai.nlp.annotate import make_annotations

    feed = tmp_path_factory.mktemp("feed")
    write(GeneratorConfig(scale="default", seed=42, dirty_rate=0.02), feed)
    out = tmp_path_factory.mktemp("out")
    (out / "annotations").mkdir()
    labels = pd.read_csv(feed / "ground_truth" / "feedback_labels.csv")
    make_annotations(labels, n=4000, noise=0.04, seed=42).to_csv(out / "annotations" / "annotations.csv", index=False)
    s = pipeline.run(feed / "raw", out, feed / "ground_truth", engine="sqlite", run_id="ops")
    return s, out


def test_pipeline_writes_monitoring_and_clean_data_is_not_alerting(built):
    s, out = built
    proc = out / "processed" / "run_ops"
    mon = json.loads((proc / "monitoring.json").read_text())
    assert s["monitoring"] == mon["status"] and mon["status"] in ("OK", "WARN")
    assert (proc / "monitoring_report.md").exists()
    hist = (out / "monitoring" / "history.jsonl").read_text().splitlines()
    assert len(hist) == 1 and json.loads(hist[0])["run_id"] == "ops"


def test_second_run_is_compared_with_the_first(built, tmp_path):
    _, out = built
    hist = tmp_path / "h.jsonl"
    prev = json.loads((out / "monitoring" / "history.jsonl").read_text().splitlines()[0])
    hist.write_text(json.dumps({**prev, "clean_rows": {k: v * 3 for k, v in prev["clean_rows"].items()}}) + "\n")
    summary = {"clean_rows": prev["clean_rows"], "input_rows": {k: v for k, v in prev["clean_rows"].items()},
               "quarantined_rows": {k: 0 for k in prev["clean_rows"]}, "warehouse_tests_passed": 1, "warehouse_tests_total": 1}  # fmt: skip
    rec = monitor.assess("r2", summary, None, {}, None, hist)
    assert rec["status"] == "ALERT" and any(
        "vs previous run" in c["check"] and c["status"] == "ALERT" for c in rec["checks"]
    )


def _client(out, tmp_path, **kw):
    from fastapi.testclient import TestClient

    from voicesageai.api import create_app

    kf = tmp_path / "keys.json"
    app = create_app(out / "warehouse.sqlite", keys_path=kf, audit_path=tmp_path / "audit.log", **kw)
    return TestClient(app), kf


def test_roles_are_enforced_and_text_is_withheld_from_viewers(built, tmp_path):
    _, out = built
    c, kf = _client(out, tmp_path)
    assert c.get("/api/v1/summary").status_code == 200  # no key file yet: open mode
    viewer, _ = keymod.create_key(kf, "vera", "viewer")
    analyst, _ = keymod.create_key(kf, "anil", "analyst")
    admin, _ = keymod.create_key(kf, "ada", "admin")
    H = lambda k: {"X-API-Key": k}  # noqa: E731
    assert c.get("/api/v1/health").status_code == 200  # public
    assert c.get("/api/v1/summary").status_code == 401  # key mode now
    assert c.get("/api/v1/summary", headers=H("vsk_zzzz_wrong")).status_code == 401
    assert c.get("/api/v1/summary", headers=H(viewer)).status_code == 200
    assert c.get("/api/v1/feedback", headers=H(viewer)).status_code == 403
    assert c.get("/api/v1/export/priority_scores.csv", headers=H(viewer)).status_code == 403
    assert all(r["verbatims"] == [] for r in c.get("/api/v1/recommendations", headers=H(viewer)).json())
    assert c.get("/api/v1/feedback", headers=H(analyst)).status_code == 200
    assert all(
        r["verbatims"] for r in c.get("/api/v1/recommendations", headers={"Authorization": f"Bearer {analyst}"}).json()
    )
    assert c.get("/api/v1/export/priority_scores.csv", headers=H(analyst)).status_code == 200
    assert c.get("/api/v1/admin/audit", headers=H(analyst)).status_code == 403
    assert c.get("/api/v1/me", headers=H(analyst)).json()["role"] == "analyst"
    mon = c.get("/api/v1/admin/monitoring", headers=H(admin))
    assert mon.status_code == 200 and mon.json()["status"] in ("OK", "WARN")
    assert c.get("/api/v1/admin/runs", headers=H(admin)).status_code == 200
    audit = c.get("/api/v1/admin/audit", headers=H(admin)).json()
    assert any(a["status"] == 403 and a["role"] == "viewer" for a in audit)
    assert any(a["path"] == "/api/v1/feedback" and a["status"] == 200 and a["name"] == "anil" for a in audit)
    assert "viewer key" not in json.dumps(audit) and viewer not in json.dumps(audit)  # keys never reach the log


def test_revoking_a_key_takes_effect_without_restart(built, tmp_path):
    _, out = built
    c, kf = _client(out, tmp_path)
    key, rec = keymod.create_key(kf, "temp", "viewer")
    assert c.get("/api/v1/summary", headers={"X-API-Key": key}).status_code == 200
    keymod.revoke_key(kf, rec["id"])
    keymod.create_key(kf, "other", "viewer")  # keep key mode on
    assert c.get("/api/v1/summary", headers={"X-API-Key": key}).status_code == 401


def test_rate_limit_and_security_headers(built, tmp_path):
    _, out = built
    c, kf = _client(out, tmp_path, rate_limit=5)
    key, _ = keymod.create_key(kf, "busy", "viewer")
    codes = [c.get("/api/v1/kpis", headers={"X-API-Key": key}).status_code for _ in range(8)]
    assert codes[:5] == [200] * 5 and set(codes[5:]) == {429}
    r = c.get("/api/v1/kpis", headers={"X-API-Key": key})
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
    h = c.get("/api/v1/health")
    assert h.headers["X-Content-Type-Options"] == "nosniff" and h.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in h.headers["Content-Security-Policy"] and h.headers["Cache-Control"] == "no-store"


def test_api_follows_the_publish_pointer_without_restart(built, tmp_path):
    from fastapi.testclient import TestClient

    from voicesageai.api import create_app

    _, out = built
    root = tmp_path / "data"
    (root / "runs" / "a").mkdir(parents=True)
    (root / "runs" / "b").mkdir(parents=True)
    shutil.copy(out / "warehouse.sqlite", root / "runs" / "a" / "warehouse.sqlite")
    shutil.copy(out / "warehouse.sqlite", root / "runs" / "b" / "warehouse.sqlite")
    con = sqlite3.connect(root / "runs" / "b" / "warehouse.sqlite")
    con.execute("DELETE FROM recommendations WHERE rank > 3")
    con.commit()
    con.close()
    ptr = root / "current.json"
    ptr.write_text(json.dumps({"run_id": "a", "warehouse": "runs/a/warehouse.sqlite"}))
    c = TestClient(create_app(ptr))
    assert len(c.get("/api/v1/recommendations").json()) == 10 and c.get("/api/v1/health").json()["run_id"] == "a"
    ptr.write_text(json.dumps({"run_id": "b", "warehouse": "runs/b/warehouse.sqlite"}))
    import os
    import time

    os.utime(ptr, (time.time() + 5, time.time() + 5))  # make the change visible even on coarse timestamps
    assert len(c.get("/api/v1/recommendations").json()) == 3 and c.get("/api/v1/health").json()["run_id"] == "b"
    ptr.write_text("{not json")  # a corrupt pointer must not take the service down
    os.utime(ptr, (time.time() + 10, time.time() + 10))
    assert c.get("/api/v1/recommendations").status_code == 200


def test_launcher_refuses_to_expose_open_mode_to_the_network(built, tmp_path):
    from voicesageai.api.__main__ import main

    _, out = built
    with pytest.raises(SystemExit, match="without any users"):
        main(
            [
                "--db",
                str(out / "warehouse.sqlite"),
                "--keys",
                str(tmp_path / "none.json"),
                "--users",
                str(tmp_path / "nou.json"),
                "--host",
                "0.0.0.0",
            ]
        )


def test_confidence_buckets_regression():
    import pandas as pd

    from voicesageai.nlp.evaluate import confidence_buckets

    h = pd.DataFrame(
        {
            "sentiment_conf": [0.4, 0.45, 0.8, 0.95, 0.99],
            "true_sentiment": ["a", "a", "a", "b", "b"],
            "sentiment": ["a", "b", "a", "b", "b"],
        }
    )
    out = confidence_buckets(h)
    assert list(out.columns) == ["confidence", "n", "accuracy"]
    assert out["n"].sum() == 5


def test_password_hashing_and_user_rules(tmp_path):
    from voicesageai.ops import users as um

    h = um.hash_password("correct horse battery")
    assert "correct" not in h and um.verify_password("correct horse battery", h)
    assert not um.verify_password("wrong", h) and not um.verify_password("x", "garbage")
    assert um.hash_password("same-password-1") != um.hash_password("same-password-1")  # random salt
    f = tmp_path / "users.json"
    um.create_user(f, "Maya", "analyst", "long-enough-pw")
    assert "long-enough-pw" not in f.read_text() and um.list_users(f)[0]["username"] == "maya"
    for bad in (
        ("maya", "viewer", "long-enough-pw"),
        ("bob", "viewer", "short"),
        ("bob", "king", "long-enough-pw"),
        ("b!", "viewer", "long-enough-pw"),
    ):
        with pytest.raises(ValueError):
            um.create_user(f, *bad)


def test_password_login_sessions_lockout_and_audit(built, tmp_path):
    from fastapi.testclient import TestClient

    from voicesageai.api import create_app
    from voicesageai.ops import users as um

    _, out = built
    uf = tmp_path / "users.json"
    um.create_user(uf, "vera", "viewer", "viewer-password-1")
    um.create_user(uf, "ada", "admin", "admin-password-1")
    c = TestClient(
        create_app(
            out / "warehouse.sqlite", keys_path=tmp_path / "none.json", users_path=uf, audit_path=tmp_path / "audit.log"
        )
    )
    assert c.get("/api/v1/health").json()["auth"] == "login"
    assert c.get("/api/v1/summary").status_code == 401
    assert c.post("/api/v1/login", json={"username": "vera", "password": "nope"}).status_code == 401
    assert c.post("/api/v1/login", json={"username": "ghost", "password": "nope"}).status_code == 401
    r = c.post("/api/v1/login", json={"username": "Vera", "password": "viewer-password-1"})
    assert r.status_code == 200 and r.json()["role"] == "viewer" and "viewer-password-1" not in r.text
    H = {"Authorization": f"Bearer {r.json()['token']}"}
    assert c.get("/api/v1/summary", headers=H).status_code == 200
    assert c.get("/api/v1/feedback", headers=H).status_code == 403
    assert c.get("/api/v1/me", headers=H).json()["name"] == "vera"
    admin = c.post("/api/v1/login", json={"username": "ada", "password": "admin-password-1"}).json()
    assert c.get("/api/v1/admin/audit", headers={"Authorization": f"Bearer {admin['token']}"}).status_code == 200
    # logout ends the session
    assert c.post("/api/v1/logout", headers=H).status_code == 200
    assert c.get("/api/v1/summary", headers=H).status_code == 401
    # a disabled user's existing session stops working
    t2 = {
        "Authorization": "Bearer "
        + c.post("/api/v1/login", json={"username": "vera", "password": "viewer-password-1"}).json()["token"]
    }
    um.set_disabled(uf, "vera", True)
    assert c.get("/api/v1/summary", headers=t2).status_code == 401
    assert c.post("/api/v1/login", json={"username": "vera", "password": "viewer-password-1"}).status_code == 401
    # five wrong passwords lock the account, even for the right password
    for _ in range(5):
        c.post("/api/v1/login", json={"username": "ada", "password": "wrong-wrong"})
    locked = c.post("/api/v1/login", json={"username": "ada", "password": "admin-password-1"})
    assert locked.status_code == 429 and int(locked.headers["Retry-After"]) > 0
    log = (tmp_path / "audit.log").read_text()
    assert "/api/v1/login" in log and "ghost" in log and "viewer-password-1" not in log


def _dept_client(built, tmp_path):
    from fastapi.testclient import TestClient

    from voicesageai.api import create_app
    from voicesageai.ops import users as um

    _, out = built
    uf = tmp_path / "users.json"
    um.create_user(uf, "ada", "admin", "admin-password-1")
    um.create_user(uf, "raj", "dept_head", "head-password-1", department="Logistics", full_name="Raj Mehta")
    um.create_user(uf, "dev", "dept_user", "user-password-1", department="Logistics")
    um.create_user(uf, "vera", "viewer", "viewer-password-1")
    c = TestClient(
        create_app(
            out / "warehouse.sqlite",
            keys_path=tmp_path / "none.json",
            users_path=uf,
            audit_path=tmp_path / "audit.log",
            issues_path=tmp_path / "issues.db",
        )
    )

    def head(name, pw):
        t = c.post("/api/v1/login", json={"username": name, "password": pw}).json()["token"]
        return {"Authorization": f"Bearer {t}"}

    return c, uf, head


def test_department_scoping_and_issue_resolution_are_recorded(built, tmp_path):
    c, _, head = _dept_client(built, tmp_path)
    A, R, D, V = (
        head("ada", "admin-password-1"),
        head("raj", "head-password-1"),
        head("dev", "user-password-1"),
        head("vera", "viewer-password-1"),
    )
    from voicesageai import org

    mine = set(org.themes_of("Logistics"))
    themes = {t["theme"] for t in c.get("/api/v1/themes", headers=R).json()}
    assert themes and themes <= mine
    assert c.get("/api/v1/kpis", headers=R).status_code == 403
    assert c.get("/api/v1/segments", headers=D).status_code == 403
    assert c.get("/api/v1/feedback", headers=V).status_code == 403
    assert len(c.get("/api/v1/themes", headers=A).json()) > len(themes)
    mine_theme = sorted(mine)[0]
    other = next(t for t in org.themes_of("Finance Operations"))
    path = "/api/v1/issues/{}/status"
    assert c.post(path.format(mine_theme), headers=D, json={"status": "resolved"}).status_code == 403
    assert c.post(path.format(other), headers=R, json={"status": "resolved"}).status_code == 403
    assert c.post(path.format(mine_theme), headers=A, json={"status": "resolved"}).status_code == 403
    assert c.post(path.format(mine_theme), headers=R, json={"status": "bogus"}).status_code in (400, 422)
    ok = c.post(path.format(mine_theme), headers=R, json={"status": "resolved", "note": "fixed"})
    assert ok.status_code == 200
    rows = {i["theme"]: i for i in c.get("/api/v1/issues", headers=A).json()}
    assert rows[mine_theme]["status"] == "resolved" and rows[mine_theme]["resolved_by"] == "Raj Mehta"
    hist = c.get("/api/v1/issues/history", headers=A).json()
    assert any(h["theme"] == mine_theme and h["changed_by"] == "raj" for h in hist)
    assert all(h["theme"] in mine for h in c.get("/api/v1/issues/history", headers=R).json())
    assert c.post(path.format(mine_theme), headers=R, json={"status": "pending"}).status_code == 200


def test_date_ranges_change_results_and_validate(built, tmp_path):
    c, _, head = _dept_client(built, tmp_path)
    A = head("ada", "admin-password-1")
    d = c.get("/api/v1/dimensions", headers=A).json()
    lo, hi = d["date_min"], d["date_max"]
    full = c.get("/api/v1/summary", headers=A, params={"from": lo, "to": hi}).json()
    short = c.get("/api/v1/summary", headers=A, params={"from": hi[:8] + "01", "to": hi}).json()
    assert full["window_start"] == lo and short["window_start"].endswith("01")
    assert full["total_feedback"] >= short["total_feedback"] if "total_feedback" in full else True
    assert c.get("/api/v1/priorities", headers=A, params={"from": "2025-12-01", "to": hi}).status_code == 200
    assert c.get("/api/v1/summary", headers=A, params={"from": "garbage"}).status_code in (400, 422)
    assert c.get("/api/v1/summary", headers=A, params={"from": hi, "to": lo}).status_code in (400, 422)
    csv = c.get("/api/v1/export/priority_scores.csv", headers=A, params={"from": lo, "to": hi})
    assert csv.status_code == 200 and "theme" in csv.text.splitlines()[0]


def test_admin_creates_edits_and_protects_users(built, tmp_path):
    c, uf, head = _dept_client(built, tmp_path)
    A, R = head("ada", "admin-password-1"), head("raj", "head-password-1")
    body = {
        "username": "meera",
        "role": "dept_head",
        "department": "Finance Operations",
        "password": "meera-password-1",
    }
    assert c.post("/api/v1/admin/users", headers=R, json=body).status_code == 403
    assert c.post("/api/v1/admin/users", headers=A, json=body).status_code == 201
    assert c.post("/api/v1/admin/users", headers=A, json=body).status_code in (400, 409, 422)
    bad = dict(body, username="noone", role="dept_user", department=None)
    assert c.post("/api/v1/admin/users", headers=A, json=bad).status_code in (400, 422)
    assert c.post("/api/v1/login", json={"username": "meera", "password": "meera-password-1"}).status_code == 200
    lst = c.get("/api/v1/admin/users", headers=A).json()
    assert {u["username"] for u in lst} >= {"ada", "meera"} and "password" not in str(lst)
    assert c.patch("/api/v1/admin/users/meera", headers=A, json={"role": "viewer"}).status_code == 200
    assert c.get("/api/v1/kpis", headers=head("meera", "meera-password-1")).status_code == 200
    assert c.patch("/api/v1/admin/users/ada", headers=A, json={"disabled": True}).status_code == 409
    assert c.patch("/api/v1/admin/users/ada", headers=A, json={"role": "viewer"}).status_code == 409


# ---------------------------------------------------------------- refresh button, caching, compression
def _refresh_client(built, tmp_path, child_code, static_dir=None):
    """An app whose 'refresh' runs a tiny stand-in program instead of the real pipeline."""
    import sys

    from fastapi.testclient import TestClient

    from voicesageai.api import create_app
    from voicesageai.ops import users as um

    _, out = built
    uf = tmp_path / "users.json"
    um.create_user(uf, "ada", "admin", "admin-password-1")
    um.create_user(uf, "vera", "viewer", "viewer-password-1")
    app = create_app(out / "warehouse.sqlite", static_dir=static_dir, keys_path=tmp_path / "none.json", users_path=uf,
                     audit_path=tmp_path / "audit.log", issues_path=tmp_path / "issues.db",
                     refresh_command=lambda engine: [sys.executable, "-c", child_code])  # fmt: skip
    c = TestClient(app)

    def head(name, pw):
        return {
            "Authorization": "Bearer "
            + c.post("/api/v1/login", json={"username": name, "password": pw}).json()["token"]
        }

    return c, head("ada", "admin-password-1"), head("vera", "viewer-password-1")


def _wait_until_finished(c, headers, seconds=30):
    import time

    end = time.time() + seconds
    while time.time() < end:
        st = c.get("/api/v1/data/status", headers=headers).json()["refresh"]
        if st["state"] != "running":
            return st
        time.sleep(0.1)
    raise AssertionError("the refresh did not finish")


OK_CHILD = ("import time;print('::step generate',flush=True);time.sleep(0.5);print('::step pipeline',flush=True);time.sleep(0.2);"
            "print('{\"status\":\"published\",\"code\":0,\"run_id\":\"R1\",\"feed_through\":\"now\"}')")  # fmt: skip


def test_refresh_button_is_for_admins_and_runs_one_at_a_time(built, tmp_path):
    c, A, V = _refresh_client(built, tmp_path, OK_CHILD)
    assert c.post("/api/v1/admin/refresh", headers=V).status_code == 403  # a viewer cannot start it
    assert c.post("/api/v1/admin/refresh").status_code == 401  # nor can anyone who is not signed in
    r = c.post("/api/v1/admin/refresh", headers=A)
    assert r.status_code == 202 and r.json()["state"] == "running" and r.json()["started_by"] == "ada"
    assert c.post("/api/v1/admin/refresh", headers=A).status_code == 409  # already running
    seen = c.get("/api/v1/data/status", headers=V).json()  # everyone signed in may see the status
    assert seen["refresh"]["state"] in ("running", "done") and [s["id"] for s in seen["refresh"]["steps"]] == [
        "generate",
        "annotate",
        "pipeline",
    ]
    done = _wait_until_finished(c, V)
    assert done["state"] == "done" and done["result"]["run_id"] == "R1" and "elapsed_s" in done
    assert c.post("/api/v1/admin/refresh", headers=A).status_code == 202  # and again once it is over
    _wait_until_finished(c, A)
    log = [json.loads(x) for x in (tmp_path / "audit.log").read_text().splitlines()]
    assert any(
        x["path"].endswith("/admin/refresh") and x["method"] == "POST" and x["name"] == "ada" for x in log
    )  # audited


def test_a_failed_refresh_is_reported_and_the_old_data_keeps_being_served(built, tmp_path):
    c, A, _ = _refresh_client(built, tmp_path, "print('Traceback: something broke');raise SystemExit(1)")
    assert c.post("/api/v1/admin/refresh", headers=A).status_code == 202
    st = _wait_until_finished(c, A)
    assert (
        st["state"] == "failed" and "previous data" in st["message"] and any("something broke" in x for x in st["log"])
    )
    assert c.get("/api/v1/summary", headers=A).status_code == 200


def test_a_refresh_that_finds_another_one_running_says_so(built, tmp_path):
    c, A, _ = _refresh_client(built, tmp_path, 'print(\'{"status":"busy","code":3}\');raise SystemExit(3)')
    c.post("/api/v1/admin/refresh", headers=A)
    st = _wait_until_finished(c, A)
    assert st["state"] == "failed" and "already running" in st["message"]


def test_data_status_names_the_data_being_served(built, tmp_path):
    c, A, _ = _refresh_client(built, tmp_path, OK_CHILD)
    s = c.get("/api/v1/data/status", headers=A).json()
    assert (
        s["engine"] == "sqlite"
        and s["date_min"] <= s["date_max"] == s["data_through"]
        and s["refresh"]["state"] == "idle"
    )


def test_responses_are_compressed_and_dashboard_files_are_cached_sensibly(built, tmp_path):
    site = tmp_path / "site"
    (site / "assets").mkdir(parents=True)
    (site / "index.html").write_text("<html></html>")
    (site / "assets" / "app-abc123.js").write_text("console.log(1)")
    c, A, _ = _refresh_client(built, tmp_path, OK_CHILD, static_dir=site)
    r = c.get("/api/v1/dimensions", headers={**A, "Accept-Encoding": "gzip"})
    assert (
        r.status_code == 200
        and r.headers.get("content-encoding") == "gzip"
        and r.headers["cache-control"] == "no-store"
    )
    assert c.get("/assets/app-abc123.js").headers["cache-control"] == "public, max-age=31536000, immutable"
    assert c.get("/index.html").headers["cache-control"] == "no-cache"  # a new build is picked up at once


def test_sessions_survive_a_restart_and_store_only_hashes(tmp_path):
    from voicesageai.api.auth import Keyring
    from voicesageai.ops import users as um

    uf, sf = tmp_path / "users.json", tmp_path / "sessions.db"
    um.create_user(uf, "maya", "viewer", "long-enough-pw")
    k1 = Keyring(None, uf, sf)
    sess, wait = k1.login("maya", "long-enough-pw", "127.0.0.1")
    assert sess and not wait
    k2 = Keyring(None, uf, sf)  # a restarted server
    assert k2.authenticate(sess["token"])["name"] == "maya"
    assert sess["token"].encode() not in sf.read_bytes()  # the token itself is never stored
    k2.logout(sess["token"])
    assert Keyring(None, uf, sf).authenticate(sess["token"]) is None
    assert Keyring(None, uf, None).authenticate("vss_unknown") is None  # memory mode still works


def _fake_wh():
    """A stand-in warehouse with one urgent recommendation and one forecast surge."""
    import pandas as pd

    class W:
        def tables(self):
            return ["recommendations", "theme_forecast", "priority_scores"]

        def query(self, sql):
            if "FROM recommendations" in sql:
                return pd.DataFrame(
                    [
                        {
                            "theme": "delivery_delay",
                            "label": "Late delivery",
                            "owner": "Logistics Head",
                            "action": "Audit couriers",
                            "rar_annual": 190000.0,
                            "momentum": 1.9,
                        }
                    ]
                )
            if "FROM theme_forecast" in sql:
                return pd.DataFrame(
                    [{"theme": "refund_delay", "recent_4w_avg": 2.0, "forecast_next4_avg": 5.0, "change_pct": 150.0}]
                )
            return pd.DataFrame([{"theme": "refund_delay", "label": "Slow refund"}])

    return W()


def test_alerts_go_to_slack_and_email_once_and_never_include_review_text(tmp_path, monkeypatch):
    import json
    import threading
    from datetime import datetime, timedelta, timezone
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from voicesageai.ops import notify

    got = []

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            got.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("TEST_SLACK", f"http://127.0.0.1:{srv.server_port}/hook")
    (tmp_path / "notify.json").write_text(
        json.dumps({"dashboard_url": "http://dash", "slack": {"webhook_env": "TEST_SLACK"}}), encoding="utf-8"
    )
    t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
    r = notify.notify(tmp_path, _fake_wh(), now=t0)
    assert sorted(r["sent"]) == ["surge_forecast:refund_delay", "urgent:delivery_delay"] and not r["errors"]
    assert (
        len(got) == 1
        and "Late delivery" in got[0]["text"]
        and "Slow refund" in got[0]["text"]
        and "http://dash" in got[0]["text"]
    )
    again = notify.notify(tmp_path, _fake_wh(), now=t0 + timedelta(days=1))
    assert again["sent"] == [] and again["skipped"] == 2 and len(got) == 1  # not repeated the next day
    later = notify.notify(tmp_path, _fake_wh(), now=t0 + timedelta(days=8))
    assert len(later["sent"]) == 2 and len(got) == 2  # reminded after the cool-down
    dry = notify.notify(tmp_path, _fake_wh(), dry_run=True, now=t0 + timedelta(days=30))
    assert dry["sent"] and len(got) == 2
    srv.shutdown()


def test_a_failing_alert_channel_is_reported_not_raised_and_retried_next_time(tmp_path, monkeypatch):
    import json
    from datetime import datetime, timezone

    from voicesageai.ops import notify

    monkeypatch.setenv("TEST_SLACK", "http://127.0.0.1:9/nothing-listens-here")
    (tmp_path / "notify.json").write_text(json.dumps({"slack": {"webhook_env": "TEST_SLACK"}}), encoding="utf-8")
    r = notify.notify(tmp_path, _fake_wh(), now=datetime(2026, 1, 1, tzinfo=timezone.utc))
    assert r["sent"] == [] and r["errors"] and not (tmp_path / "notified.json").exists()  # nothing marked as sent


def test_email_is_routed_by_department_and_carries_no_review_text(tmp_path, monkeypatch):
    import json
    import smtplib

    from voicesageai.ops import notify
    from voicesageai.org import department_of

    sent = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=0):
            sent.append(("connect", host, port))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, context=None):
            sent.append(("tls",))

        def login(self, u, p):
            sent.append(("login", u, p))

        def send_message(self, m):
            sent.append(("msg", m["To"], m["Subject"], m.get_content()))

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setenv("TEST_PW", "s3cret")
    dept = department_of("delivery_delay")
    cfg = {
        "email": {
            "host": "smtp.test",
            "port": 587,
            "username": "a@x",
            "password_env": "TEST_PW",
            "from": "a@x",
            "to": ["all@x"],
            "by_department": {dept: ["head@x"]},
        }
    }
    (tmp_path / "notify.json").write_text(json.dumps(cfg), encoding="utf-8")
    r = notify.notify(tmp_path, _fake_wh())
    msgs = [x for x in sent if x[0] == "msg"]
    assert not r["errors"] and ("tls",) in sent and ("login", "a@x", "s3cret") in sent
    to = {m[1]: m[3] for m in msgs}
    assert "Late delivery" in to["head@x"] and "Slow refund" in to["all@x"] and "Slow refund" not in to["head@x"]
    assert "s3cret" not in json.dumps(msgs)


def test_scheduler_skips_a_run_when_nothing_changed_and_reruns_when_it_did(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "orders.csv").write_text("a,b\n1,2\n")
    data = tmp_path / "data"
    run, state = _stub("OK")
    first = scheduler.run_scheduled(raw, data, pipeline_run=run)
    assert first["status"] == "published" and state["calls"] == 1
    again = scheduler.run_scheduled(raw, data, pipeline_run=run)
    assert (
        again["status"] == "unchanged"
        and again["code"] == 0
        and again["run_id"] == first["run_id"]
        and state["calls"] == 1
    )
    assert json.loads((data / "ops.log").read_text().splitlines()[-1])["event"] == "unchanged"
    import time

    time.sleep(1.1)  # run folders are named by the second
    (raw / "orders.csv").write_text("a,b\n1,2\n3,4\n")  # new data arrives
    assert scheduler.run_scheduled(raw, data, pipeline_run=run)["status"] == "published" and state["calls"] == 2
    time.sleep(1.1)
    assert (
        scheduler.run_scheduled(raw, data, pipeline_run=run, skip_unchanged=False)["status"] == "published"
    )  # --rerun
    assert state["calls"] == 3

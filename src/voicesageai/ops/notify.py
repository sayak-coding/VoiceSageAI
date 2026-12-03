"""Business alerts by Slack and email: urgent problems and likely surges, sent after a run is published.

What is sent: problem name, the numbers, the owner and a link to the dashboard. Never review text or customer details.
How often: each (kind, problem) is sent once, then again only after a cool-down (7 days by default) or when it changes
severity, so a daily refresh does not repeat the same message every day.
Failures: sending never breaks a run; problems are written to ops.log.

Setup (data/notify.json, any part optional; secrets come from environment variables, never from the file):
    {"dashboard_url": "http://localhost:8000",
     "cooldown_days": 7,
     "slack": {"webhook_env": "VOICESAGE_SLACK_WEBHOOK"},
     "email": {"host": "smtp.example.com", "port": 587, "starttls": true, "username": "alerts@example.com",
               "password_env": "VOICESAGE_SMTP_PASSWORD", "from": "alerts@example.com", "to": ["ops@example.com"],
               "by_department": {"Logistics": ["logistics-head@example.com"]}}}
Try it without sending:  python -m voicesageai.ops.notify --data data --dry-run
"""

from __future__ import annotations

import argparse
import json
import os
import smtplib
import ssl
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path

from ..org import department_of

STATE = "notified.json"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def load_config(root: Path) -> dict:
    p = root / "notify.json"
    cfg = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    if os.environ.get("VOICESAGE_SLACK_WEBHOOK") and "slack" not in cfg:
        cfg["slack"] = {"webhook_env": "VOICESAGE_SLACK_WEBHOOK"}
    return cfg


def events(wh, sym: str = "₹") -> list[dict]:
    """The things worth interrupting someone for, from the freshly published warehouse."""
    tables = set(wh.tables()) if hasattr(wh, "tables") else set()
    out: list[dict] = []
    if "recommendations" in tables:
        for r in wh.query(
            "SELECT theme, label, owner, action, rar_annual, momentum FROM recommendations WHERE urgent ORDER BY rank"
        ).to_dict("records"):
            out.append({"kind": "urgent", "theme": r["theme"], "severity": 2,
                        "title": f"Urgent: {r['label']}",
                        "text": f"{r['label']} needs action now. About {sym}{r['rar_annual']:,.0f} a year is affected"
                                + (f" and it is growing ({r['momentum']:.1f}x)." if r["momentum"] and r["momentum"] > 1.15 else ".")
                                + f" Owner: {r['owner']}. Suggested action: {r['action']}"})  # fmt: skip
    if "theme_forecast" in tables:
        lab = (
            {r["theme"]: r["label"] for r in wh.query("SELECT theme, label FROM priority_scores").to_dict("records")}
            if "priority_scores" in tables
            else {}
        )
        for r in wh.query(
            "SELECT theme, recent_4w_avg, forecast_next4_avg, change_pct FROM theme_forecast WHERE warning"
        ).to_dict("records"):
            name = lab.get(r["theme"], r["theme"])
            out.append({"kind": "surge_forecast", "theme": r["theme"], "severity": 1, "title": f"Surge likely: {name}",
                        "text": f"{name} is expected to rise from {r['recent_4w_avg']:.1f} to {r['forecast_next4_avg']:.1f} mentions a week over the next 4 weeks ({r['change_pct']:+.0f}%)."})  # fmt: skip
    for e in out:
        e["department"] = department_of(e["theme"])
    return out


def due(evts: list[dict], state: dict, cooldown_days: float, now: datetime | None = None) -> list[dict]:
    now = now or _now()
    keep = []
    for e in evts:
        prev = state.get(f"{e['kind']}:{e['theme']}")
        if prev:
            age = now - datetime.fromisoformat(prev["at"])
            if age < timedelta(days=cooldown_days) and prev.get("severity", 0) >= e["severity"]:
                continue
        keep.append(e)
    return keep


def _slack(url: str, evts: list[dict], link: str) -> None:
    body = "\n".join(f"*{e['title']}*\n{e['text']}" for e in evts) + (f"\n<{link}|Open the dashboard>" if link else "")
    req = urllib.request.Request(
        url, data=json.dumps({"text": body}).encode(), headers={"Content-Type": "application/json"}
    )
    urllib.request.urlopen(req, timeout=10).read()  # noqa: S310


def _email(cfg: dict, evts: list[dict], link: str, to: list[str]) -> None:
    m = EmailMessage()
    m["Subject"] = (
        f"VoiceSageAI: {len(evts)} alert{'s' if len(evts) > 1 else ''} ({evts[0]['title']}{' and more' if len(evts) > 1 else ''})"
    )
    m["From"], m["To"] = cfg["from"], ", ".join(to)
    m.set_content("\n\n".join(f"{e['title']}\n{e['text']}" for e in evts) + (f"\n\nDashboard: {link}" if link else ""))
    pw = os.environ.get(cfg.get("password_env", ""), "") if cfg.get("password_env") else ""
    with smtplib.SMTP(cfg["host"], int(cfg.get("port", 587)), timeout=15) as s:
        if cfg.get("starttls", True):
            s.starttls(context=ssl.create_default_context())
        if cfg.get("username"):
            s.login(cfg["username"], pw)
        s.send_message(m)


def notify(root: Path, wh, dry_run: bool = False, now: datetime | None = None, log=None) -> dict:
    """Send what is due. Returns {"sent": [...], "skipped": n, "errors": [...]}; never raises."""
    log = log or (lambda *a, **k: None)
    res: dict = {"sent": [], "skipped": 0, "errors": []}
    try:
        cfg = load_config(root)
        evts = events(wh)
        sp = root / STATE
        state = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
        todo = due(evts, state, float(cfg.get("cooldown_days", 7)), now)
        res["skipped"] = len(evts) - len(todo)
        if not todo:
            return res
        link = cfg.get("dashboard_url", "")
        em = cfg.get("email") or {}
        groups: list[tuple[list[str], list[dict]]] = []  # (email recipients, events)
        if em:
            by = em.get("by_department", {})
            routed = {d: [e for e in todo if e["department"] == d] for d in by}
            for d, es in routed.items():
                if es:
                    groups.append((by[d], es))
            rest = [e for e in todo if e["department"] not in by]
            if rest and em.get("to"):
                groups.append((em["to"], rest))
        slack_url = os.environ.get((cfg.get("slack") or {}).get("webhook_env", ""), "") if cfg.get("slack") else ""
        if dry_run:
            res["sent"] = [f"{e['kind']}:{e['theme']}" for e in todo]
            res["would_slack"], res["would_email"] = bool(slack_url), [to for to, _ in groups]
            return res
        ok: set[str] = set()
        if slack_url:
            try:
                _slack(slack_url, todo, link)
                ok |= {f"{e['kind']}:{e['theme']}" for e in todo}
            except Exception as e:  # noqa: BLE001
                res["errors"].append(f"slack: {type(e).__name__}: {e}")
        for to, es in groups:
            try:
                _email(em, es, link, to)
                ok |= {f"{e['kind']}:{e['theme']}" for e in es}
            except Exception as e:  # noqa: BLE001
                res["errors"].append(f"email: {type(e).__name__}: {e}")
        stamp = (now or _now()).isoformat()
        for e in todo:
            k = f"{e['kind']}:{e['theme']}"
            if k in ok:
                state[k] = {"at": stamp, "severity": e["severity"]}
                res["sent"].append(k)
        if res["sent"]:
            tmp = sp.with_suffix(".tmp")
            tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
            os.replace(tmp, sp)
    except Exception as e:  # noqa: BLE001 - a notification problem must never break a run
        res["errors"].append(f"{type(e).__name__}: {e}")
    if res["errors"]:
        log("notify_failed", errors=res["errors"])
    elif res["sent"]:
        log("notified", count=len(res["sent"]), items=res["sent"])
    return res


def main(argv=None) -> int:
    from ..warehouse.engine import Warehouse

    ap = argparse.ArgumentParser(description="Send (or preview) alerts for the currently published run")
    ap.add_argument("--data", default="data")
    ap.add_argument("--dry-run", action="store_true", help="show what would be sent, send nothing, remember nothing")
    a = ap.parse_args(argv)
    root = Path(a.data)
    ptr = json.loads((root / "current.json").read_text(encoding="utf-8"))
    wh = Warehouse.open_existing(root / ptr["warehouse"])
    res = notify(root, wh, dry_run=a.dry_run)
    print(json.dumps(res, indent=2))
    return 1 if res["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())

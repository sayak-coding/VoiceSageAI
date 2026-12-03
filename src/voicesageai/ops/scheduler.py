"""Scheduled, self-protecting pipeline run.

python -m voicesageai.ops.scheduler --raw data/raw --data data --truth data/ground_truth --annotations data/annotations/annotations.csv

What it adds on top of `pipeline.run`:
  * one run at a time (lock file; a lock older than `stale_hours` is taken over and logged);
  * every attempt writes to its own folder, so a crash can never damage the data being served;
  * retries with exponential backoff;
  * a publishing gate: a run whose monitoring status is ALERT is kept for inspection but NOT published, so the dashboard
    keeps showing the last good data (override with --force);
  * zero-downtime publish: `current.json` is replaced atomically and the API reopens the warehouse by itself;
  * retention: only the newest `keep` runs are kept (the published one is never deleted);
  * every event goes to `ops.log` (JSON lines) and, if VOICESAGE_WEBHOOK is set, to that URL.
A run whose inputs (raw feed, annotations, contracts, program code) are identical to the published one is skipped (exit 0, event
`unchanged`); `--rerun` forces it. Reviews embedded by the transformer are remembered in data/cache between runs.
Exit code: 0 published, 1 failed after all retries, 2 held back by the gate, 3 another run is in progress.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def log_event(root: Path, event: str, **fields) -> None:
    rec = {"at": _now(), "event": event, **fields}
    root.mkdir(parents=True, exist_ok=True)
    with (root / "ops.log").open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, default=str) + "\n")
    url = os.environ.get("VOICESAGE_WEBHOOK")
    if url and event in ("failed", "held", "published"):
        try:  # best effort; a notification problem must never break a run
            req = urllib.request.Request(
                url, data=json.dumps(rec, default=str).encode(), headers={"Content-Type": "application/json"}
            )
            urllib.request.urlopen(req, timeout=5).read()  # noqa: S310
        except Exception:
            pass


def _notify_after_publish(root: Path, run_dir: Path) -> None:
    """Slack/email alerts for urgent problems and likely surges. Only runs when data/notify.json or a Slack webhook is set up."""
    try:
        from ..warehouse.engine import Warehouse
        from . import notify

        if not (root / "notify.json").exists() and not os.environ.get("VOICESAGE_SLACK_WEBHOOK"):
            return
        wh = Warehouse.open_existing(next(run_dir.glob("warehouse.*")))
        try:
            notify.notify(root, wh, log=lambda ev, **f: log_event(root, ev, **f))
        finally:
            wh.close()
    except Exception as e:  # noqa: BLE001 - alerts must never break a run
        log_event(root, "notify_failed", errors=[f"{type(e).__name__}: {e}"])


class Lock:
    def __init__(self, path: Path, stale_hours: float = 6.0):
        self.path, self.stale = path, stale_hours * 3600
        self.held = False

    def acquire(self, root: Path) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists() and time.time() - self.path.stat().st_mtime > self.stale:
            log_event(root, "stale_lock_taken_over", lock=str(self.path))
            self.path.unlink()
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            return False
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps({"pid": os.getpid(), "at": _now()}))
        self.held = True
        return True

    def release(self) -> None:
        if self.held and self.path.exists():
            self.path.unlink()
        self.held = False


def fingerprint(raw_dir, truth_dir=None, annotations=None, code_root: Path | None = None) -> str:
    """A hash of everything a run depends on: the raw feed, the annotation file, the contracts and the program code (names, sizes and
    modification times). Two runs with the same fingerprint would produce the same warehouse, so the second can be skipped."""
    import hashlib

    h = hashlib.sha256()
    here = code_root or Path(__file__).resolve().parents[1]

    def add(folder, pattern="*", skip=()):
        p = Path(folder) if folder else None
        if not p or not p.exists():
            h.update(f"missing:{p}".encode())
            return
        for f in sorted(
            x for x in ([p] if p.is_file() else p.rglob(pattern)) if x.is_file() and "__pycache__" not in x.parts
        ):
            st = f.stat()
            h.update(f"{f.relative_to(p) if p.is_dir() else f.name}|{st.st_size}|{st.st_mtime_ns}\n".encode())

    add(raw_dir)
    add(annotations)
    add(here, "*.py")
    add(here.parents[1] / "contracts" if (here.parents[1] / "contracts").exists() else None)
    h.update(os.environ.get("VOICESAGE_NLP_MODEL", "").encode())
    return h.hexdigest()[:20]


def publish(data_root: Path, run_dir: Path, run_id: str, status: str, inputs: str | None = None) -> None:
    """Atomically point `current.json` at a finished run's warehouse."""
    wh = next(run_dir.glob("warehouse.*"))
    proc = run_dir / "processed" / f"run_{run_id}"
    ptr = {"run_id": run_id, "warehouse": wh.relative_to(data_root).as_posix(), "processed": proc.relative_to(data_root).as_posix(),
           "published_at": _now(), "monitoring_status": status, "inputs": inputs}  # fmt: skip
    tmp = data_root / "current.json.tmp"
    tmp.write_text(json.dumps(ptr, indent=2), encoding="utf-8")
    os.replace(tmp, data_root / "current.json")


def prune(data_root: Path, keep: int) -> list[str]:
    runs = data_root / "runs"
    if not runs.exists():
        return []
    current = None
    ptr = data_root / "current.json"
    if ptr.exists():
        parts = json.loads(ptr.read_text(encoding="utf-8")).get("warehouse", "").split("/")
        current = parts[1] if len(parts) > 1 else None
    dirs = sorted((d for d in runs.iterdir() if d.is_dir()), key=lambda d: d.name)
    doomed = [d for d in dirs[:-keep] if d.name != current] if keep > 0 else []
    for d in doomed:
        shutil.rmtree(d, ignore_errors=True)
    return [d.name for d in doomed]


def run_scheduled(raw_dir, data_root="data", truth_dir=None, annotations=None, engine="auto", retries: int = 2, backoff: float = 30.0,
                  keep: int = 5, force: bool = False, sleep=time.sleep, pipeline_run=None, stale_hours: float = 6.0,
                  skip_unchanged: bool = True) -> dict:  # fmt: skip
    if pipeline_run is None:
        from .. import pipeline

        pipeline_run = pipeline.run
    root = Path(data_root)
    if annotations is None and (root / "annotations" / "annotations.csv").exists():
        annotations = root / "annotations" / "annotations.csv"
    lock = Lock(root / ".pipeline.lock", stale_hours)
    if not lock.acquire(root):
        log_event(root, "skipped", reason="another run is in progress")
        return {"status": "busy", "code": 3}
    base = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    os.environ.setdefault(
        "VOICESAGE_EMBED_CACHE", str(root / "cache")
    )  # reviews embedded once are remembered between runs
    inputs = fingerprint(raw_dir, truth_dir, annotations)
    try:
        ptr = root / "current.json"
        if skip_unchanged and not force and ptr.exists():
            cur = json.loads(ptr.read_text(encoding="utf-8"))
            if cur.get("inputs") == inputs and (root / cur.get("warehouse", "missing")).exists():
                log_event(
                    root,
                    "unchanged",
                    run_id=cur.get("run_id"),
                    reason="inputs and code are identical to the published run",
                )
                return {"status": "unchanged", "code": 0, "run_id": cur.get("run_id")}
        last_err = None
        for attempt in range(retries + 1):
            run_id = base if attempt == 0 else f"{base}_r{attempt}"
            run_dir = root / "runs" / run_id
            try:
                log_event(root, "started", run_id=run_id, attempt=attempt + 1)
                s = pipeline_run(
                    raw_dir,
                    run_dir,
                    truth_dir,
                    engine,
                    run_id,
                    True,
                    annotations,
                    root / "monitoring" / "history.jsonl",
                )
                status = s.get("monitoring", "OK")
                if status == "ALERT" and not force:
                    log_event(
                        root,
                        "held",
                        run_id=run_id,
                        monitoring=status,
                        reason="monitoring ALERT: previous data stays published",
                    )
                    return {"status": "held", "code": 2, "run_id": run_id, "monitoring": status}
                publish(root, run_dir, run_id, status, inputs)
                pruned = prune(root, keep)
                log_event(root, "published", run_id=run_id, monitoring=status, pruned=pruned)
                _notify_after_publish(root, run_dir)
                return {"status": "published", "code": 0, "run_id": run_id, "monitoring": status, "pruned": pruned}
            except Exception as e:  # noqa: BLE001 - any failure is retried, then reported
                last_err = f"{type(e).__name__}: {e}"
                log_event(root, "attempt_failed", run_id=run_id, attempt=attempt + 1, error=last_err)
                if attempt < retries:
                    sleep(backoff * 2**attempt)
        log_event(root, "failed", error=last_err, attempts=retries + 1)
        return {"status": "failed", "code": 1, "error": last_err}
    finally:
        lock.release()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Scheduled VoiceSageAI pipeline run with retries and a publishing gate")
    ap.add_argument("--raw", default="data/raw")
    ap.add_argument("--data", default="data", help="data root: runs/, current.json, monitoring/, ops.log")
    ap.add_argument("--truth", default=None)
    ap.add_argument("--annotations", default=None)
    ap.add_argument("--engine", default="auto", choices=["auto", "duckdb", "sqlite"])
    ap.add_argument("--retries", type=int, default=2)
    ap.add_argument("--backoff", type=float, default=30.0, help="seconds before the first retry; doubles each time")
    ap.add_argument("--keep", type=int, default=5, help="how many runs to keep")
    ap.add_argument("--force", action="store_true", help="publish even when monitoring says ALERT")
    ap.add_argument(
        "--rerun", action="store_true", help="run even if the inputs and code are identical to the published run"
    )
    ap.add_argument(
        "--nlp-model",
        choices=["tfidf", "transformer"],
        default=None,
        help="text model: transformer (default; TF-IDF takes over wherever it fails) or tfidf only",
    )
    ap.add_argument("--nlp-encoder", default=None, help="transformer name (default intfloat/multilingual-e5-small)")
    a = ap.parse_args(argv)
    from ..nlp.embed import set_mode_from_cli

    set_mode_from_cli(a.nlp_model, a.nlp_encoder)
    r = run_scheduled(
        a.raw,
        a.data,
        a.truth,
        a.annotations,
        a.engine,
        a.retries,
        a.backoff,
        a.keep,
        a.force,
        skip_unchanged=not a.rerun,
    )
    print(json.dumps(r, default=str))
    return r["code"]


if __name__ == "__main__":
    sys.exit(main())

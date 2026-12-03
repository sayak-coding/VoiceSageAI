"""Bring the feed up to the current date and time, then run the scheduled pipeline.

    python -m voicesageai.ops.refresh --engine sqlite

The source system here is synthetic, so "new voices" means re-running the simulator with the end of the feed moved to
now (same seed, so the result is reproducible for a given moment). The raw files in `data/raw` are replaced, the
annotation sample is rebuilt, and `ops.scheduler` runs the pipeline with its usual retries, monitoring and atomic
publish. In a real deployment the first step is replaced by whatever exports the new rows from the source systems;
everything after it is unchanged.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from ..generator.cli import write
from ..generator.config import GeneratorConfig
from ..nlp.annotate import make_annotations
from .scheduler import run_scheduled


def refresh(
    data: str | Path = "data",
    seed: int = 42,
    scale: str = "default",
    dirty_rate: float = 0.02,
    end: str = "today",
    engine: str = "auto",
    keep: int = 5,
    force: bool = False,
    retries: int = 1,
    backoff: float = 30.0,
    progress=None,
) -> dict:
    step = progress or (lambda _id: None)
    data = Path(data)
    as_of = datetime.now().replace(microsecond=0) if end == "today" else None
    end_date = as_of.date() if as_of else date.fromisoformat(end)
    cfg = GeneratorConfig(seed=seed, scale=scale, dirty_rate=dirty_rate, end_date=end_date, as_of=as_of)
    step("generate")
    manifest = write(cfg, data)
    step("annotate")
    labels = pd.read_csv(data / "ground_truth" / "feedback_labels.csv")
    (data / "annotations").mkdir(parents=True, exist_ok=True)
    make_annotations(labels, n=4000, noise=0.04, seed=seed).to_csv(
        data / "annotations" / "annotations.csv", index=False
    )
    step("pipeline")
    result = run_scheduled(
        data / "raw",
        data,
        data / "ground_truth",
        data / "annotations" / "annotations.csv",
        engine,
        retries,
        backoff,
        keep,
        force,
    )
    result["feed_through"] = str(as_of or end_date)
    result["raw_rows"] = manifest["raw_rows"]
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Refresh the feed to the current date and time, then run the pipeline")
    ap.add_argument("--data", default="data")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--scale", default="default", choices=["tiny", "small", "default", "large"])
    ap.add_argument("--dirty-rate", type=float, default=0.02)
    ap.add_argument("--end", default="today", help="'today' (up to this minute) or YYYY-MM-DD")
    ap.add_argument("--engine", default="auto", choices=["auto", "duckdb", "sqlite"])
    ap.add_argument("--keep", type=int, default=5)
    ap.add_argument("--force", action="store_true", help="publish even when monitoring says ALERT")
    a = ap.parse_args(argv)
    r = refresh(
        a.data,
        a.seed,
        a.scale,
        a.dirty_rate,
        a.end,
        a.engine,
        a.keep,
        a.force,
        progress=lambda i: print(f"::step {i}", flush=True),
    )
    print(json.dumps(r, default=str))
    return r["code"]


if __name__ == "__main__":
    sys.exit(main())

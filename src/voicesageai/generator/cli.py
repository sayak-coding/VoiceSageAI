"""Command line: python -m voicesageai.generator --out data --seed 42 --scale default --dirty-rate 0.02"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from datetime import date, datetime
from pathlib import Path

from .config import GeneratorConfig
from .dirty import Injector, to_raw
from .simulate import Simulation
from .textgen import TextGen


def build(cfg: GeneratorConfig):
    sim = Simulation(cfg)
    ds = sim.run()
    raw = to_raw(ds.tables)
    truth = dict(ds.truth)
    defects = None
    if cfg.dirty_rate > 0:
        rng = random.Random(cfg.seed + 1)
        raw, truth, defects = Injector(raw, truth, cfg.dirty_rate, rng, TextGen(rng, sim.themes)).run()
    return ds, raw, truth, defects


def write(cfg: GeneratorConfig, out: Path) -> dict:
    ds, raw, truth, defects = build(cfg)
    (out / "raw").mkdir(parents=True, exist_ok=True)
    (out / "ground_truth").mkdir(parents=True, exist_ok=True)
    hashes = {}
    for name, df in raw.items():
        p = out / "raw" / f"{name}.csv"
        df.to_csv(p, index=False, encoding="utf-8", lineterminator="\n")
        hashes[name] = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    ds.planted.to_csv(out / "ground_truth" / "planted_issues.csv", index=False, encoding="utf-8", lineterminator="\n")
    for name, df in truth.items():
        df.to_csv(out / "ground_truth" / f"{name}.csv", index=False, encoding="utf-8", lineterminator="\n")
    if defects is not None:
        defects.to_csv(
            out / "ground_truth" / "injected_defects.csv", index=False, encoding="utf-8", lineterminator="\n"
        )
    manifest = dict(
        ds.meta,
        dirty_rate=cfg.dirty_rate,
        raw_rows={k: int(len(v)) for k, v in raw.items()},
        raw_sha256_16=hashes,
        injected_defects=0 if defects is None else int(len(defects)),
    )
    (out / "ground_truth" / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="VoiceSageAI synthetic data generator")
    ap.add_argument("--out", default="data", help="output root (raw/ and ground_truth/ are created)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--scale", default="default", choices=["tiny", "small", "default", "large"])
    ap.add_argument("--dirty-rate", type=float, default=0.02, help="0 = perfectly clean feed")
    ap.add_argument(
        "--end",
        default="scenario",
        help="last day to simulate: 'scenario' (2025-12-31, the tested default), 'today' (up to the current date and "
        "time), or YYYY-MM-DD",
    )
    a = ap.parse_args(argv)
    end, as_of = None, None
    if a.end == "today":
        as_of = datetime.now().replace(microsecond=0)
        end = as_of.date()
    elif a.end != "scenario":
        end = date.fromisoformat(a.end)
    m = write(
        GeneratorConfig(seed=a.seed, scale=a.scale, dirty_rate=a.dirty_rate, end_date=end, as_of=as_of), Path(a.out)
    )
    print(json.dumps(m["raw_rows"]), f"| injected defects: {m['injected_defects']}")


if __name__ == "__main__":
    main()

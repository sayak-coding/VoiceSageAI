"""python -m voicesageai.realdata fetch|prepare|build [--data data_real] [--source data_real/olist_source]

fetch    download the Olist files (about 65 MB) into <source>
prepare  convert them into the pipeline's seven raw files + annotation sample + answer key under <data>
india    benchmark the sentiment model on real Indian-language reviews (IndicSentiment; see scripts/fetch_indic_sentiment.py)
build    fetch (if needed) + prepare + run the full pipeline (landing, cleaning, warehouse, NLP, intelligence) and publish
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from ..contracts import CONTRACTS_DIR, OVERRIDE_ENV

OLIST_CONTRACTS = CONTRACTS_DIR / "datasets" / "olist"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Real-data (Olist) tools")
    ap.add_argument("command", choices=["fetch", "prepare", "build", "india"])
    ap.add_argument("--data", default="data_real", help="output data root (default data_real)")
    ap.add_argument("--source", default=None, help="folder with the Olist CSVs (default <data>/olist_source)")
    ap.add_argument("--engine", default="auto", choices=["auto", "duckdb", "sqlite"])
    ap.add_argument("--annotations", type=int, default=12000, help="size of the training sample")
    ap.add_argument("--india-source", default="data_real/india_source", help="IndicSentiment folder (india command)")
    ap.add_argument(
        "--sim-data", default="data", help="simulated data root used for the zero-shot test (india command)"
    )
    ap.add_argument(
        "--transformer",
        nargs="?",
        const="intfloat/multilingual-e5-small",
        default=None,
        metavar="MODEL",
        help="also benchmark a multilingual transformer (needs pip install sentence-transformers)",
    )
    ap.add_argument("--out", default="data_real/india_benchmark", help="report folder (india command)")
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
    if a.command == "india":
        from . import indic

        enc = None
        if a.transformer:
            from ..nlp.embed import sentence_encoder

            enc = sentence_encoder(a.transformer)
        indic.benchmark(
            Path(a.india_source), Path(a.sim_data), Path(a.out), encoder=enc, encoder_name=a.transformer or ""
        )
        return 0
    os.environ[OVERRIDE_ENV] = str(OLIST_CONTRACTS)  # Brazilian reference values, Portuguese challenge set
    from . import olist

    data = Path(a.data)
    source = Path(a.source) if a.source else data / "olist_source"
    if a.command in ("fetch", "build"):
        got = olist.fetch(source)
        print(f"fetch: {len(got)} file(s) downloaded, rest already present in {source}")
    if a.command in ("prepare", "build"):
        print("prepare:")
        olist.prepare(source, data, a.annotations)
    if a.command == "build":
        from ..ops.scheduler import run_scheduled

        r = run_scheduled(data / "raw", data, data / "ground_truth", data / "annotations" / "annotations.csv",
                          a.engine, retries=0, force=True)  # fmt: skip
        print(f"pipeline: {r}")
        return int(r.get("code", 1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

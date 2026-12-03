"""Download the public IndicSentiment reviews (AI4Bharat, CC0) into data_real/india_source/.

Run from the project folder, inside the virtualenv:
    pip install huggingface_hub pandas pyarrow
    python scripts/fetch_indic_sentiment.py

The dataset ships a loading script that current `datasets` versions refuse to run,
so the data files are fetched directly. If the main branch holds only the script,
the auto-converted parquet branch is used. The script lists what it found and prints
a few rows so the adapter can be written against the real layout.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO = "ai4bharat/IndicSentiment"
OUT = Path("data_real") / "india_source"
DATA_EXT = (".json", ".jsonl", ".csv", ".tsv", ".parquet", ".zip", ".txt")


def main() -> int:
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    try:
        from huggingface_hub import hf_hub_download, list_repo_files
    except ImportError:
        print("Run first:  pip install huggingface_hub pandas pyarrow")
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    revision = None
    files = [f for f in list_repo_files(REPO, repo_type="dataset") if f.lower().endswith(DATA_EXT)]
    print(f"main branch: {len(files)} data file(s)")
    if not files:
        revision = "refs/convert/parquet"
        files = [f for f in list_repo_files(REPO, repo_type="dataset", revision=revision) if f.endswith(".parquet")]
        print(f"parquet branch: {len(files)} file(s)")
    if not files:
        print("No data files found. Paste this output so another route can be chosen.")
        return 2
    got = []
    for f in files:
        try:
            p = hf_hub_download(REPO, f, repo_type="dataset", revision=revision, local_dir=str(OUT))
            got.append(Path(p))
            print(f"  {f}  ({Path(p).stat().st_size:,} bytes)")
        except Exception as e:  # noqa: BLE001 - report and continue
            print(f"  skip {f}: {type(e).__name__}: {str(e)[:150]}")
    import pandas as pd

    for p in got[:2]:
        try:
            if p.suffix == ".parquet":
                df = pd.read_parquet(p)
            elif p.suffix in (".csv", ".tsv"):
                df = pd.read_csv(p, sep="\t" if p.suffix == ".tsv" else ",")
            elif p.suffix in (".json", ".jsonl"):
                df = pd.read_json(p, lines=p.suffix == ".jsonl")
            else:
                continue
            print(f"\n{p.name}: {len(df)} rows, columns {list(df.columns)}")
            print(df.head(3).to_string()[:1200])
        except Exception as e:  # noqa: BLE001
            print(f"could not preview {p.name}: {type(e).__name__}: {str(e)[:150]}")
    print(f"\nsaved under {OUT.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Landing zone: every ingestion run is copied, unchanged, into an immutable run folder with a checksum manifest.

Raw files are never modified in place; all later layers read from the landed copy, so any result can be
traced back to the exact bytes that produced it.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from ..contracts import load_contracts


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while block := fh.read(chunk):
            h.update(block)
    return h.hexdigest()


def count_data_rows(path: Path) -> int:
    """Records in a CSV (quoted newlines respected) excluding the header."""
    import csv

    with path.open("r", encoding="utf-8", newline="") as fh:
        return max(sum(1 for _ in csv.reader(fh)) - 1, 0)


def land(raw_dir: Path, landing_root: Path, run_id: str | None = None, contracts: dict | None = None) -> Path:
    """Copy contract tables from ``raw_dir`` into ``landing_root/run_<id>`` and write ``_manifest.json``."""
    c = contracts or load_contracts()
    raw_dir, landing_root = Path(raw_dir), Path(landing_root)
    run_id = run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = landing_root / f"run_{run_id}"
    if run_dir.exists():
        raise FileExistsError(f"landing run already exists (runs are immutable): {run_dir}")
    run_dir.mkdir(parents=True)
    files = {}
    for table in c["tables"]:
        src = raw_dir / f"{table}.csv"
        if not src.exists():
            shutil.rmtree(run_dir)
            raise FileNotFoundError(f"missing source file for contract table '{table}': {src}")
        dst = run_dir / src.name
        shutil.copy2(src, dst)
        files[table] = {
            "file": src.name,
            "bytes": dst.stat().st_size,
            "rows": count_data_rows(dst),
            "sha256": sha256_file(dst),
            "source_sha256": sha256_file(src),
        }
        if files[table]["sha256"] != files[table]["source_sha256"]:
            raise OSError(f"checksum mismatch after copy for {table}")
    manifest = {
        "run_id": run_id,
        "landed_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_dir": str(raw_dir.resolve()),
        "tables": files,
    }
    (run_dir / "_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return run_dir


def verify(run_dir: Path) -> dict:
    """Re-hash a landed run; raises if any file changed since landing. Returns the manifest."""
    run_dir = Path(run_dir)
    manifest = json.loads((run_dir / "_manifest.json").read_text(encoding="utf-8"))
    for table, meta in manifest["tables"].items():
        if sha256_file(run_dir / meta["file"]) != meta["sha256"]:
            raise ValueError(f"landed file was modified after landing: {meta['file']} ({table})")
    return manifest

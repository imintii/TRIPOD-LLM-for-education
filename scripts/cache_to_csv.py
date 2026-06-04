#!/usr/bin/env python3
"""Convert the Ollama coding cache to per-model CSV files (live, incremental).

The ``code_ollama.py`` script writes its progress to
``data/protocol/ollama_coding_cache.jsonl`` (one record per
(model, paper) call). The ``coded_full_<model>.csv`` file is
only written at the end of the run, which can take hours.

This script reads the cache and produces per-model CSVs that
update as the cache grows, so downstream analysis (cross-model
IRR, RQ1 inventory, etc.) can run on partial data.

Inputs
------
* ``data/protocol/ollama_coding_cache.jsonl``

Outputs
------
* ``data/coding/coded_full_<model>.csv`` for each model in the
  cache (one row per paper, with the 27-item codes and
  descriptive/outcome items).

Run from the project root:
    python3 scripts/cache_to_csv.py
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CACHE = PROJECT_ROOT / "data" / "protocol" / "ollama_coding_cache.jsonl"
OUT_DIR = PROJECT_ROOT / "data" / "coding"

HEADERS = ["id", "source_channel"] + [f"item_{i}" for i in range(1, 28)] + ["rationale"]


def main() -> int:
    if not CACHE.exists():
        print(f"missing {CACHE}", file=sys.stderr)
        return 1
    by_model: dict[str, dict[str, dict]] = defaultdict(dict)
    with CACHE.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if not r.get("ok"):
                continue
            model = r["model"]
            arxiv_id = r["arxiv_id"]
            parsed = r.get("parsed") or {}
            row = {"id": arxiv_id,
                   "source_channel": "arxiv"}
            for j in range(1, 20):
                v = parsed.get(f"item_{j}", 0)
                if isinstance(v, str):
                    try:
                        v = int(v)
                    except ValueError:
                        v = 0
                row[f"item_{j}"] = int(v) if v in (0, 1, 2) else 0
            row["item_20"] = parsed.get("country_first_author", "unknown")
            row["item_21"] = parsed.get("year", "unknown")
            row["item_22"] = parsed.get("ai_role", "unknown")
            row["item_23"] = parsed.get("design", "unknown")
            row["item_24"] = parsed.get("sample_size", "unknown")
            row["item_25"] = parsed.get("reproducibility_verdict", "unknown")
            row["item_26"] = parsed.get("openness", "unknown")
            row["item_27"] = parsed.get("funding_coi", "unknown")
            row["rationale"] = (parsed.get("rationale", "") or "")[:500]
            by_model[model][arxiv_id] = row
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for model, rows in by_model.items():
        safe = model.replace(":", "_").replace("/", "_")
        out = OUT_DIR / f"coded_full_{safe}.csv"
        with out.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=HEADERS)
            w.writeheader()
            w.writerows(rows.values())
        print(f"wrote {len(rows)} records to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

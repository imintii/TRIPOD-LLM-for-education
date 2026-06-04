#!/usr/bin/env python3
"""Stratified sample from the filtered arXiv corpus (Task 2.5 sampling).

Inputs
------
* ``data/corpus/arxiv_filtered.jsonl`` (filtered corpus)
* ``data/corpus/journals_raw.jsonl`` (journal corpus, if available)

Output
------
* ``data/corpus/screened_titles_abstracts.csv`` — every record in the
  audit, with a candidate for title/abstract screening. The format
  matches what scripts/screen_titles.py expects.

This script does *not* run the screening itself; it just prepares
the candidate pool. The screening is a separate step (LLM-assisted).

Strategy
--------
* Strata: 7 (arXiv + 6 journals).
* Target n per stratum: roughly equal (75/7 = ~11 per stratum),
  but the arXiv stratum is the largest (75 records).
* Sampling: random without replacement within each stratum, using
  a fixed seed for reproducibility.

If the journal corpus is empty (no API keys), all 75 records come
from arXiv.
"""
from __future__ import annotations

import csv
import json
import random
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ARXIV = PROJECT_ROOT / "data" / "corpus" / "arxiv_filtered.jsonl"
JOURNALS = PROJECT_ROOT / "data" / "corpus" / "journals_raw.jsonl"
OUT = PROJECT_ROOT / "data" / "corpus" / "screened_titles_abstracts.csv"

TARGET_TOTAL = 150          # n from the spec
TARGET_ARXIV = 75
TARGET_PER_JOURNAL = {
    "Computers and Education": 22,
    "British Journal of Educational Technology": 14,
    "Internet and Higher Education": 9,
    "Computers and Education: Artificial Intelligence": 19,
    "Educational Researcher": 4,
    "Review of Educational Research": 3,
}
SEED = 20260602


def main() -> int:
    rng = random.Random(SEED)
    pool: list[dict] = []

    # arXiv
    if ARXIV.exists():
        arxiv = [json.loads(l) for l in ARXIV.read_text().splitlines() if l.strip()]
        sample = rng.sample(arxiv, min(TARGET_ARXIV, len(arxiv)))
        for r in sample:
            r["source_channel"] = "arxiv"
            r["id"] = r.get("arxiv_id", "")
            r["year"] = r.get("published", "")[:4]
            pool.append(r)

    # Journals
    if JOURNALS.exists():
        journals = [json.loads(l) for l in JOURNALS.read_text().splitlines() if l.strip()]
        # Group by source_journal
        by_source: dict[str, list[dict]] = {}
        for r in journals:
            by_source.setdefault(r.get("source_journal", "?"), []).append(r)
        for src, n in TARGET_PER_JOURNAL.items():
            available = by_source.get(src, [])
            k = min(n, len(available))
            sample = rng.sample(available, k) if k > 0 else []
            for r in sample:
                r["source_channel"] = src
                r["id"] = r.get("doi") or r.get("url") or ""
                r["year"] = r.get("published", "")[:4]
                pool.append(r)
    else:
        # No journal corpus: take the rest from arXiv.
        if ARXIV.exists():
            arxiv = [json.loads(l) for l in ARXIV.read_text().splitlines() if l.strip()]
            extra = TARGET_TOTAL - len(pool)
            extra_sample = rng.sample(arxiv, min(extra, len(arxiv)))
            for r in extra_sample:
                r["source_channel"] = "arxiv"
                r["id"] = r.get("arxiv_id", "")
                r["year"] = r.get("published", "")[:4]
                pool.append(r)

    # Shuffle to prevent position bias in the LLM screen
    rng.shuffle(pool)

    # Write to CSV (the format expected by the screening script).
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "id", "source_channel", "title", "abstract", "year",
            "decision", "reason", "ai_role", "design",
        ])
        w.writeheader()
        for r in pool:
            w.writerow({
                "id": r.get("id", ""),
                "source_channel": r.get("source_channel", ""),
                "title": r.get("title", ""),
                "abstract": r.get("abstract", ""),
                "year": r.get("year", ""),
                "decision": "",
                "reason": "",
                "ai_role": "",
                "design": "",
            })
    print(f"wrote {len(pool)} candidate records to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

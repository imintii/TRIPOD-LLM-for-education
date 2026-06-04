#!/usr/bin/env python3
"""Sample 75 papers from the journal corpus, stratified by journal.

The journal corpus is built from BJET, ER, RER (the journals
whose Crossref records have abstracts). The audit target is
~75 journal papers in the RQ1-RQ4 analyses; we sample 75
from the ~194 papers with abstracts.

Sampling is stratified by source channel. The audit's
target per-journal counts are:
  BJET: ~50 (most papers, most coverage)
  ER:   ~20
  RER:  ~5

The output ``data/corpus/journal_candidates.csv`` has the
same format as ``screened_titles_abstracts.csv`` (post-screen)
so the LLM coder and the analysis pipeline can ingest
the journal papers in the same way as the arXiv candidates.

Run from the project root:
    python3 scripts/sample_journals.py
"""
from __future__ import annotations

import csv
import json
import random
from collections import defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
IN = PROJECT_ROOT / "data" / "corpus" / "journals_raw.jsonl"
OUT = PROJECT_ROOT / "data" / "corpus" / "journal_candidates.csv"

TARGETS = {
    "Computers and Education": 25,
    "British Journal of Educational Technology": 25,
    "Internet and Higher Education": 12,
    "Computers and Education: Artificial Intelligence": 25,
    "Educational Researcher": 8,
    "Review of Educational Research": 5,
}
SEED = 20260602


def main() -> int:
    if not IN.exists():
        print(f"missing {IN}; run build_journal_corpus_crossref.py first", file=__import__("sys").stderr)
        return 1
    by_source: dict[str, list[dict]] = defaultdict(list)
    with IN.open() as f:
        for line in f:
            r = json.loads(line)
            if not r.get("abstract"):
                continue
            by_source[r["source_journal"]].append(r)
    rng = random.Random(SEED)
    pool: list[dict] = []
    for src, target in TARGETS.items():
        avail = by_source.get(src, [])
        k = min(target, len(avail))
        sample = rng.sample(avail, k) if k > 0 else []
        for r in sample:
            r2 = {"id": r.get("doi") or r.get("url") or "",
                  "source_channel": r["source_journal"],
                  "title": r.get("title", ""),
                  "abstract": r.get("abstract", ""),
                  "year": r.get("year") or ""}
            pool.append(r2)
    rng.shuffle(pool)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "id", "source_channel", "title", "abstract", "year",
            "decision", "reason", "ai_role", "design",
        ])
        w.writeheader()
        for r in pool:
            w.writerow({
                "id": r["id"],
                "source_channel": r["source_channel"],
                "title": r["title"],
                "abstract": r["abstract"],
                "year": r["year"],
                "decision": "",
                "reason": "",
                "ai_role": "",
                "design": "",
            })
    print(f"wrote {len(pool)} candidate records to {OUT}")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())

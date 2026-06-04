#!/usr/bin/env python3
"""Filter the raw OAI-PMH corpus to the audit's in-window,
education-relevant subset (Task 2.5 pre-screen).

Inputs
------
* ``data/corpus/arxiv_oai_raw.jsonl`` (raw OAI-PMH harvest)
* ``data/corpus/arxiv_raw.jsonl`` (legacy query API harvest, if any)

Output
------
* ``data/corpus/arxiv_filtered.jsonl`` — the in-window,
  education-relevant subset
* ``data/corpus/filter_stats.json`` — summary statistics

Filter
------
* Published 2025-01-01 to 2026-03-15.
* At least one of: title OR abstract contains any of the
  education keywords (education, learning, students, teaching,
  classroom, K-12, higher education, university, course,
  student, learner, instructor, pedagogy, MOOC).
* Dedup by arXiv ID.

This is a *content filter*, not a PRISMA screen. The next step
(Title/abstract screening) does the formal PRISMA screen.

Run from the project root:
    python3 scripts/filter_arxiv.py
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
IN = PROJECT_ROOT / "data" / "corpus" / "arxiv_oai_raw.jsonl"
OUT = PROJECT_ROOT / "data" / "corpus" / "arxiv_filtered.jsonl"
STATS = PROJECT_ROOT / "data" / "corpus" / "filter_stats.json"

WINDOW_START = date(2025, 1, 1)
WINDOW_END = date(2026, 3, 15)

EDU_PATTERNS = [
    r"\beducation\b", r"\beducational\b", r"\blearning\b",
    r"\bstudents?\b", r"\bteach(?:er|ing|es)?\b", r"\bclassroom\b",
    r"\bK-?12\b", r"\bhigher education\b", r"\buniversit(y|ies)\b",
    r"\bcourses?\b", r"\blearners?\b", r"\binstructors?\b",
    r"\bpedagogy\b", r"\bpedagogical\b", r"\bMOOC\b",
    r"\bcurriculum\b", r"\bK-12\b", r"\bchatbot\b.*\bteach",
    r"\bintelligent tutoring\b", r"\blearning analytics\b",
]
EDU_RE = re.compile("|".join(EDU_PATTERNS), re.IGNORECASE)


def in_window(iso: str) -> bool:
    if not iso:
        return False
    try:
        d = date.fromisoformat(iso[:10])
    except ValueError:
        return False
    return WINDOW_START <= d <= WINDOW_END


def main() -> int:
    if not IN.exists():
        print(f"missing {IN}", file=sys.stderr)
        return 1
    n_in = 0
    n_kept_date = 0
    n_kept_edu = 0
    seen: set[str] = set()
    with IN.open() as fin, OUT.open("w") as fout:
        for line in fin:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            n_in += 1
            if r.get("arxiv_id") in seen:
                continue
            seen.add(r["arxiv_id"])
            if not in_window(r.get("published", "")):
                continue
            n_kept_date += 1
            title = r.get("title", "") or ""
            abstract = r.get("abstract", "") or ""
            if not (EDU_RE.search(title) or EDU_RE.search(abstract)):
                continue
            n_kept_edu += 1
            r["source_channel"] = "arxiv"
            fout.write(json.dumps(r, ensure_ascii=False) + "\n")
    stats = {
        "input_records": n_in,
        "unique_arxiv_ids": len(seen),
        "in_date_window": n_kept_date,
        "in_date_window_and_education_keyword": n_kept_edu,
        "filter_rate_pct": round(100 * n_kept_edu / max(n_in, 1), 2),
    }
    STATS.write_text(json.dumps(stats, indent=2))
    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

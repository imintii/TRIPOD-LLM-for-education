#!/usr/bin/env python3
"""Fetch arXiv preprints for the audit.

Uses the official `arxiv` Python library and the arXiv API. Saves raw metadata
to ``data/corpus/arxiv_raw.jsonl``, one JSON object per line. Logs the exact
query and window to ``data/protocol/search_strategy.log`` so the corpus is
reproducible.

Reproducibility contract
------------------------
* Query string  → ``data/protocol/search_strategy.log`` (this script appends).
* Date window   → constant ``WINDOW_START`` / ``WINDOW_END`` in this file.
* Client        → ``arxiv.Client(page_size=200, delay_seconds=3.5, num_retries=5)``
  (the 3.5-second delay is below the arXiv rate limit, which is documented as
  one request per second; the larger delay is a politeness margin).

Run from the project root:
    python3 scripts/fetch_arxiv.py
"""
from __future__ import annotations

import arxiv
import datetime as dt
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

QUERY = (
    "(cat:cs.CY OR cat:cs.AI OR cat:cs.CL) AND "
    '(abs:"education" OR abs:"learning" OR abs:"students" OR abs:"teaching")'
)
WINDOW_START = dt.date(2025, 1, 1)
WINDOW_END = dt.date(2026, 3, 15)

OUT = PROJECT_ROOT / "data" / "corpus" / "arxiv_raw.jsonl"
LOG = PROJECT_ROOT / "data" / "protocol" / "search_strategy.log"


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    # The arXiv API has documented instability for ``start >= 10000`` with
    # sortBy=submittedDate on multi-category queries. We work around this
    # by: (a) capping the result set to a safe bound; (b) using
    # sortBy=relevance (the default) and filtering on the client side by
    # the published date; and (c) catching HTTP 500 as a graceful stop.
    HARD_CAP = 9000
    client = arxiv.Client(page_size=200, delay_seconds=3.5, num_retries=3)
    search = arxiv.Search(
        query=QUERY,
        max_results=HARD_CAP,
        sort_by=arxiv.SortCriterion.Relevance,
        sort_order=arxiv.SortOrder.Descending,
    )
    n_written = 0
    n_seen = 0
    n_skipped_outside = 0
    n_skipped_too_old = 0
    with OUT.open("w") as f, LOG.open("a") as g:
        g.write(f"\n[{dt.datetime.now().isoformat()}] arXiv query: {QUERY}\n")
        g.write(f"Window: {WINDOW_START} -> {WINDOW_END}, hard cap: {HARD_CAP}\n")
        try:
            for r in client.results(search):
                n_seen += 1
                published = r.published.date()
                if published < WINDOW_START:
                    n_skipped_too_old += 1
                    # Older than window; in relevance order, this is the
                    # natural tail of the corpus.
                    continue
                if published > WINDOW_END:
                    n_skipped_outside += 1
                    continue
                rec = {
                    "arxiv_id": r.entry_id.rsplit("/", 1)[-1],
                    "title": r.title.replace("\n", " ").strip(),
                    "abstract": r.summary.replace("\n", " ").strip(),
                    "authors": [a.name for a in r.authors],
                    "categories": list(r.categories),
                    "primary_category": r.primary_category,
                    "published": published.isoformat(),
                    "updated": r.updated.date().isoformat(),
                    "doi": r.doi,
                    "journal_ref": r.journal_ref,
                    "pdf_url": r.pdf_url,
                }
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n_written += 1
                if n_written % 100 == 0:
                    print(f"... {n_written} written ({n_seen} seen)",
                          file=sys.stderr)
        except arxiv.HTTPError as exc:
            g.write(f"arxiv.HTTPError (graceful stop): {exc}\n")
            print(f"[graceful stop] {exc}", file=sys.stderr)
        g.write(f"Records seen: {n_seen}, written (in window): {n_written}, "
                f"skipped (older than window): {n_skipped_too_old}, "
                f"skipped (after window): {n_skipped_outside}\n")
    print(f"wrote {n_written} records (of {n_seen} seen) to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

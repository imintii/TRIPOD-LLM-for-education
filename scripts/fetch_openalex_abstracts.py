#!/usr/bin/env python3
"""Fetch abstracts from OpenAlex for Elsevier journal papers.

OpenAlex (https://openalex.org) is a free, open catalogue of
the world's scholarly outputs. It indexes most Elsevier
papers (including Computers and Education, Internet and Higher
Education, Computers and Education: AI) and provides
abstracts in the ``abstract_inverted_index`` field.

This script reads the existing journal corpus
(``data/corpus/journals_raw.jsonl``), queries OpenAlex for any
Elsevier record that has no abstract, and merges the result
back into the JSONL.

Inputs
------
* ``data/corpus/journals_raw.jsonl`` with Elsevier DOIs
  (C&E, IHE, CEAIAI).

Output
------
* ``data/corpus/journals_raw.jsonl`` updated in place: each
  Elsevier record that has a successful abstract fetch
  gets the ``abstract`` field filled.
* ``data/protocol/openalex_abstracts.log`` records the
  per-DOI success/failure.

Run from the project root:
    python3 scripts/fetch_openalex_abstracts.py
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
IN = PROJECT_ROOT / "data" / "corpus" / "journals_raw.jsonl"
LOG = PROJECT_ROOT / "data" / "protocol" / "openalex_abstracts.log"

ELSEVIER_DOI_PREFIXES = (
    "10.1016/j.compedu",
    "10.1016/j.iheduc",
    "10.1016/j.caeai",
)

USER_AGENT = "cte-audit/1.0 (mailto:audit@example.com)"


def reconstruct_abstract(inv: dict) -> str:
    """Reconstruct the abstract text from OpenAlex's inverted index."""
    if not inv:
        return ""
    positions = {}
    for word, locs in inv.items():
        for p in locs:
            positions[p] = word
    if not positions:
        return ""
    return " ".join(positions[k] for k in sorted(positions.keys()))


def fetch_openalex(doi: str) -> dict | None:
    """Fetch a single record's metadata from OpenAlex."""
    url = f"https://api.openalex.org/works/doi:{doi}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as e:
        print(f"  ! http error {doi}: {e}", file=sys.stderr)
        return None


def main() -> int:
    if not IN.exists():
        print(f"missing {IN}", file=sys.stderr)
        return 1
    LOG.parent.mkdir(parents=True, exist_ok=True)
    records = [json.loads(l) for l in IN.read_text().splitlines() if l.strip()]
    elsevier_records = [r for r in records
                       if r.get("doi", "").startswith(ELSEVIER_DOI_PREFIXES)]
    already = [r for r in elsevier_records if r.get("abstract")]
    pending = [r for r in elsevier_records if not r.get("abstract")]
    print(f"Elsevier records: {len(elsevier_records)} total, "
          f"{len(already)} already have abstracts, "
          f"{len(pending)} pending", file=sys.stderr)

    n_ok = 0
    n_fail = 0
    n_no_abstract = 0
    with LOG.open("a") as logf:
        logf.write(f"\n[{time.strftime('%Y-%m-%dT%H:%M:%S')}] "
                    f"OpenAlex fetch for {len(pending)} Elsevier records\n")
        for r in pending:
            doi = r["doi"]
            data = fetch_openalex(doi)
            if data is None:
                logf.write(f"  {doi}: http error\n")
                n_fail += 1
                time.sleep(1.0)
                continue
            inv = data.get("abstract_inverted_index")
            if not inv:
                # Some papers have no abstract on OpenAlex.
                logf.write(f"  {doi}: no abstract on OpenAlex\n")
                n_no_abstract += 1
                time.sleep(0.2)
                continue
            abstract = reconstruct_abstract(inv)
            if abstract and len(abstract) > 80:
                r["abstract"] = abstract
                # Also capture the title and authors from OpenAlex
                # if our record is missing them.
                if not r.get("title") and data.get("title"):
                    r["title"] = data["title"]
                if not r.get("authors") and data.get("authorships"):
                    r["authors"] = ", ".join(
                        a.get("author", {}).get("display_name", "")
                        for a in data["authorships"]
                    ) or r.get("authors", "")
                n_ok += 1
                logf.write(f"  {doi}: ok ({len(abstract)} chars)\n")
            else:
                logf.write(f"  {doi}: empty abstract\n")
                n_no_abstract += 1
            time.sleep(0.2)  # OpenAlex is free but polite
    # Write back.
    with IN.open("w") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"done: ok={n_ok}  no_abstract={n_no_abstract}  fail={n_fail}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

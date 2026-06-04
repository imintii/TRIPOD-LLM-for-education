#!/usr/bin/env python3
"""Ingest academic-search MCP results into the journal corpus inbox.

Inputs
------
* ``data/corpus/mcp_journal_responses/*.txt`` — raw MCP responses, one
  per journal. Each file is the verbatim text returned by the
  ``mcp__academic-search__search_by_topic`` call.

Output
------
* ``data/corpus/journal_inbox.jsonl`` — one normalised record per
  paper, ready for ``build_journal_corpus.py`` to ingest.

The script parses the MCP response format (a "=== Crossref Results ==="
header followed by lines of the form
``Title: ...``, ``Authors: ...``, ``Year: ...``, ``DOI: ...``,
``Venue: ...``, ``Open Access: ...``, ``PDF URL: ...``, ``Abstract: ...``,
``TL;DR: ...``).

The year filter (2025-2026) is applied here. Papers outside the
audit window are dropped.

Run from the project root:
    python3 scripts/ingest_mcp_responses.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MCP_DIR = PROJECT_ROOT / "data" / "corpus" / "mcp_journal_responses"
OUT = PROJECT_ROOT / "data" / "corpus" / "journal_inbox.jsonl"

WINDOW_START = 2025
WINDOW_END = 2026

# Map of journal-name (free-text in MCP response) -> canonical key
# used by build_journal_corpus.py. Matched against the ``Venue:``
# field, case-insensitive, on substring.
JOURNAL_MAP = [
    ("Computers and Education: Artificial Intelligence", "Computers and Education: Artificial Intelligence"),
    ("Computers and Education", "Computers and Education"),
    ("British Journal of Educational Technology", "British Journal of Educational Technology"),
    ("BJET", "British Journal of Educational Technology"),
    ("Internet and Higher Education", "Internet and Higher Education"),
    ("Educational Researcher", "Educational Researcher"),
    ("Review of Educational Research", "Review of Educational Research"),
    # Sometimes the venue has an off-by-one variant; accept fuzzy match
    ("JOURNAL OF EDUCATIONAL COMPUTING RESEARCH", None),  # RAISE paper
    ("Medical Teacher", None),  # AMEE Guide / AITEL
    ("International Journal of Educational Technology in Higher Education", None),
]


def find_journal_key(venue: str, doi: str = "") -> str | None:
    v = venue.lower() if venue else ""
    for needle, key in JOURNAL_MAP:
        if needle.lower() in v and key is not None:
            return key
    # If venue is empty (which happens with the standard search_by_topic
    # response that only includes Title / Authors / Year / DOI), use
    # the DOI prefix as the primary signal. CEAIAI = 10.1016/j.caeai;
    # Computers and Education = 10.1016/j.compedu; BJET = 10.1111/bjet;
    # IHE = 10.1016/j.iheduc; ER = 10.3102/0013189x; RER = 10.3102/00346543.
    if doi:
        d = doi.lower()
        if d.startswith("10.1016/j.caeai"):
            return "Computers and Education: Artificial Intelligence"
        if d.startswith("10.1016/j.compedu"):
            return "Computers and Education"
        if d.startswith("10.1111/bjet"):
            return "British Journal of Educational Technology"
        if d.startswith("10.1016/j.iheduc"):
            return "Internet and Higher Education"
        if d.startswith("10.3102/0013189x"):
            return "Educational Researcher"
        if d.startswith("10.3102/00346543"):
            return "Review of Educational Research"
    return None


def parse_mcp_response(text: str) -> list[dict]:
    """Parse a single MCP response into a list of paper dicts."""
    records = []
    # The MCP response has the format:
    #   === Crossref Results ===
    #   Title: ...
    #   Authors: ...
    #   Year: ...
    #   DOI: ...
    #   Venue: ...
    #   Open Access: ...
    #   PDF URL: ...
    #   Abstract: ...
    #   TL;DR: ...
    # (blank line)
    # Split on the record boundary (the absence of a leading space)
    # and parse each block.
    lines = text.splitlines()
    blocks: list[list[str]] = []
    cur: list[str] = []
    for line in lines:
        if line.startswith("Title:") and cur:
            blocks.append(cur)
            cur = []
        cur.append(line)
    if cur:
        blocks.append(cur)
    for block in blocks:
        rec: dict = {}
        # Each block may have multi-line fields; we need to
        # accumulate until the next "Key: " line.
        # The MCP output uses a strict "Key: value" header on the
        # first line of each field, with the value extending onto
        # subsequent lines. We'll accumulate the value text.
        i = 0
        while i < len(block):
            line = block[i]
            m = re.match(r"^([A-Za-z ]+):\s*(.*)$", line)
            if not m:
                i += 1
                continue
            key, val = m.group(1).strip(), m.group(2).strip()
            # Accumulate subsequent lines that don't start with "Key:".
            j = i + 1
            while j < len(block) and not re.match(r"^[A-Za-z ]+:\s", block[j]):
                val += " " + block[j].strip()
                j += 1
            rec[key] = val.strip()
            i = j
        records.append(rec)
    return records


def is_in_window(rec: dict) -> bool:
    y = rec.get("Year", "").strip()
    if not y.isdigit():
        return False
    return WINDOW_START <= int(y) <= WINDOW_END


def main() -> int:
    if not MCP_DIR.exists():
        MCP_DIR.mkdir(parents=True, exist_ok=True)
        print(f"created {MCP_DIR}; paste MCP responses into .txt files "
              "there and re-run", file=sys.stderr)
        return 0
    n_in = 0
    n_in_window = 0
    by_journal: dict[str, int] = {}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w") as f:
        for txt in sorted(MCP_DIR.glob("*.txt")):
            text = txt.read_text()
            records = parse_mcp_response(text)
            for rec in records:
                n_in += 1
                if not is_in_window(rec):
                    continue
                n_in_window += 1
                venue = rec.get("Venue", "")
                doi = rec.get("DOI", "")
                key = find_journal_key(venue, doi) or "Unmatched"
                if key == "Unmatched":
                    # Use a custom-key file name to keep it
                    # distinguishable; later the operator can
                    # map it to a target journal.
                    key = f"unmatched::{venue[:40]}"
                f.write(json.dumps({
                    "journal": key,
                    "title": rec.get("Title", ""),
                    "authors": rec.get("Authors", ""),
                    "year": rec.get("Year", ""),
                    "doi": rec.get("DOI", ""),
                    "venue": venue,
                    "open_access": rec.get("Open Access", ""),
                    "pdf_url": rec.get("PDF URL", ""),
                    "abstract": rec.get("Abstract", ""),
                    "tldr": rec.get("TL;DR", ""),
                    "source_file": txt.name,
                }, ensure_ascii=False) + "\n")
                by_journal[key] = by_journal.get(key, 0) + 1
    print(f"parsed {n_in} records; {n_in_window} in window (2025-2026)")
    for j, n in sorted(by_journal.items()):
        print(f"  {j}: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

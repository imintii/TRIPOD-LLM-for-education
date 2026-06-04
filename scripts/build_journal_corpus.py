#!/usr/bin/env python3
"""Build the journal corpus using the academic-search MCP for each of the 6
target journals. The MCP returns Crossref-based records with DOI, abstract,
venue (journal name), authors, year, and a short TL;DR.

This script is *not* a wrapper around the MCP directly; it is a *recipe* for
the build: the operator runs the MCP calls interactively (or via a small
wrapper) and pastes the results into data/corpus/journals_raw.jsonl.

Inputs (per journal)
-------------------
* ``mcp__academic-search__search_by_topic`` with:
    topic: "<journal-name> AI OR LLM OR ChatGPT OR machine learning"
    year_start: 2025, year_end: 2026
    limit: 50

Output
------
* ``data/corpus/journals_raw.jsonl`` — one record per article, with:
  doi, title, abstract, authors, published, source_journal, url.

The actual MCP calls are run by the operator (since the MCP is a separate
process); this script ingests the results, normalises them, and writes
the JSONL.

Run from the project root:
    python3 scripts/build_journal_corpus.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
INBOX = PROJECT_ROOT / "data" / "corpus" / "journal_inbox.jsonl"
OUT = PROJECT_ROOT / "data" / "corpus" / "journals_raw.jsonl"

# 6 target journals, in priority order
JOURNALS = [
    ("Computers and Education", "Computers and Education", "10.1016/j.compedu",
     ["artificial intelligence", "machine learning", "ChatGPT",
      "large language model", "LLM", "deep learning",
      "natural language processing", "educational data mining"]),
    ("British Journal of Educational Technology", "BJET", "10.1111/bjet",
     ["artificial intelligence", "machine learning", "ChatGPT",
      "large language model", "LLM", "deep learning"]),
    ("Internet and Higher Education", "IHE", "10.1016/j.iheduc",
     ["artificial intelligence", "machine learning", "ChatGPT",
      "large language model", "LLM"]),
    ("Computers and Education: Artificial Intelligence", "CEAIAI", "10.1016/j.caeai",
     ["artificial intelligence", "machine learning", "ChatGPT",
      "large language model", "LLM", "generative AI"]),
    ("Educational Researcher", "ER", "10.3102/0013189x",
     ["artificial intelligence", "machine learning", "AI"]),
    ("Review of Educational Research", "RER", "10.3102/00346543",
     ["artificial intelligence", "machine learning", "AI",
      "systematic review"]),
]

# Each record is a Crossref / academic-search result, formatted as:
# {
#   "title": "...",
#   "authors": "...",
#   "year": 2025,
#   "doi": "10.xxxx/yyyy",
#   "venue": "Journal Name",
#   "abstract": "...",
#   "tldr": "...",
#   "open_access": "yes/no",
#   "pdf_url": "..."
# }
# The operator collects these from the MCP responses and writes them to
# data/corpus/journal_inbox.jsonl (one JSON per line).
#
# This script reads the inbox, normalises each record, and writes the
# final journals_raw.jsonl.


def normalise(record: dict, source_journal: str) -> dict:
    return {
        "doi": record.get("doi") or record.get("DOI") or "",
        "title": (record.get("title") or "").strip(),
        "abstract": (record.get("abstract") or "").strip(),
        "authors": (record.get("authors") or "").strip(),
        "year": int(record["year"]) if record.get("year") and str(record["year"]).isdigit() else None,
        "published": f"{record.get('year')}-01-01" if record.get("year") else "",
        "url": record.get("pdf_url") or (f"https://doi.org/{record['doi']}" if record.get("doi") else ""),
        "open_access": record.get("open_access", "no"),
        "source_journal": source_journal,
    }


def main() -> int:
    if not INBOX.exists():
        # Create a template inbox file the operator can fill in.
        INBOX.parent.mkdir(parents=True, exist_ok=True)
        INBOX.write_text(
            "# Journal corpus inbox\n"
            "# Each line is a JSON object: {\"journal\": \"<name>\", \"title\": \"...\", "
            "\"doi\": \"...\", \"year\": 2025, \"abstract\": \"...\", \"authors\": \"...\", "
            "\"venue\": \"<name>\", \"tldr\": \"...\", \"pdf_url\": \"...\"}\n"
            "# Run scripts/build_journal_corpus.py to normalise and write "
            "data/corpus/journals_raw.jsonl.\n"
        )
        print(f"created {INBOX}; fill it with records from academic-search MCP "
              "and re-run this script", file=sys.stderr)
        return 0

    n_in = 0
    n_out = 0
    by_journal: dict[str, int] = {}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with INBOX.open() as fin, OUT.open("w") as fout:
        for line in fin:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            n_in += 1
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            journal_key = rec.get("journal", "")
            norm = normalise(rec, journal_key)
            if not norm["doi"] and not norm["title"]:
                continue
            fout.write(json.dumps(norm, ensure_ascii=False) + "\n")
            by_journal[journal_key] = by_journal.get(journal_key, 0) + 1
            n_out += 1
    print(f"inbox: {n_in}  output: {n_out}")
    for j, n in by_journal.items():
        print(f"  {j}: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

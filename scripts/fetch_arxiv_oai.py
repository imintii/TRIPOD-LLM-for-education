#!/usr/bin/env python3
"""Fetch arXiv preprints via the OAI-PMH endpoint (Task 2.1 - alternative).

The OAI-PMH (Open Archives Initiative Protocol for Metadata Harvesting)
endpoint at https://export.arxiv.org/oai2 is designed for bulk metadata
harvest and is *separate* from the regular arXiv API. It does not have
the same rate limits as the query API, and it is the recommended path
for large-scale corpora.

OAI-PMH supports resumption tokens for pagination, which makes it
suitable for harvesting tens of thousands of records.

Inputs
------
Query parameters: ``set`` (arxiv category) + ``from`` (date) + ``until``
(date). We loop over the three target categories (cs.CY, cs.AI, cs.CL)
and over the date range (2025-01-01 to 2026-03-15) in monthly chunks
(15 months * 3 categories = 45 requests).

Output
------
``data/corpus/arxiv_oai_raw.jsonl`` — one JSON object per record.

Run from the project root:
    python3 scripts/fetch_arxiv_oai.py
"""
from __future__ import annotations

import defusedxml.ElementTree as ET
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT = PROJECT_ROOT / "data" / "corpus" / "arxiv_oai_raw.jsonl"
LOG = PROJECT_ROOT / "data" / "protocol" / "oai_fetch.log"

CATEGORIES = ["cs.CY", "cs.AI", "cs.CL"]
# arXiv OAI-PMH set names: archive:subject_class:top_level_subject_class
# e.g. cs.AI -> "cs:cs:AI", cs.CY -> "cs:cs:CY", cs.CL -> "cs:cs:CL"
CATEGORY_SETS = {cat: f"cs:cs:{cat.split('.')[1]}" for cat in CATEGORIES}
WINDOW_START = date(2025, 1, 1)
WINDOW_END = date(2026, 3, 15)
OAI_BASE = "https://export.arxiv.org/oai2"
NS = {"oai": "http://www.openarchives.org/OAI/2.0/",
      "arxiv": "http://arxiv.org/OAI/arXiv/"}


def fetch_chunk(set_spec: str, from_d: date, until_d: date) -> list[dict]:
    """Fetch one month of one category via OAI-PMH, paginating via resumptionToken."""
    records: list[dict] = []
    params = {
        "verb": "ListRecords",
        "set": set_spec,
        "from": from_d.strftime("%Y-%m-%d"),
        "until": until_d.strftime("%Y-%m-%d"),
        "metadataPrefix": "arXiv",
    }
    url = f"{OAI_BASE}?{urllib.parse.urlencode(params)}"
    n_pages = 0
    while url:
        n_pages += 1
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                body = r.read().decode("utf-8", errors="replace")
        except Exception as exc:
            print(f"[error] {set_spec} {from_d}..{until_d}: {exc}", file=sys.stderr)
            return records
        root = ET.fromstring(body)
        # Extract records.
        for rec in root.findall(".//oai:record", NS):
            arxiv_id_el = rec.find(".//arxiv:id", NS)
            if arxiv_id_el is None or not arxiv_id_el.text:
                continue
            arxiv_id = arxiv_id_el.text.strip()
            title_el = rec.find(".//arxiv:title", NS)
            abstract_el = rec.find(".//arxiv:abstract", NS)
            created_el = rec.find(".//arxiv:created", NS)
            updated_el = rec.find(".//arxiv:updated", NS)
            doi_el = rec.find(".//arxiv:doi", NS)
            journal_ref_el = rec.find(".//arxiv:journal-ref", NS)
            categories_el = rec.find(".//arxiv:categories", NS)
            authors_el = rec.findall(".//arxiv:author/arxiv:keyname", NS)
            # First names are in arxiv:author/arxiv:forenames
            forenames_els = rec.findall(".//arxiv:author/arxiv:forenames", NS)
            authors = []
            for k, f in zip(authors_el, forenames_els):
                k_text = (k.text or "").strip() if k is not None else ""
                f_text = (f.text or "").strip() if f is not None else ""
                if k_text or f_text:
                    authors.append(f"{f_text} {k_text}".strip())
            rec_dict = {
                "arxiv_id": arxiv_id,
                "title": (title_el.text or "").strip().replace("\n", " ")
                if title_el is not None else "",
                "abstract": (abstract_el.text or "").strip().replace("\n", " ")
                if abstract_el is not None else "",
                "authors": authors,
                "categories": (categories_el.text or "").strip().split()
                if categories_el is not None else [],
                "published": (created_el.text or "")[:10]
                if created_el is not None and created_el.text else "",
                "updated": (updated_el.text or "")[:10]
                if updated_el is not None and updated_el.text else "",
                "doi": (doi_el.text or "").strip() if doi_el is not None else None,
                "journal_ref": (journal_ref_el.text or "").strip()
                if journal_ref_el is not None else None,
            }
            records.append(rec_dict)
        # Resumption token for next page.
        rt_el = root.find(".//oai:resumptionToken", NS)
        if rt_el is not None and rt_el.text:
            url = f"{OAI_BASE}?verb=ListRecords&resumptionToken={urllib.parse.quote(rt_el.text)}"
            time.sleep(0.5)  # be polite
        else:
            url = None
    return records


def month_chunks(start: date, end: date) -> list[tuple[date, date]]:
    """Yield (month_start, month_end) pairs covering [start, end] inclusive."""
    chunks = []
    cur = date(start.year, start.month, 1)
    while cur <= end:
        # End of this month.
        if cur.month == 12:
            nxt = date(cur.year + 1, 1, 1)
        else:
            nxt = date(cur.year, cur.month + 1, 1)
        month_end = min(nxt - timedelta(days=1), end)
        chunks.append((cur, month_end))
        cur = nxt
    return chunks


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    seen_ids: set[str] = set()
    n_total = 0
    with OUT.open("w") as f, LOG.open("a") as g:
        for cat, set_spec in CATEGORY_SETS.items():
            for m_start, m_end in month_chunks(WINDOW_START, WINDOW_END):
                # OAI-PMH requires from < until.
                from_d = m_start.strftime("%Y-%m-%d")
                until_d = m_end.strftime("%Y-%m-%d")
                g.write(f"[{cat} -> {set_spec}] {from_d}..{until_d} ... ")
                records = fetch_chunk(set_spec, m_start, m_end)
                n_new = 0
                for r in records:
                    if r["arxiv_id"] in seen_ids:
                        continue
                    seen_ids.add(r["arxiv_id"])
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
                    n_new += 1
                g.write(f"wrote {n_new} (of {len(records)} returned)\n")
                n_total += n_new
                print(f"  {cat} {from_d}..{until_d}: {n_new} new", file=sys.stderr)
    print(f"wrote {n_total} unique records to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

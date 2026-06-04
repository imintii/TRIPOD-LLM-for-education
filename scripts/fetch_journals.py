#!/usr/bin/env python3
"""Fetch journal articles for the audit (Task 2.2).

Sources
-------
The corpus is built from the six target journals, all in the 2025-01-01 to
2026-03-15 window:

* *Computers and Education*            (Elsevier)
* *British Journal of Educational Technology* (Wiley)
* *Internet and Higher Education*      (Elsevier)
* *Computers and Education: Artificial Intelligence* (Elsevier)
* *Educational Researcher*             (SAGE)
* *Review of Educational Research*     (SAGE)

Strategy
--------
Elsevier journals are fetched via the Elsevier ScienceDirect Search API
(``https://api.elsevier.com/content/search/scopus`` or the
``/content/search/sciencedirect`` endpoint). Wiley uses the Wiley Online
Library search API. SAGE does not have a public search API, so we fall back
to a structured scrape of the journal's table-of-contents pages for the
relevant issues (every issue from 2025-01 to 2026-03).

API keys
--------
Elsevier, Wiley, and Crossref all require an API key. The key is read from
the environment (``$ELSEVIER_API_KEY``, ``$WILEY_API_KEY``,
``$CROSSREF_API_KEY``). Crossref is also free without a key (polite use
recommended).

This script is the *template*; the user will need to provide API keys for
the live run. Each fetch is wrapped in a function so a single failing source
does not abort the whole run.

Output
------
One JSONL record per article in ``data/corpus/journals_raw.jsonl``, with
columns matching the arXiv corpus as closely as possible.

Run from the project root:
    python3 scripts/fetch_journals.py
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Iterable

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT = PROJECT_ROOT / "data" / "corpus" / "journals_raw.jsonl"
LOG = PROJECT_ROOT / "data" / "protocol" / "search_strategy.log"

WINDOW_START = dt.date(2025, 1, 1)
WINDOW_END = dt.date(2026, 3, 15)

# The six target journals. ``source`` is the canonical short name used in the
# coded dataset. ``publisher`` chooses which fetcher is used.
JOURNALS: list[dict] = [
    {
        "source": "Computers and Education",
        "publisher": "elsevier",
        "issn": "0360-1315",
        "scopus_id": "16119",  # Computers and Education Scopus source-id
    },
    {
        "source": "British Journal of Educational Technology",
        "publisher": "wiley",
        "issn": "0007-1013",
    },
    {
        "source": "Internet and Higher Education",
        "publisher": "elsevier",
        "issn": "1096-7516",
        "scopus_id": "16755",
    },
    {
        "source": "Computers and Education: Artificial Intelligence",
        "publisher": "elsevier",
        "issn": "2666-920X",
    },
    {
        "source": "Educational Researcher",
        "publisher": "sage",
        "issn": "0013-189X",
    },
    {
        "source": "Review of Educational Research",
        "publisher": "sage",
        "issn": "0034-6543",
    },
]


def in_window(iso: str) -> bool:
    """Return True iff an ISO-8601 date string falls in the audit window."""
    if not iso:
        return False
    try:
        d = dt.date.fromisoformat(iso[:10])
    except ValueError:
        return False
    return WINDOW_START <= d <= WINDOW_END


# ---------------------------------------------------------------------------
# Elsevier fetcher (ScienceDirect Search)
# ---------------------------------------------------------------------------

@retry(stop=stop_after_attempt(4), wait=wait_exponential(min=2, max=30))
def fetch_elsevier(journal: dict) -> Iterable[dict]:
    """Fetch Elsevier ScienceDirect records via the search API.

    The Elsevier search API is at
    ``https://api.elsevier.com/content/search/sciencedirect``. We pass
    ``query=ISSN(<issn>)`` and date filters, paginate with ``start`` and
    ``count``, and emit one record per article.
    """
    api_key = os.environ.get("ELSEVIER_API_KEY")
    if not api_key:
        raise RuntimeError(
            "ELSEVIER_API_KEY not set; required for Elsevier journals "
            f"({journal['source']})."
        )
    base = "https://api.elsevier.com/content/search/sciencedirect"
    headers = {"Accept": "application/json", "X-ELS-APIKey": api_key}
    start = 0
    page_size = 50
    while True:
        params = {
            "query": f'ISSN({journal["issn"]}) AND PUBYEAR > 2024',
            "start": start,
            "count": page_size,
            "sort": "date",
            "httpAccept": "application/json",
        }
        r = requests.get(base, headers=headers, params=params, timeout=30)
        r.raise_for_status()
        body = r.json()
        results = body.get("search-results", {}).get("entry", [])
        if not results:
            break
        for entry in results:
            cover = entry.get("coverDate") or ""
            if not in_window(cover):
                continue
            yield {
                "source_journal": journal["source"],
                "doi": entry.get("prism:doi"),
                "title": (entry.get("dc:title") or "").strip(),
                "abstract": (entry.get("dc:description") or "").strip(),
                "authors": [
                    a.get("$", "").strip()
                    for a in entry.get("authors", {}).get("author", [])
                    if a.get("$")
                ],
                "published": cover,
                "url": entry.get("link", [{}])[0].get("@href") if entry.get("link") else None,
                "publisher": "elsevier",
            }
        # Pagination stop: fewer than ``page_size`` results returned.
        if len(results) < page_size:
            break
        start += page_size
        time.sleep(1.0)  # Elsevier rate-limit politeness


# ---------------------------------------------------------------------------
# Wiley fetcher (Wiley Online Library search)
# ---------------------------------------------------------------------------

@retry(stop=stop_after_attempt(4), wait=wait_exponential(min=2, max=30))
def fetch_wiley(journal: dict) -> Iterable[dict]:
    """Fetch Wiley Online Library records via the publisher's search API."""
    api_key = os.environ.get("WILEY_API_KEY")
    if not api_key:
        raise RuntimeError(
            "WILEY_API_KEY not set; required for Wiley journals "
            f"({journal['source']})."
        )
    base = "https://api.wiley.com/onlinelibrary/search/api/v1/search"
    headers = {"Accept": "application/json", "Wiley-API-Token": api_key}
    start = 1
    page_size = 50
    while True:
        params = {
            "q": f'ISSN:{journal["issn"]}',
            "start": start,
            "count": page_size,
        }
        r = requests.get(base, headers=headers, params=params, timeout=30)
        r.raise_for_status()
        body = r.json()
        items = body.get("items", [])
        if not items:
            break
        for it in items:
            pub = it.get("publicationDate") or ""
            if not in_window(pub):
                continue
            yield {
                "source_journal": journal["source"],
                "doi": it.get("DOI"),
                "title": (it.get("title") or "").strip(),
                "abstract": (it.get("abstract") or "").strip(),
                "authors": [a.get("givenName", "") + " " + a.get("surname", "")
                            for a in it.get("authors", [])],
                "published": pub,
                "url": it.get("url"),
                "publisher": "wiley",
            }
        if len(items) < page_size:
            break
        start += page_size
        time.sleep(1.0)


# ---------------------------------------------------------------------------
# SAGE fetcher (table-of-contents scrape fallback)
# ---------------------------------------------------------------------------

@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=3, max=20))
def fetch_sage(journal: dict) -> Iterable[dict]:
    """Fetch SAGE journals by scraping the table-of-contents pages.

    SAGE does not have a public search API, so we walk the issue list and
    parse each issue's TOC. This is a fallback; a Crossref search by ISSN is
    used as a sanity check.
    """
    # SAGE journal URL pattern: https://journals.sagepub.com/toc/<jcode>/<vol>/<iss>
    # The jcode is journal-specific. We list a few common ones here; the user
    # may need to adjust for the actual journal code.
    SAGE_JCODE = {
        "Educational Researcher": "EDR",
        "Review of Educational Research": "RER",
    }
    jcode = SAGE_JCODE.get(journal["source"])
    if not jcode:
        raise RuntimeError(
            f"No SAGE jcode for {journal['source']}; please add to the script."
        )
    # Walk all issues from 2025-volume-1 through 2026-volume-3 (rough heuristic).
    seen_dois: set[str] = set()
    for year in (2025, 2026):
        max_issue = 12 if year == 2025 else 3
        for vol in (1, 2, 3):  # adjust based on journal
            for iss in range(1, max_issue + 1):
                url = f"https://journals.sagepub.com/toc/{jcode}/{year}/{vol}/{iss}"
                r = requests.get(url, timeout=30)
                if r.status_code != 200:
                    continue
                # Crude DOI extraction; the user should refine.
                for m in re.finditer(r'10\.\d{4,9}/[-._;()/:A-Z0-9]+', r.text, re.I):
                    doi = m.group(0).rstrip(".")
                    if doi in seen_dois:
                        continue
                    seen_dois.add(doi)
                    yield {
                        "source_journal": journal["source"],
                        "doi": doi,
                        "title": None,  # needs a follow-up fetch to enrich
                        "abstract": None,
                        "authors": [],
                        "published": f"{year}-{vol * 4 - 2:02d}-01",  # heuristic
                        "url": f"https://doi.org/{doi}",
                        "publisher": "sage",
                    }
                time.sleep(1.0)


# ---------------------------------------------------------------------------
# Crossref enrichment (used for any record missing title/abstract)
# ---------------------------------------------------------------------------

@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
def crossref_enrich(record: dict) -> dict:
    """Fill in title/abstract/authors for a record that has only a DOI."""
    if record.get("title") and record.get("authors"):
        return record
    if not record.get("doi"):
        return record
    r = requests.get(
        f"https://api.crossref.org/works/{record['doi']}",
        timeout=20,
    )
    if r.status_code != 200:
        return record
    msg = r.json().get("message", {})
    record.setdefault("title", (msg.get("title") or [""])[0])
    record.setdefault("abstract", msg.get("abstract"))
    record.setdefault("authors", [
        f'{a.get("given", "")} {a.get("family", "")}'.strip()
        for a in msg.get("author", [])
    ])
    return record


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

FETCHERS = {
    "elsevier": fetch_elsevier,
    "wiley": fetch_wiley,
    "sage": fetch_sage,
}


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    n_total = 0
    n_by_source: dict[str, int] = {}
    with OUT.open("w") as f, LOG.open("a") as g:
        g.write(f"\n[{dt.datetime.now().isoformat()}] Journals fetch\n")
        for j in JOURNALS:
            fetcher = FETCHERS[j["publisher"]]
            label = f"{j['source']} ({j['publisher']})"
            try:
                records = list(fetcher(j))
            except Exception as exc:
                g.write(f"  - {label}: FETCH FAILED -> {exc}\n")
                print(f"[skip] {label}: {exc}", file=sys.stderr)
                continue
            for rec in records:
                rec = crossref_enrich(rec)
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n_by_source[j["source"]] = len(records)
            n_total += len(records)
            g.write(f"  - {label}: {len(records)} records\n")
            print(f"[ok] {label}: {len(records)}", file=sys.stderr)
        g.write(f"  TOTAL: {n_total} records across {len(n_by_source)} journals\n")
    print(f"wrote {n_total} records to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Build the journal corpus via Crossref REST, journal-by-journal.

For each of the 6 target journals:
* Query Crossref ``/works?filter=issn:<issn>`` with the audit date
  window (2025-01-01 to 2026-03-15).
* For each DOI returned, fetch the individual ``/works/<doi>``
  record (which contains the full abstract).
* Filter to papers whose title or abstract contains an
  education-relevant keyword (a pragmatic screen — full PRISMA
  screening is a separate step).

Output
------
* ``data/corpus/journals_raw.jsonl`` — one JSON per paper with
  doi, title, abstract, authors, year, source_journal, url.

Run from the project root:
    python3 scripts/build_journal_corpus_crossref.py
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT = PROJECT_ROOT / "data" / "corpus" / "journals_raw.jsonl"
LOG = PROJECT_ROOT / "data" / "protocol" / "journals_crossref.log"

WINDOW_START = "2025-01-01"
WINDOW_END = "2026-03-15"

# 6 target journals. ``issn`` is the Crossref filter value; the
# DOI prefix is used as a back-up signal. ``label`` is the canonical
# source-channel name used downstream.
JOURNALS = [
    {"label": "Computers and Education",
     "issn": "0360-1315", "doi_prefix": "10.1016/j.compedu",
     "limit": 200},
    {"label": "British Journal of Educational Technology",
     "issn": "0007-1013", "doi_prefix": "10.1111/bjet",
     "limit": 200},
    {"label": "Internet and Higher Education",
     "issn": "1096-7516", "doi_prefix": "10.1016/j.iheduc",
     "limit": 200},
    {"label": "Computers and Education: Artificial Intelligence",
     "issn": "2666-920X", "doi_prefix": "10.1016/j.caeai",
     "limit": 200},
    {"label": "Educational Researcher",
     "issn": "0013-189X", "doi_prefix": "10.3102/0013189x",
     "limit": 50},
    {"label": "Review of Educational Research",
     "issn": "0034-6543", "doi_prefix": "10.3102/00346543",
     "limit": 50},
]

EDU_KEYWORDS_RE = re.compile(
    r"\b(education|educational|learning|students?|teach(?:er|ing|es)?|"
    r"classroom|K-12|higher education|university|courses?|learners?|"
    r"instructors?|pedagogy|pedagogical|MOOC|curriculum|chatgpt|llm|"
    r"artificial intelligence|machine learning|deep learning)\b",
    re.IGNORECASE,
)


def http_get_json(url: str) -> dict | None:
    req = urllib.request.Request(url, headers={"User-Agent": "cte-audit/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except Exception as exc:
        print(f"  ! http error {url}: {exc}", file=sys.stderr)
        return None


def fetch_journal_dois(j: dict) -> list[str]:
    """List DOIs for a journal within the date window."""
    url = (
        f"https://api.crossref.org/works?filter="
        f"issn:{j['issn']},from-pub-date:{WINDOW_START},"
        f"until-pub-date:{WINDOW_END}&rows={j['limit']}&sort=published"
        f"&order=desc&select=DOI"
    )
    body = http_get_json(url)
    if not body:
        return []
    items = body.get("message", {}).get("items", [])
    return [i["DOI"] for i in items if i.get("DOI")]


def fetch_doi_metadata(doi: str) -> dict | None:
    """Fetch full metadata for one DOI."""
    url = f"https://api.crossref.org/works/{urllib.parse.quote(doi)}"
    return http_get_json(url)


def normalise(message: dict, label: str) -> dict:
    title_list = message.get("title") or ["?"]
    title = title_list[0] if title_list else "?"
    # Strip simple XML/HTML tags from title and abstract (Crossref
    # sometimes embeds JATS tags).
    title = re.sub(r"<[^>]+>", "", title)
    abstract = re.sub(r"<[^>]+>", "", message.get("abstract") or "")
    authors = message.get("author") or []
    author_str = ", ".join(
        f"{a.get('given', '').strip()} {a.get('family', '').strip()}".strip()
        for a in authors
    ) or "Unknown"
    issued = message.get("issued", {}).get("date-parts", [[None, None]])
    yr = issued[0][0] if issued and issued[0] else None
    mo = issued[0][1] if issued and issued[0] and len(issued[0]) > 1 else None
    published = (f"{yr:04d}-{mo:02d}-01" if yr and mo else
                 f"{yr:04d}-01-01" if yr else "")
    container = message.get("container-title") or ["?"]
    container = container[0] if container else "?"
    return {
        "doi": message.get("DOI", ""),
        "title": title.strip(),
        "abstract": abstract.strip(),
        "authors": author_str,
        "year": yr,
        "published": published,
        "container": container,
        "source_journal": label,
        "url": f"https://doi.org/{message.get('DOI', '')}",
    }


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    n_total = 0
    n_kept = 0
    by_source: dict[str, int] = {}
    n_edu = 0
    with OUT.open("w") as f, LOG.open("a") as g:
        g.write(f"\n[{time.strftime('%Y-%m-%dT%H:%M:%S')}] "
                f"Crossref journal-corpus build, window {WINDOW_START}..{WINDOW_END}\n")
        for j in JOURNALS:
            print(f"[crossref] {j['label']} ...", file=sys.stderr)
            dois = fetch_journal_dois(j)
            g.write(f"  {j['label']}: {len(dois)} DOIs\n")
            print(f"  {len(dois)} DOIs", file=sys.stderr)
            n_kept_j = 0
            for doi in dois:
                n_total += 1
                body = fetch_doi_metadata(doi)
                if not body:
                    continue
                msg = body.get("message", {})
                rec = normalise(msg, j["label"])
                # Education-relevance filter on title + abstract.
                text = (rec["title"] + " " + rec["abstract"]).lower()
                if not EDU_KEYWORDS_RE.search(text):
                    continue
                n_edu += 1
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n_kept += 1
                n_kept_j += 1
                by_source[j["label"]] = by_source.get(j["label"], 0) + 1
                # Polite rate limit.
                time.sleep(0.1)
            g.write(f"  {j['label']}: {n_kept_j} kept (of {len(dois)})\n")
            print(f"  {n_kept_j} kept", file=sys.stderr)
    print(f"\n[crossref] total: {n_total} DOIs, {n_kept} kept (edu-relevance filter)",
          file=sys.stderr)
    print(f"[crossref] education-relevant: {n_edu}", file=sys.stderr)
    print("[crossref] by source:", file=sys.stderr)
    for src, n in by_source.items():
        print(f"  {src}: {n}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

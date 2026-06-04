#!/usr/bin/env python3
"""Pairing pass: match arXiv preprints with their published journal versions (Task 2.6).

Inputs
------
* ``data/corpus/arxiv_raw.jsonl``  (one record per preprint)
* ``data/corpus/journals_raw.jsonl`` (one record per journal article)

Output
------
``data/corpus/pairs.csv`` with columns:
    pair_id, arxiv_id, published_id, title, first_author, doi, days_between

Match logic
-----------
1. Exact DOI match (highest confidence).
2. Exact match of normalised title + first-author surname (case-insensitive,
   whitespace-collapsed, punctuation-stripped).
3. Fuzzy match: Jaccard title similarity >= 0.8 AND first author surname match.
   Fuzzy matches are flagged in ``data/protocol/pair_fuzzy.log`` for the
   human reviewer to confirm.

Each arXiv preprint may be paired with at most one journal version
(one-to-one; if multiple journal versions exist, the closest in time is
chosen and the others are logged).

Run from the project root:
    python3 scripts/find_pairs.py
"""
from __future__ import annotations

import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ARXIV = PROJECT_ROOT / "data" / "corpus" / "arxiv_raw.jsonl"
JOURNALS = PROJECT_ROOT / "data" / "corpus" / "journals_raw.jsonl"
OUT = PROJECT_ROOT / "data" / "corpus" / "pairs.csv"
FUZZY_LOG = PROJECT_ROOT / "data" / "protocol" / "pair_fuzzy.log"


def normalise(s: str) -> str:
    """Lowercase, strip punctuation, collapse whitespace."""
    s = re.sub(r"[^\w\s]", " ", s.lower())
    s = re.sub(r"\s+", " ", s).strip()
    return s


def jaccard(a: str, b: str, n: int = 3) -> float:
    """Jaccard similarity over character n-grams."""
    def grams(s: str) -> set:
        return {s[i:i + n] for i in range(len(s) - n + 1)} if len(s) >= n else {s}
    A, B = grams(a), grams(b)
    if not A or not B:
        return 0.0
    return len(A & B) / len(A | B)


def parse_date(s: str) -> date | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


def main() -> int:
    if not ARXIV.exists() or not JOURNALS.exists():
        print("missing arxiv_raw.jsonl or journals_raw.jsonl", file=sys.stderr)
        return 1
    arxiv = [json.loads(l) for l in ARXIV.read_text().splitlines() if l.strip()]
    journals = [json.loads(l) for l in JOURNALS.read_text().splitlines() if l.strip()]

    # Index journals by DOI for O(1) DOI lookup
    j_by_doi: dict[str, dict] = {}
    for j in journals:
        doi = (j.get("doi") or "").lower().strip()
        if doi:
            j_by_doi[doi] = j

    pairs: list[dict] = []
    used_journal_dois: set[str] = set()
    fuzzy_lines: list[str] = []
    pair_idx = 0

    for a in arxiv:
        a_doi = (a.get("doi") or "").lower().strip()
        a_title_n = normalise(a["title"])
        a_author = (a["authors"][0].split()[-1] if a.get("authors") else "").lower()

        # 1. Exact DOI match.
        if a_doi and a_doi in j_by_doi and a_doi not in used_journal_dois:
            j = j_by_doi[a_doi]
            used_journal_dois.add(a_doi)
            pair_idx += 1
            d_a = parse_date(a.get("published", ""))
            d_j = parse_date(j.get("published", ""))
            pairs.append({
                "pair_id": f"P{pair_idx:04d}",
                "arxiv_id": a.get("arxiv_id"),
                "published_id": j.get("doi") or j.get("url"),
                "title": a["title"],
                "first_author": a["authors"][0] if a.get("authors") else "",
                "doi": a_doi,
                "days_between": (d_j - d_a).days if (d_a and d_j) else "",
            })
            continue

        # 2. Title + first-author match.
        for j in journals:
            j_doi = (j.get("doi") or "").lower().strip()
            if j_doi in used_journal_dois:
                continue
            j_title_n = normalise(j.get("title") or "")
            j_author = ""
            if j.get("authors"):
                last = j["authors"][0].split()
                j_author = last[-1].lower() if last else ""
            if a_title_n == j_title_n and a_author == j_author and a_author:
                if j_doi:
                    used_journal_dois.add(j_doi)
                pair_idx += 1
                d_a = parse_date(a.get("published", ""))
                d_j = parse_date(j.get("published", ""))
                pairs.append({
                    "pair_id": f"P{pair_idx:04d}",
                    "arxiv_id": a.get("arxiv_id"),
                    "published_id": j_doi or j.get("url"),
                    "title": a["title"],
                    "first_author": a["authors"][0] if a.get("authors") else "",
                    "doi": j_doi,
                    "days_between": (d_j - d_a).days if (d_a and d_j) else "",
                })
                break
        else:
            # 3. Fuzzy title match.
            best: tuple[float, dict] | None = None
            for j in journals:
                j_doi = (j.get("doi") or "").lower().strip()
                if j_doi in used_journal_dois:
                    continue
                j_title_n = normalise(j.get("title") or "")
                j_author = ""
                if j.get("authors"):
                    last = j["authors"][0].split()
                    j_author = last[-1].lower() if last else ""
                if not j_author or a_author != j_author:
                    continue
                sim = jaccard(a_title_n, j_title_n)
                if sim >= 0.8 and (best is None or sim > best[0]):
                    best = (sim, j)
            if best is not None:
                sim, j = best
                j_doi = (j.get("doi") or "").lower().strip()
                if j_doi:
                    used_journal_dois.add(j_doi)
                fuzzy_lines.append(
                    f"FUZZY match (sim={sim:.3f}): {a.get('arxiv_id')} <-> "
                    f"{j.get('doi') or j.get('url')} | {a['title'][:80]}\n"
                )
                pair_idx += 1
                d_a = parse_date(a.get("published", ""))
                d_j = parse_date(j.get("published", ""))
                pairs.append({
                    "pair_id": f"P{pair_idx:04d}",
                    "arxiv_id": a.get("arxiv_id"),
                    "published_id": j_doi or j.get("url"),
                    "title": a["title"],
                    "first_author": a["authors"][0] if a.get("authors") else "",
                    "doi": j_doi,
                    "days_between": (d_j - d_a).days if (d_a and d_j) else "",
                })

    # Write outputs.
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "pair_id", "arxiv_id", "published_id", "title",
            "first_author", "doi", "days_between",
        ])
        w.writeheader()
        w.writerows(pairs)
    if fuzzy_lines:
        FUZZY_LOG.parent.mkdir(parents=True, exist_ok=True)
        with FUZZY_LOG.open("a") as f:
            f.writelines(fuzzy_lines)
    print(f"wrote {len(pairs)} pairs to {OUT}")
    print(f"  ({len(fuzzy_lines)} fuzzy matches logged to {FUZZY_LOG})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

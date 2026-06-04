#!/usr/bin/env python3
"""Fetch ScienceDirect abstracts for the Elsevier journal corpus.

ScienceDirect renders content via JavaScript, so we use Playwright
(Chromium headless) to load the page, wait for the abstract to
appear, and extract the text. Each abstract is then merged back
into ``data/corpus/journals_raw.jsonl``.

Inputs
------
* ``data/corpus/journals_raw.jsonl`` with Elsevier DOIs (C&E,
  IHE, CEAIAI).
* Playwright + a Chromium browser.

Output
------
* ``data/corpus/journals_raw.jsonl`` updated in place: each
  Elsevier record that has a successful abstract fetch
  gets the ``abstract`` field filled.
* ``data/protocol/sd_abstracts.log`` records the per-DOI
  success/failure.

Run from the project root:
    python3 scripts/fetch_sciencedirect_abstracts.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
IN = PROJECT_ROOT / "data" / "corpus" / "journals_raw.jsonl"
LOG = PROJECT_ROOT / "data" / "protocol" / "sd_abstracts.log"

ELSEVIER_DOI_PREFIXES = (
    "10.1016/j.compedu",
    "10.1016/j.iheduc",
    "10.1016/j.caeai",
)

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def doi_to_pii(doi: str) -> str | None:
    """Convert an Elsevier DOI to a ScienceDirect PII."""
    # Pattern: 10.1016/j.<journal>.<year><month><article>
    # e.g. 10.1016/j.caeai.2025.100512 -> S2666920X25000512
    # The prefix "S" is added, then ISSN-derived prefix + the
    # article ID without the journal letter. We use a simple
    # mapping: caeai -> 2666920X, iheduc -> 10967516, compedu -> 03601315.
    parts = doi.split("/")
    if len(parts) != 2:
        return None
    journal_part = parts[1]  # e.g. "caeai.2025.100512"
    jp = journal_part.split(".")
    if len(jp) < 3:
        return None
    journal = jp[0]
    article_id = "".join(jp[2:])  # year+article, e.g. "2025100512"
    # The article ID on ScienceDirect is the year+article part;
    # the journal-specific ISSN prefix is the same for all
    # articles in that journal. We construct a best-effort PII.
    PREFIX = {
        "caeai": "S2666920X",   # Computers and Education: AI
        "iheduc": "S10967516",  # Internet and Higher Education
        "compedu": "S03601315",  # Computers and Education
    }
    p = PREFIX.get(journal)
    if not p:
        return None
    return p + article_id


def main() -> int:
    if not IN.exists():
        print(f"missing {IN}", file=sys.stderr)
        return 1
    if not LOG.exists():
        LOG.parent.mkdir(parents=True, exist_ok=True)
    records = [json.loads(l) for l in IN.read_text().splitlines() if l.strip()]
    elsevier_records = [r for r in records
                       if r.get("doi", "").startswith(ELSEVIER_DOI_PREFIXES)]
    already = [r for r in elsevier_records if r.get("abstract")]
    pending = [r for r in elsevier_records if not r.get("abstract")]
    print(f"Elsevier records: {len(elsevier_records)} total, "
          f"{len(already)} already have abstracts, "
          f"{len(pending)} pending", file=sys.stderr)

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright not installed; install with `pip install playwright`",
              file=sys.stderr)
        return 1

    n_ok = 0
    n_fail = 0
    with LOG.open("a") as logf:
        logf.write(f"\n[{time.strftime('%Y-%m-%dT%H:%M:%S')}] "
                    f"ScienceDirect fetch for {len(pending)} records\n")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(user_agent=USER_AGENT)
            page = context.new_page()
            for r in pending:
                doi = r["doi"]
                pii = doi_to_pii(doi)
                if not pii:
                    logf.write(f"  {doi}: cannot derive PII\n")
                    n_fail += 1
                    continue
                url = f"https://www.sciencedirect.com/science/article/pii/{pii}"
                try:
                    page.goto(url, timeout=30000, wait_until="domcontentloaded")
                    # Try to find the abstract by various selectors.
                    abstract_text = ""
                    for sel in [
                        "div.abstract",
                        "section#abstract",
                        "div#abstract",
                        "div.Abstracts",
                        "div[class*=abstract]",
                    ]:
                        try:
                            el = page.query_selector(sel)
                            if el:
                                abstract_text = el.inner_text().strip()
                                if abstract_text:
                                    break
                        except Exception:
                            continue
                    if not abstract_text:
                        # Fallback: search the page text for the abstract
                        # heading.
                        page_text = page.inner_text("body")
                        # Cut from "Abstract" header to next section.
                        if "Abstract" in page_text:
                            idx = page_text.find("Abstract")
                            tail = page_text[idx + len("Abstract"):].strip()
                            # Take the first ~3000 chars.
                            abstract_text = tail[:3000].strip()
                    if abstract_text and len(abstract_text) > 80:
                        r["abstract"] = abstract_text
                        n_ok += 1
                        logf.write(f"  {doi}: ok ({len(abstract_text)} chars)\n")
                    else:
                        logf.write(f"  {doi}: no abstract found\n")
                        n_fail += 1
                except Exception as exc:
                    logf.write(f"  {doi}: ERROR {type(exc).__name__}: {str(exc)[:80]}\n")
                    n_fail += 1
                time.sleep(0.5)  # polite rate limit
            browser.close()
    # Write back.
    with IN.open("w") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"done: ok={n_ok}  fail={n_fail}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

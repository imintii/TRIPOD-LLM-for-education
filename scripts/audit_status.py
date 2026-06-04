#!/usr/bin/env python3
"""Print a one-line audit status to stdout."""
from __future__ import annotations

import csv
import json
import subprocess
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    c = Counter()
    ok = Counter()
    for f in (PROJECT_ROOT / "data" / "protocol").glob("ollama_coding_cache*.jsonl"):
        for line in f.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            c[f.name] += 1
            if r.get("ok"):
                ok[f.name] += 1
    # Coding processes
    procs = subprocess.run(
        ["ps", "-ef"], capture_output=True, text=True
    ).stdout
    n_running = sum(1 for line in procs.splitlines()
                    if "code_ollama" in line and "grep" not in line
                    and "python3" in line)
    print(f"=== Audit coding status ({sum(ok.values())}/{sum(c.values())} ok) ===")
    for k in c:
        print(f"  {k}: {ok[k]}/{c[k]}")
    print(f"  Running processes: {n_running}")
    # Corpus
    n_arxiv = sum(1 for _ in (PROJECT_ROOT / "data" / "corpus" / "arxiv_oai_raw.jsonl").open())
    n_journals = sum(1 for line in (PROJECT_ROOT / "data" / "corpus" / "journals_raw.jsonl").open() if line.strip())
    n_arxiv_filtered = sum(1 for line in (PROJECT_ROOT / "data" / "corpus" / "arxiv_filtered.jsonl").open() if line.strip())
    n_arxiv_journal_abstracts = sum(
        1 for line in (PROJECT_ROOT / "data" / "corpus" / "journals_raw.jsonl").open()
        if line.strip() and '"abstract"' in line and '10.1016' in line
    )
    with (PROJECT_ROOT / "data" / "corpus" / "journal_candidates.csv").open() as f:
        n_journal_candidates = sum(1 for _ in csv.DictReader(f))
    print(f"=== Corpus ===")
    print(f"  arXiv raw: {n_arxiv}")
    print(f"  arXiv filtered (in-window, edu-relevance): {n_arxiv_filtered}")
    print(f"  Journal corpus: {n_journals} records")
    print(f"  Journal corpus with Elsevier abstracts: {n_arxiv_journal_abstracts}")
    print(f"  Journal candidates sampled: {n_journal_candidates}")


if __name__ == "__main__":
    main()

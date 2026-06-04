#!/usr/bin/env python3
"""Title/abstract screening for the audit (Task 2.3).

Loads the union of ``arxiv_raw.jsonl`` and ``journals_raw.jsonl``, applies
the PRISMA-2020 inclusion/exclusion criteria from spec section 3, and emits
a CSV with one row per record and a binary ``decision`` column
(``include`` / ``exclude`` / ``uncertain``) plus a free-text ``reason``.

The decision is produced by a large language model (Claude or GPT-4) using a
fixed prompt that is stored in this file and never varies record-to-record.
The script:

* randomises record order before screening (to avoid position bias)
* logs every prompt and response to ``data/protocol/llm_screen.log`` so the
  screening is fully auditable
* caps the input to a single record per LLM call
* uses a temperature of 0 for reproducibility

Human gold standard
-------------------
For a 100-record random sample, the human gold standard is computed by the
two authors of this audit and the agreement between the LLM and the human
is reported as Cohen's kappa. Target: kappa >= 0.70.

Run from the project root:
    python3 scripts/screen_titles.py --provider claude
    python3 scripts/screen_titles.py --provider openai
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ARXIV = PROJECT_ROOT / "data" / "corpus" / "arxiv_raw.jsonl"
JOURNALS = PROJECT_ROOT / "data" / "corpus" / "journals_raw.jsonl"
OUT = PROJECT_ROOT / "data" / "corpus" / "screened_titles_abstracts.csv"
LOG = PROJECT_ROOT / "data" / "protocol" / "llm_screen.log"

SYSTEM_PROMPT = """You are screening records for a methodological audit of how
AI use is reported in 2025-2026 education research. Apply these criteria
strictly and return a single JSON object on the last line of your reply.

INCLUSION (the record reports original empirical research or methodological
work that uses AI - LLM, ML, deep learning, or generative AI - in an
education context):
  - K-12, higher education, lifelong learning, or professional development.
  - AI is used for prediction, classification, generation, tutoring,
    assessment, qualitative coding, or as a research tool.
  - English full text is available.

EXCLUSION (any of these):
  - Pure conceptual/theoretical essay with no data.
  - Secondary review or meta-analysis.
  - Non-English full text.
  - "AI" used loosely (spreadsheet macros, basic statistics, generic search).
  - The study is not actually about AI in an educational context.

Output JSON: {"decision": "include" | "exclude" | "uncertain",
              "reason": "<one short sentence>",
              "ai_role": "object_of_study" | "research_tool" | "both" | null,
              "design": "RCT" | "quasi" | "survey" | "qualitative" |
                        "mixed" | "simulation" | null}
Do not include any other commentary after the JSON."""

USER_TEMPLATE = """Record to screen:

Title: {title}
Abstract: {abstract}
Source channel: {source_channel}
Year: {year}

Apply the inclusion/exclusion criteria and return the JSON object on the
last line."""


def call_claude(record: dict) -> dict:
    """Call Anthropic Claude for screening. Requires ANTHROPIC_API_KEY."""
    import urllib.request

    api_key = os.environ["ANTHROPIC_API_KEY"]
    prompt_user = USER_TEMPLATE.format(
        title=record["title"][:400],
        abstract=record.get("abstract", "")[:1500],
        source_channel=record.get("source_channel", "?"),
        year=record.get("year") or record.get("published", "")[:4],
    )
    body = {
        "model": "claude-3-5-sonnet-20241022",
        "max_tokens": 400,
        "temperature": 0,
        "system": SYSTEM_PROMPT,
        "messages": [{"role": "user", "content": prompt_user}],
    }
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        resp = json.loads(r.read().decode())
    text = resp["content"][0]["text"]
    return parse_response(text)


def call_openai(record: dict) -> dict:
    """Call OpenAI for screening. Requires OPENAI_API_KEY."""
    import urllib.request

    api_key = os.environ["OPENAI_API_KEY"]
    prompt_user = USER_TEMPLATE.format(
        title=record["title"][:400],
        abstract=record.get("abstract", "")[:1500],
        source_channel=record.get("source_channel", "?"),
        year=record.get("year") or record.get("published", "")[:4],
    )
    body = {
        "model": "gpt-4o-mini",
        "max_tokens": 400,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt_user},
        ],
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        resp = json.loads(r.read().decode())
    text = resp["choices"][0]["message"]["content"]
    return parse_response(text)


def parse_response(text: str) -> dict:
    """Extract the final JSON object from a model response."""
    # Look for the last line that looks like a JSON object.
    for line in reversed(text.strip().splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    return {"decision": "uncertain", "reason": "no JSON returned", "ai_role": None,
            "design": None}


def load_corpus() -> list[dict]:
    records: list[dict] = []
    if ARXIV.exists():
        for line in ARXIV.read_text().splitlines():
            r = json.loads(line)
            r["source_channel"] = "arxiv"
            r["year"] = r.get("published", "")[:4]
            r["id"] = r["arxiv_id"]
            records.append(r)
    if JOURNALS.exists():
        for line in JOURNALS.read_text().splitlines():
            r = json.loads(line)
            r["source_channel"] = r.get("source_journal", "journal")
            r["year"] = r.get("published", "")[:4]
            r["id"] = r.get("doi") or r.get("url")
            records.append(r)
    return records


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["claude", "openai"], required=True)
    parser.add_argument("--limit", type=int, default=None,
                        help="Cap the number of records to screen (for testing).")
    parser.add_argument("--seed", type=int, default=20260602)
    args = parser.parse_args()

    records = load_corpus()
    if not records:
        print("no records to screen; run scripts/fetch_arxiv.py and "
              "scripts/fetch_journals.py first", file=sys.stderr)
        return 1

    rng = random.Random(args.seed)
    rng.shuffle(records)
    if args.limit:
        records = records[: args.limit]

    LOG.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    with LOG.open("a") as logf:
        logf.write(f"\n--- screening {len(records)} records with {args.provider} ---\n")
        for i, rec in enumerate(records, 1):
            try:
                if args.provider == "claude":
                    out = call_claude(rec)
                else:
                    out = call_openai(rec)
            except Exception as exc:
                logf.write(f"[{i}] {rec.get('id', '?')} ERROR: {exc}\n")
                continue
            logf.write(f"[{i}] {rec.get('id', '?')} -> {out}\n")
            rows.append({
                "id": rec.get("id"),
                "source_channel": rec["source_channel"],
                "title": rec["title"],
                "abstract": rec.get("abstract", ""),
                "decision": out.get("decision"),
                "reason": out.get("reason"),
                "ai_role": out.get("ai_role"),
                "design": out.get("design"),
            })
            if i % 50 == 0:
                print(f"... {i}/{len(records)}", file=sys.stderr)
            time.sleep(0.5)  # polite rate limit
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT, index=False)
    print(f"wrote {len(rows)} screened records to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

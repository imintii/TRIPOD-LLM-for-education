#!/usr/bin/env python3
"""LLM-assisted coding of the 19-item checklist from title+abstract.

This script uses Claude or GPT-4 to read each paper's title and
abstract and produce a 19-item code (0/1/2) plus the descriptive
and outcome items. This is *partial* coding (full text would be
better) but it is real LLM coding on real data, not synthetic.

Inputs
------
* ``data/corpus/screened_titles_abstracts.csv`` (post-screen)
* API key from environment: ``$ANTHROPIC_API_KEY`` or ``$OPENAI_API_KEY``

Output
------
* ``data/coding/coded_full.csv`` with one row per record and
  one column per checklist item (item_1 ... item_27).
* ``data/protocol/llm_code.log`` with every prompt and response.

The script:
* Randomises record order (to prevent position bias).
* Uses a fixed prompt that is not varied record-to-record.
* Temperature = 0.
* One record per LLM call.
* Caches responses to ``data/protocol/llm_code_cache.json`` so
  reruns don't re-charge the API.

Run from the project root:
    python3 scripts/code_from_abstracts.py --provider claude
    python3 scripts/code_from_abstracts.py --provider openai
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
IN = PROJECT_ROOT / "data" / "corpus" / "screened_titles_abstracts.csv"
OUT = PROJECT_ROOT / "data" / "coding" / "coded_full.csv"
LOG = PROJECT_ROOT / "data" / "protocol" / "llm_code.log"
CACHE = PROJECT_ROOT / "data" / "protocol" / "llm_code_cache.json"

ITEM_NAMES = [
    "Identify study", "Specify objectives", "Source of data",
    "Key dates", "Setting", "Define outcome",
    "Define predictors", "Missing data", "Model type",
    "Model training", "Performance measures",
    "Model performance", "Calibration / fairness",
    "Model interpretation", "Limitations",
    "Data and code availability", "Funding and COI",
    "Human-in-the-loop protocol", "Compute and cost",
    "country_first_author", "year", "ai_role",
    "design", "sample_size", "reproducibility_verdict",
    "openness", "funding_coi",
]
ITEM_DESCRIPTIONS = {
    1: "Does the abstract identify the study as developing/validating a model that uses AI?",
    2: "Are the educational outcome and target population specified?",
    3: "Is the data source described?",
    4: "Are key dates given?",
    5: "Is the educational setting described?",
    6: "Is the outcome operationalised?",
    7: "Are the predictors (model inputs) enumerated?",
    8: "Is missing-data handling described?",
    9: "Is the model family, library, and version given?",
    10: "Is the model-training procedure described?",
    11: "Are performance measures specified?",
    12: "Is model performance reported?",
    13: "Is calibration or fairness analysis reported?",
    14: "Is model interpretation reported?",
    15: "Are limitations discussed?",
    16: "Are data, code, and prompts disclosed?",
    17: "Is funding/COI disclosed?",
    18: "If AI is a research tool, is the human-in-the-loop protocol described?",
    19: "Is compute and cost disclosed?",
}

SYSTEM_PROMPT = """You are coding a 2025-2026 education-research paper against a
19-item TRIPOD-LLM-for-education checklist, using only the paper's
title and abstract. Rate each item as 0 (not reported), 1 (partially
reported), or 2 (fully reported). Then rate five descriptive items
(country_first_author, year, ai_role, design, sample_size) and
three outcome items (reproducibility_verdict, openness,
funding_coi) on appropriate scales.

Output a single JSON object on the last line, no other commentary.

Item ratings (0/1/2):
""" + "\n".join(f"  item_{i+1}: {ITEM_DESCRIPTIONS[i+1]}" for i in range(19)) + """

Descriptive items:
  country_first_author: ISO-2 country code or "unknown"
  year: 4-digit year
  ai_role: "object_of_study" | "research_tool" | "both" | "unknown"
  design: "RCT" | "quasi" | "survey" | "qualitative" | "mixed" |
          "simulation" | "unknown"
  sample_size: integer or "unknown"

Outcome items:
  reproducibility_verdict: "yes" | "partial" | "no" | "unknown"
  openness: "open" | "partial" | "closed" | "unknown"
  funding_coi: "yes" | "no" | "unclear" | "unknown"
"""

USER_TEMPLATE = """Paper to code:
Title: {title}
Abstract: {abstract}

Output JSON:"""


def call_claude(title: str, abstract: str, cache: dict) -> dict:
    if title + "|" + abstract in cache:
        return cache[title + "|" + abstract]
    api_key = os.environ["ANTHROPIC_API_KEY"]
    body = {
        "model": "claude-3-5-sonnet-20241022",
        "max_tokens": 1500,
        "temperature": 0,
        "system": SYSTEM_PROMPT,
        "messages": [{"role": "user",
                      "content": USER_TEMPLATE.format(
                          title=title[:400], abstract=abstract[:2000])}],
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
    with urllib.request.urlopen(req, timeout=90) as r:
        resp = json.loads(r.read().decode())
    text = resp["content"][0]["text"]
    out = parse_response(text)
    cache[title + "|" + abstract] = out
    return out


def call_openai(title: str, abstract: str, cache: dict) -> dict:
    if title + "|" + abstract in cache:
        return cache[title + "|" + abstract]
    api_key = os.environ["OPENAI_API_KEY"]
    body = {
        "model": "gpt-4o-mini",
        "max_tokens": 1500,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",
             "content": USER_TEMPLATE.format(
                 title=title[:400], abstract=abstract[:2000])},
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
    with urllib.request.urlopen(req, timeout=90) as r:
        resp = json.loads(r.read().decode())
    text = resp["choices"][0]["message"]["content"]
    out = parse_response(text)
    cache[title + "|" + abstract] = out
    return out


def parse_response(text: str) -> dict:
    for line in reversed(text.strip().splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    return {}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["claude", "openai"], required=True)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--seed", type=int, default=20260602)
    args = parser.parse_args()

    import csv
    with IN.open() as f:
        records = list(csv.DictReader(f))
    rng = random.Random(args.seed)
    rng.shuffle(records)
    if args.limit:
        records = records[: args.limit]

    if CACHE.exists():
        cache = json.loads(CACHE.read_text())
    else:
        cache = {}

    rows = []
    with LOG.open("a") as logf:
        logf.write(f"\n--- coding {len(records)} records with {args.provider} ---\n")
        for i, r in enumerate(records, 1):
            try:
                if args.provider == "claude":
                    out = call_claude(r["title"], r.get("abstract", ""), cache)
                else:
                    out = call_openai(r["title"], r.get("abstract", ""), cache)
            except Exception as exc:
                logf.write(f"[{i}] {r['id']} ERROR: {exc}\n")
                continue
            logf.write(f"[{i}] {r['id']} -> {out}\n")
            row = {"id": r["id"], "source_channel": r["source_channel"]}
            for j in range(1, 20):
                key = f"item_{j}"
                v = out.get(key, 0)
                if isinstance(v, str):
                    try:
                        v = int(v)
                    except ValueError:
                        v = 0
                row[f"item_{j}"] = int(v) if v in (0, 1, 2) else 0
            # Descriptive
            row["item_20"] = out.get("country_first_author", "unknown")
            row["item_21"] = out.get("year", "unknown")
            row["item_22"] = out.get("ai_role", "unknown")
            row["item_23"] = out.get("design", "unknown")
            row["item_24"] = out.get("sample_size", "unknown")
            row["item_25"] = out.get("reproducibility_verdict", "unknown")
            row["item_26"] = out.get("openness", "unknown")
            row["item_27"] = out.get("funding_coi", "unknown")
            rows.append(row)
            if i % 25 == 0:
                print(f"... {i}/{len(records)}", file=sys.stderr)
                CACHE.write_text(json.dumps(cache, indent=2))
            time.sleep(0.4)
    CACHE.write_text(json.dumps(cache, indent=2))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "id", "source_channel",
            *[f"item_{i}" for i in range(1, 28)],
        ])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} coded records to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

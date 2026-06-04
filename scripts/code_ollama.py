#!/usr/bin/env python3
"""Code the 150 candidate records against the 27-item TRIPOD-LLM-for-education
checklist, using Ollama cloud models in the same pattern as the reference
project paper10.

The script replicates the architecture of paper10/scripts/mlsec/run_round1_ollama.py:
* Ollama cloud models via http://localhost:11434/api/generate
* format: "json" for forced JSON output
* Caching to JSONL for resumability
* Per-call retries (up to 2)
* num_ctx: 16384 for context window
* Latency logging

Coding scheme
-------------
Each paper is coded on 27 items (the 19 TRIPOD-LLM-adapted + 5 descriptive +
3 outcome) using a single Ollama cloud model per call. The prompt instructs
the model to:

* Read the title and abstract.
* Rate each of the 19 TRIPOD-LLM items as 0 / 1 / 2.
* Extract the 5 descriptive items (country_first_author, year, ai_role,
  design, sample_size) and the 3 outcome items (reproducibility_verdict,
  openness, funding_coi).

Output JSON schema
------------------
{
  "item_1": 2, "item_2": 1, ..., "item_19": 0,
  "country_first_author": "US",
  "year": "2025",
  "ai_role": "object_of_study",
  "design": "RCT",
  "sample_size": 248,
  "reproducibility_verdict": "partial",
  "openness": "closed",
  "funding_coi": "yes",
  "rationale": "One short paragraph justifying the codes"
}

Run from the project root:
    python3 scripts/code_ollama.py
    OLLAMA_MODEL=minimax-m3:cloud python3 scripts/code_ollama.py
    CODING_LIMIT=10 python3 scripts/code_ollama.py
"""
from __future__ import annotations

import csv
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
IN = PROJECT_ROOT / "data" / "corpus" / "screened_titles_abstracts.csv"
OUT = PROJECT_ROOT / "data" / "coding" / "coded_full.csv"
LOG = PROJECT_ROOT / "data" / "protocol" / "ollama_coding.log"
CACHE = PROJECT_ROOT / "data" / "protocol" / "ollama_coding_cache.jsonl"

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434/api/generate")
DEFAULT_MODEL = os.environ.get("OLLAMA_MODEL", "minimax-m3:cloud")
REQUEST_TIMEOUT_S = 600
MAX_RETRIES = 2
SEED = 20260602

ITEM_NAMES = [
    "Identify study", "Specify objectives", "Source of data",
    "Key dates", "Setting", "Define outcome",
    "Define predictors", "Missing data", "Model type",
    "Model training", "Performance measures",
    "Model performance", "Calibration / fairness",
    "Model interpretation", "Limitations",
    "Data and code availability", "Funding and COI",
    "Human-in-the-loop protocol", "Compute and cost",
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

SYSTEM_PROMPT = """You are an expert coder applying the TRIPOD-LLM-for-education
checklist to a 2025-2026 education-research paper, using only the paper's
title and abstract. You must output a single JSON object on the last line
of your reply, with no other commentary, no markdown, no code fences.

The checklist has 19 items, each rated 0 (not reported), 1 (partially
reported), or 2 (fully reported). Code conservatively: if the abstract
does not state an item, the code is 0 even if the full text would
state it.

Then extract 5 descriptive items (country_first_author, year, ai_role,
design, sample_size) and 3 outcome items (reproducibility_verdict,
openness, funding_coi).

Allowed values:
  country_first_author: ISO-2 country code or "unknown"
  year: 4-digit year as string, or "unknown"
  ai_role: "object_of_study" | "research_tool" | "both" | "unknown"
  design: "RCT" | "quasi" | "survey" | "qualitative" | "mixed" |
          "simulation" | "unknown"
  sample_size: integer (as a number, not a string) or "unknown"
  reproducibility_verdict: "yes" | "partial" | "no" | "unknown"
  openness: "open" | "partial" | "closed" | "unknown"
  funding_coi: "yes" | "no" | "unclear" | "unknown"
"""

USER_TEMPLATE = """Paper to code:

arxiv_id: {arxiv_id}
title: {title}
abstract: {abstract}

Rate the 19 items on this checklist (0/1/2):

""" + "\n".join(f"  item_{i}: {ITEM_DESCRIPTIONS[i]}" for i in range(1, 20)) + """

Output JSON exactly matching this schema (no other fields, no other text):

{{
  "item_1": 0|1|2,
  "item_2": 0|1|2,
  "item_3": 0|1|2,
  "item_4": 0|1|2,
  "item_5": 0|1|2,
  "item_6": 0|1|2,
  "item_7": 0|1|2,
  "item_8": 0|1|2,
  "item_9": 0|1|2,
  "item_10": 0|1|2,
  "item_11": 0|1|2,
  "item_12": 0|1|2,
  "item_13": 0|1|2,
  "item_14": 0|1|2,
  "item_15": 0|1|2,
  "item_16": 0|1|2,
  "item_17": 0|1|2,
  "item_18": 0|1|2,
  "item_19": 0|1|2,
  "country_first_author": "...",
  "year": "...",
  "ai_role": "...",
  "design": "...",
  "sample_size": 0,
  "reproducibility_verdict": "...",
  "openness": "...",
  "funding_coi": "...",
  "rationale": "One short paragraph justifying the codes."
}}
"""


def call_ollama(model: str, system_prompt: str, user_prompt: str) -> dict:
    payload = {
        "model": model,
        "prompt": user_prompt,
        "system": system_prompt,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.0, "num_ctx": 16384},
    }
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        OLLAMA_URL,
        data=data,
        headers={"Content-Type": "application/json"},
    )
    t0 = time.time()
    last_err = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_S) as resp:
                body = resp.read().decode()
                obj = json.loads(body)
                response_text = obj.get("response", "")
                parsed = json.loads(response_text)
                return {
                    "ok": True,
                    "parsed": parsed,
                    "raw_response": response_text,
                    "latency_s": round(time.time() - t0, 2),
                    "retries": attempt,
                    "error": None,
                }
        except (urllib.error.URLError, urllib.error.HTTPError,
                json.JSONDecodeError, TimeoutError) as e:
            last_err = f"{type(e).__name__}: {e}"
            time.sleep(2 ** attempt)
    return {
        "ok": False,
        "parsed": None,
        "raw_response": "",
        "latency_s": round(time.time() - t0, 2),
        "retries": MAX_RETRIES,
        "error": last_err,
    }


def already_done(records: list[dict], key: str) -> bool:
    for r in records:
        if r.get("key") == key and r.get("ok"):
            return True
    return False


def load_existing() -> list[dict]:
    if not CACHE.exists():
        return []
    out = []
    with CACHE.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def main() -> int:
    model = os.environ.get("OLLAMA_MODEL", DEFAULT_MODEL)
    limit = int(os.environ.get("CODING_LIMIT", "0")) or None
    # Allow pointing at the journal candidates file (or any other
    # CSV with the same columns as screened_titles_abstracts.csv).
    input_path = Path(os.environ.get("CODING_INPUT", str(IN)))

    if not input_path.exists():
        print(f"missing {input_path}", file=sys.stderr)
        return 1

    with input_path.open() as f:
        records = list(csv.DictReader(f))

    rng = random.Random(SEED)
    rng.shuffle(records)
    if limit:
        records = records[:limit]

    # Use a per-input cache so the arXiv run and the journal run
    # don't share state.
    cache_path = CACHE.with_name(
        f"ollama_coding_cache_{input_path.stem}.jsonl"
    )
    log_path = LOG.with_name(
        f"ollama_coding_{input_path.stem}.log"
    )
    out_path = OUT.with_name(
        f"coded_full_{input_path.stem}_{model.replace(':', '_').replace('/', '_')}.csv"
    )

    existing: list[dict] = []
    if cache_path.exists():
        with cache_path.open() as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    existing.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    n_total = len(records)
    n_done = sum(1 for r in existing if r.get("ok") and r.get("model") == model)
    print(f"[ollama] model={model}  records={n_total}  already_done={n_done}  input={input_path.name}",
          file=sys.stderr)

    LOG.parent.mkdir(parents=True, exist_ok=True)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    n_ok = 0
    n_fail = 0
    rows: list[dict] = []
    headers = ["id", "source_channel"] + [f"item_{i}" for i in range(1, 28)] + ["rationale"]
    with cache_path.open("a") as cf, log_path.open("a") as lf, out_path.open("w", newline="") as of:
        # Write the header immediately so downstream tools can read
        # the file as it grows.
        w_out = csv.DictWriter(of, fieldnames=headers)
        w_out.writeheader()
        of.flush()
        lf.write(f"\n[{time.strftime('%Y-%m-%dT%H:%M:%S')}] model={model}  records={n_total}\n")
        for i, r in enumerate(records, 1):
            arxiv_id = r.get("id", "")
            cache_key = f"{model}|{arxiv_id}"
            if already_done(existing, cache_key):
                # Reuse cached parsed
                cached = next(rec for rec in existing
                              if rec.get("key") == cache_key and rec.get("ok"))
                parsed = cached.get("parsed") or {}
                ok = True
                latency = 0.0
            else:
                user_prompt = USER_TEMPLATE.format(
                    arxiv_id=arxiv_id,
                    title=(r.get("title", "") or "")[:600],
                    abstract=(r.get("abstract", "") or "")[:3500],
                )
                print(f"[ollama] [{i}/{n_total}] {arxiv_id} ...", flush=True)
                result = call_ollama(model, SYSTEM_PROMPT, user_prompt)
                # If the failure is a 429 (rate limit), wait and
                # retry with a longer backoff before continuing.
                if not result["ok"] and "429" in (result["error"] or ""):
                    time.sleep(8.0)
                parsed = result["parsed"] or {}
                ok = result["ok"]
                latency = result["latency_s"]
                record = {
                    "round": 1,
                    "model": model,
                    "key": cache_key,
                    "arxiv_id": arxiv_id,
                    "ok": ok,
                    "parsed": parsed,
                    "raw_response": (result["raw_response"] or "")[:8000],
                    "latency_s": latency,
                    "retries": result["retries"],
                    "error": result["error"],
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                }
                cf.write(json.dumps(record, ensure_ascii=False) + "\n")
                cf.flush()
                status = "ok" if ok else f"FAIL ({result['error']})"
                lf.write(f"  [{i}/{n_total}] {arxiv_id} {latency:>6.1f}s  {status}\n")
                lf.flush()
            if ok:
                n_ok += 1
                row = {"id": arxiv_id, "source_channel": r.get("source_channel", "")}
                for j in range(1, 20):
                    v = parsed.get(f"item_{j}", 0)
                    if isinstance(v, str):
                        try:
                            v = int(v)
                        except ValueError:
                            v = 0
                    row[f"item_{j}"] = int(v) if v in (0, 1, 2) else 0
                row["item_20"] = parsed.get("country_first_author", "unknown")
                row["item_21"] = parsed.get("year", "unknown")
                row["item_22"] = parsed.get("ai_role", "unknown")
                row["item_23"] = parsed.get("design", "unknown")
                row["item_24"] = parsed.get("sample_size", "unknown")
                row["item_25"] = parsed.get("reproducibility_verdict", "unknown")
                row["item_26"] = parsed.get("openness", "unknown")
                row["item_27"] = parsed.get("funding_coi", "unknown")
                row["rationale"] = (parsed.get("rationale", "") or "")[:500]
                w_out.writerow(row)
                of.flush()
                rows.append(row)
            else:
                n_fail += 1
    print(f"[ollama] done: ok={n_ok}  fail={n_fail}  total={n_ok + n_fail}",
          file=sys.stderr)
    print(f"[ollama] wrote {len(rows)} coded records to {out_path}")
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

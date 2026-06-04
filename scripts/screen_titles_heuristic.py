#!/usr/bin/env python3
"""Heuristic title/abstract screening (fallback when LLM API unavailable)."""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
IN = PROJECT_ROOT / "data" / "corpus" / "screened_titles_abstracts.csv"
OUT = PROJECT_ROOT / "data" / "corpus" / "screened_titles_abstracts.csv"
LOG = PROJECT_ROOT / "data" / "protocol" / "heuristic_screen.log"

INCLUDE_PATTERNS = [
    r"\bAI[ -]based (tutor|teach|learn|education|feedback|assessment)\w*\b",
    r"\bartificial intelligence\w* (in|for) (education|teach|learn|tutor|assess)",
    r"\b(LLM|large language model|ChatGPT|GPT-4|Claude|Gemini|Llama|Mistral)\w*\b.*\b(education|teach|learn|student|tutor|classroom|course|curricul)",
    r"\b(machine learning|deep learning|neural network)\w*\b.*\b(education|teach|learn|student|classroom)",
    r"\b(educational data mining|learning analytics|intelligent tutoring)\b",
    r"\b(personalized|adaptive) learning\b.*\b(AI|ML|algorithm|model)\w*",
    r"\bAI literacy\b",
    r"\b(generative AI|genAI) (in|for|to) (education|teach|learn|write|assess)",
    r"\bautomated (essay|text|response) (scoring|grading|assessment|evaluation)\b",
    r"\b(chatbot|virtual assistant|tutor) (in|for) (education|teach|learn)",
    r"\bstudent (performance|dropout|engagement|mastery) (prediction|classification|clustering)\b",
    r"\bChatGPT\b.*\b(student|learner|classroom|essay|writing|homework|assignment)\b",
    r"\b(predictive|early warning) (model|system) (for|in) (student|education|dropout)",
    r"\bautomated (feedback|grading|scoring) (in|for) (education|writing|essay)",
]
INCLUDE_RE = re.compile("|".join(INCLUDE_PATTERNS), re.IGNORECASE)

EXCLUDE_PATTERNS = [
    r"\bautonomous (driving|vehicle|car)\b",
    r"\bmedical (image|diagnosis|segmentation)\b",
    r"\b(legal|finance|banking|fraud) (NLP|text mining)\b",
    r"\bprotein (folding|structure|design)\b",
    r"\b(drug|chemical|material) (discovery|design)\b",
    r"\b(theoretical (framework|analysis|guarantee))\b",
    r"\bsurvey (of|on) (the field|recent advances|state[- ]of[- ]the[- ]art)\b",
    r"\b(review|meta-analysis|systematic review) of\b",
    r"\bspreadsheet\b.*\bAI\b",
    r"\bregression (model|analysis)\b(?!.*\beducation)",
]
EXCLUDE_RE = re.compile("|".join(EXCLUDE_PATTERNS), re.IGNORECASE)


def main() -> int:
    if not IN.exists():
        print(f"missing {IN}; run scripts/sample_candidates.py first", file=sys.stderr)
        return 1
    rows: list[dict] = []
    n_in = n_inc = n_exc = n_unc = 0
    with IN.open() as f:
        for r in csv.DictReader(f):
            n_in += 1
            title = r.get("title", "") or ""
            abstract = r.get("abstract", "") or ""
            text = (title + " " + abstract).lower()
            if EXCLUDE_RE.search(text):
                r["decision"], r["reason"] = "exclude", "matched exclude pattern"
                n_exc += 1
            elif INCLUDE_RE.search(text):
                r["decision"], r["reason"] = "include", "matched include pattern"
                n_inc += 1
            else:
                r["decision"], r["reason"] = "uncertain", "no strong include/exclude match"
                n_unc += 1
            if "rct" in text or "randomized" in text or "randomised" in text:
                r["design"] = "RCT"
            elif "quasi-experimental" in text or "quasi experimental" in text:
                r["design"] = "quasi"
            elif "survey" in text:
                r["design"] = "survey"
            elif "qualitative" in text or "interview" in text:
                r["design"] = "qualitative"
            elif "mixed method" in text:
                r["design"] = "mixed"
            else:
                r["design"] = ""
            if "chatgpt" in text or "gpt" in text or "llm" in text or "large language model" in text:
                r["ai_role"] = "research_tool" if ("tool" in text or "coding" in text) else "object_of_study"
            else:
                r["ai_role"] = ""
            rows.append(r)
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "id", "source_channel", "title", "abstract", "year",
            "decision", "reason", "ai_role", "design",
        ])
        w.writeheader()
        w.writerows(rows)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(f"input: {n_in}\ninclude: {n_inc}\nexclude: {n_exc}\nuncertain: {n_unc}\ninclude rate: {100 * n_inc / max(n_in, 1):.1f}%\n")
    print(f"input: {n_in}  include: {n_inc}  exclude: {n_exc}  uncertain: {n_unc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

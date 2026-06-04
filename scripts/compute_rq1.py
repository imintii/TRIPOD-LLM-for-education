#!/usr/bin/env python3
"""RQ1 inventory analysis: per-item compliance rates with 95% Wilson CIs.

Reads ``data/coding/coded_full.csv`` (the fully-coded dataset) and produces
``data/analysis/rq1_inventory.csv`` with per-item compliance rates, both
overall and stratified by source channel.

Input columns (per coded paper):
    id, source_channel, item_1 ... item_19, overall_score

Items are coded 0 = not reported, 1 = partially, 2 = fully. Compliance is
defined as ``item in (1, 2)`` (i.e. any mention, partial or full).

Run from the project root:
    python3 scripts/compute_rq1.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

PROJECT_ROOT = Path(__file__).resolve().parent.parent
# The combined corpus (arXiv + journal, single-coder primary model) built by
# scripts/build_coded_corpus.py. Stratified compliance needs both strata, so we
# read the combined file rather than either single-channel file.
IN = PROJECT_ROOT / "data" / "coding" / "coded_full_combined.csv"
OUT = PROJECT_ROOT / "data" / "analysis" / "rq1_inventory.csv"

ITEM_COLS = [f"item_{i}" for i in range(1, 20)]  # 19 TRIPOD-LLM-adapted items


def wilson_ci(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion."""
    if n == 0:
        return (float("nan"), float("nan"))
    z = stats.norm.ppf(1 - alpha / 2)
    p = k / n
    denom = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denom
    half = (z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2))) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def main() -> int:
    if not IN.exists():
        print(f"missing {IN}; run scripts/build_coded_corpus.py first.", file=sys.stderr)
        return 1
    df = pd.read_csv(IN)
    if "channel" not in df.columns:
        df["channel"] = df["source_channel"].apply(
            lambda s: "arxiv" if str(s).strip().lower() == "arxiv" else "journal")

    rows = []
    for item in ITEM_COLS:
        if item not in df.columns:
            print(f"warning: column {item} missing from {IN}; skipping", file=sys.stderr)
            continue

        def add(level: str, group: str, g: pd.DataFrame) -> None:
            k = int((g[item] >= 1).sum())
            n = int(g[item].notna().sum())
            if n == 0:
                return
            lo, hi = wilson_ci(k, n)
            rows.append({"item": item, "level": level, "source_channel": group,
                         "n": n, "k": k, "compliance": k / n,
                         "ci_low": lo, "ci_high": hi})

        # Overall, then the binary arxiv/journal split, then each granular venue.
        add("ALL", "ALL", df)
        for ch, g in df.groupby("channel"):
            add("channel", ch, g)
        for src, g in df.groupby("source_channel"):
            add("source", src, g)
    out = pd.DataFrame(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False)
    print(f"wrote {len(out)} rows to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

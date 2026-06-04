#!/usr/bin/env python3
"""Assemble the combined analysis corpus for RQ1-RQ4.

The audit codes two primary strata with the same Ollama model (minimax-m3):

* arXiv preprints   -> ``data/coding/coded_full_minimax-m3_cloud.csv`` (127)
* journal articles  -> ``data/coding/coded_full_journal_candidates_minimax-m3_cloud.csv`` (93)

Both files share an identical 30-column schema
(``id, source_channel, item_1..item_27, rationale``). This script concatenates
the two *primary* single-coder files into one analysis-ready corpus and adds a
binary ``channel`` column (``arxiv`` vs ``journal``) while keeping the granular
``source_channel`` (the journal name, or ``arxiv``).

The ``qwen``/``deepseek`` re-codings are deliberately **excluded** here: they
re-code an arXiv subsample for the cross-model agreement analysis
(``compute_cross_model_irr.py``) and must not be pooled as if they were
independent papers. ``coded_full_consensus.csv`` is also excluded.

Output: ``data/coding/coded_full_combined.csv``.

Run from the project root:
    python3 scripts/build_coded_corpus.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CODING_DIR = PROJECT_ROOT / "data" / "coding"
ARXIV = CODING_DIR / "coded_full_minimax-m3_cloud.csv"
JOURNAL = CODING_DIR / "coded_full_journal_candidates_minimax-m3_cloud.csv"
OUT = CODING_DIR / "coded_full_combined.csv"

ITEM_COLS = [f"item_{i}" for i in range(1, 28)]


def channel_of(source_channel: str) -> str:
    """Collapse the granular source channel to the binary arxiv/journal."""
    return "arxiv" if str(source_channel).strip().lower() == "arxiv" else "journal"


def main() -> int:
    missing = [p for p in (ARXIV, JOURNAL) if not p.exists()]
    if missing:
        for p in missing:
            print(f"missing input: {p}", file=sys.stderr)
        return 1

    frames = []
    for path in (ARXIV, JOURNAL):
        df = pd.read_csv(path)
        df = df[df["source_channel"].notna() & (df["source_channel"] != "")]
        frames.append(df)
    combined = pd.concat(frames, ignore_index=True)

    # Binary channel; keep granular source_channel intact.
    combined.insert(2, "channel", combined["source_channel"].map(channel_of))

    # Coerce the 27 codes to numeric where possible; items 20-27 are
    # categorical and stay as strings (consumers cast per-column).
    for i in range(1, 20):
        col = f"item_{i}"
        combined[col] = pd.to_numeric(combined[col], errors="coerce")

    # Drop exact-duplicate ids within a channel (defensive; should be none).
    before = len(combined)
    combined = combined.drop_duplicates(subset=["id", "channel"], keep="first")
    dropped = before - len(combined)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(OUT, index=False)

    by_channel = combined["channel"].value_counts().to_dict()
    print(f"wrote {len(combined)} rows to {OUT}")
    print(f"  by channel: {by_channel}")
    print(f"  source_channels: {sorted(combined['source_channel'].unique())}")
    if dropped:
        print(f"  dropped {dropped} duplicate id/channel rows")
    # Sanity: all 27 item columns present.
    missing_cols = [c for c in ITEM_COLS if c not in combined.columns]
    if missing_cols:
        print(f"  WARNING: missing item columns: {missing_cols}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

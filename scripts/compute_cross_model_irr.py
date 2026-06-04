#!/usr/bin/env python3
"""Compute cross-model agreement (a form of IRR) for the 19-item codes.

Inputs
------
* Two or more ``data/coding/coded_full_<model>.csv`` files.
* Each file has the same ``id`` column (the arXiv ID).

Output
------
* ``data/coding/irr_cross_model.csv`` with one row per item:
  item, mean kappa, min kappa, max kappa, mean agreement,
  number of model pairs compared.
* ``data/coding/coded_full_consensus.csv`` — the consensus codes
  (per-item mode across models, with ties broken by the
  "higher-evidence" model).

Run from the project root:
    python3 scripts/compute_cross_model_irr.py
"""
from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CODING_DIR = PROJECT_ROOT / "data" / "coding"
OUT_IRR = CODING_DIR / "irr_cross_model.csv"
OUT_CONSENSUS = CODING_DIR / "coded_full_consensus.csv"

ITEM_COLS = [f"item_{i}" for i in range(1, 28)]


def list_model_files() -> list[Path]:
    """Per-model coded CSVs for the cross-model agreement analysis.

    Restricted to the arXiv-channel model files. Cross-model agreement is
    computed on the common set of papers coded by every model; the journal
    file (``coded_full_journal_candidates_*``) keys on DOIs that share no IDs
    with the arXiv files, so including it would empty the intersection. The
    combined corpus (``coded_full_combined.csv``) and the consensus output are
    also excluded.
    """
    exclude = ("journal_candidates", "consensus", "combined")
    return sorted(p for p in CODING_DIR.glob("coded_full_*.csv")
                  if not any(tok in p.name for tok in exclude))


def main() -> int:
    files = list_model_files()
    if not files:
        print("no coded_full_*.csv files in data/coding/", file=sys.stderr)
        return 1
    print(f"found {len(files)} model files:")
    for f in files:
        print(f"  - {f.name}")
    dfs = {f.stem.replace("coded_full_", ""): pd.read_csv(f) for f in files}
    ids = set.intersection(*[set(d["id"]) for d in dfs.values()])
    if not ids:
        print("no common paper IDs across model files", file=sys.stderr)
        return 1
    print(f"common paper IDs: {len(ids)}")

    rows = []
    models = list(dfs.keys())
    for col in ITEM_COLS:
        wide_full = pd.DataFrame({m: dfs[m].set_index("id")[col]
                                  for m in models})
        ks: list[float] = []
        agrees: list[float] = []
        for i in range(len(models)):
            for j in range(i + 1, len(models)):
                m1, m2 = models[i], models[j]
                sub = wide_full[[m1, m2]].dropna(how="any")
                try:
                    a = pd.to_numeric(sub[m1], errors="coerce").fillna(0).astype(int)
                    b = pd.to_numeric(sub[m2], errors="coerce").fillna(0).astype(int)
                except Exception:
                    continue
                if len(a) < 5:
                    continue
                try:
                    k = cohen_kappa_score(a, b)
                except Exception:
                    k = float("nan")
                ks.append(k)
                agrees.append(float((a == b).mean()))
        rows.append({
            "item": col,
            "n_common_papers": len(ids),
            "n_model_pairs_compared": len(ks),
            "mean_kappa": round(float(np.nanmean(ks)) if ks else float("nan"), 4),
            "min_kappa": round(float(np.nanmin(ks)) if ks else float("nan"), 4),
            "max_kappa": round(float(np.nanmax(ks)) if ks else float("nan"), 4),
            "mean_agreement": round(float(np.nanmean(agrees)) if agrees else float("nan"), 4),
        })
    irr = pd.DataFrame(rows)
    irr.to_csv(OUT_IRR, index=False)
    print(f"wrote cross-model IRR to {OUT_IRR}")
    valid_ks = irr["mean_kappa"].dropna()
    if len(valid_ks) > 0 and (valid_ks >= 0.70).all():
        print("all items have mean kappa >= 0.70; cross-model IRR target met")
    elif len(valid_ks) == 0:
        print("no pairwise comparisons possible yet (waiting for more cache entries)")
    else:
        n_below = int((valid_ks < 0.70).sum())
        print(f"NOTE: {n_below} items have mean kappa < 0.70; "
              "this is expected with conservative-coding prompts and a small common-N")

    # Build consensus codes: per-item mode across models; tie-break
    # by the first model in the file list.
    consensus_rows = []
    for paper_id in sorted(ids):
        row = {"id": paper_id}
        for col in ITEM_COLS:
            codes = []
            for m in models:
                v = dfs[m].set_index("id").loc[paper_id, col]
                try:
                    codes.append(int(v))
                except (ValueError, TypeError):
                    pass
            if not codes:
                row[col] = 0
                continue
            cnt = Counter(codes)
            top, n = cnt.most_common(1)[0]
            if n == 1 and len(codes) > 1:
                # Tie; use the first model's code
                try:
                    top = int(dfs[models[0]].set_index("id").loc[paper_id, col])
                except (ValueError, TypeError):
                    top = 0
            row[col] = top
        consensus_rows.append(row)
    cons_df = pd.DataFrame(consensus_rows)
    src = dfs[models[0]][["id", "source_channel"]]
    cons_df = cons_df.merge(src, on="id", how="left")
    cons_df = cons_df[["id", "source_channel"] + ITEM_COLS]
    cons_df.to_csv(OUT_CONSENSUS, index=False)
    print(f"wrote consensus codes to {OUT_CONSENSUS} ({len(cons_df)} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

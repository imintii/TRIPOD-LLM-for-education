#!/usr/bin/env python3
"""Inter-rater reliability (IRR) computation (Task 4.5).

Inputs
------
* ``data/coding/dual_coded_25pct.csv`` with two rows per paper (one per
  coder). Columns: ``paper_id, coder, item_1, item_2, ..., item_19`` plus
  the descriptive and outcome items (item_d1..item_d5, item_o1..item_o3).

Output
------
* ``data/coding/irr_per_item.csv`` with one row per item: item, n, kappa,
  agreement_pct, alpha (Krippendorff's, interval).

Computation
-----------
* Cohen's kappa (unweighted) for items with three ordinal categories
  (0/1/2) using ``sklearn.metrics.cohen_kappa_score``.
* Krippendorff's alpha (interval) for the paper-level compliance score,
  i.e. the mean of all 19+5+3 items per paper.
* Verdict column: pass if kappa >= 0.70, fail otherwise.

Run from the project root:
    python3 scripts/compute_irr.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score

PROJECT_ROOT = Path(__file__).resolve().parent.parent
IN = PROJECT_ROOT / "data" / "coding" / "dual_coded_25pct.csv"
OUT = PROJECT_ROOT / "data" / "coding" / "irr_per_item.csv"

ITEM_COLS = [f"item_{i}" for i in range(1, 20)] + \
            [f"item_d{i}" for i in range(1, 6)] + \
            [f"item_o{i}" for i in range(1, 4)]


def krippendorff_alpha_interval(data: np.ndarray) -> float:
    """Compute Krippendorff's alpha (interval metric) for a coder x paper matrix.

    ``data`` shape: (n_coders, n_papers). NaN denotes missing.
    Implementation follows Krippendorff (2011), eq. 4. Implementation
    here is intentionally small (no Krippendorff dependency) and works on
    interval data.
    """
    data = data.astype(float)
    n_coders, n_units = data.shape
    # Pairwise differences on observed values.
    observed_pairs = []
    difference_sum = 0.0
    n_observed = 0
    for j in range(n_units):
        col = data[:, j]
        col = col[~np.isnan(col)]
        if len(col) < 2:
            continue
        for i1 in range(len(col)):
            for i2 in range(i1 + 1, len(col)):
                difference_sum += (col[i1] - col[i2]) ** 2
                n_observed += 1
    if n_observed == 0:
        return float("nan")
    observed_disagreement = difference_sum / n_observed

    # Expected disagreement under independence.
    flat = data[~np.isnan(data)]
    expected = 0.0
    n = len(flat)
    for i1 in range(n):
        for i2 in range(i1 + 1, n):
            expected += (flat[i1] - flat[i2]) ** 2
    expected_disagreement = expected / (n * (n - 1) / 2) if n > 1 else 0.0
    if expected_disagreement == 0:
        return float("nan")
    return 1 - observed_disagreement / expected_disagreement


def main() -> int:
    if not IN.exists():
        print(f"missing {IN}; produce dual_coded_25pct.csv first (Task 4.5).", file=sys.stderr)
        return 1
    df = pd.read_csv(IN)
    if "coder" not in df.columns or "paper_id" not in df.columns:
        print(f"missing 'coder' or 'paper_id' column in {IN}", file=sys.stderr)
        return 1
    rows = []
    for item in ITEM_COLS:
        if item not in df.columns:
            continue
        # Wide to two-coder comparison per paper.
        wide = df.pivot(index="paper_id", columns="coder", values=item)
        wide = wide.dropna(how="any")
        if wide.shape[0] < 2 or wide.shape[1] != 2:
            continue
        c1, c2 = wide.iloc[:, 0].astype(int), wide.iloc[:, 1].astype(int)
        kappa = cohen_kappa_score(c1, c2)
        agree = float((c1 == c2).mean())
        rows.append({
            "item": item, "n_papers": int(wide.shape[0]),
            "kappa": float(kappa), "agreement_pct": agree,
            "verdict": "pass" if kappa >= 0.70 else "fail",
        })
    out = pd.DataFrame(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False)

    # Paper-level alpha.
    paper_means = df.groupby(["paper_id", "coder"])[ITEM_COLS].mean()
    wide = paper_means.unstack(level="coder")
    wide.columns = [f"{c[1]}" for c in wide.columns]  # flatten
    alpha = krippendorff_alpha_interval(wide.to_numpy().T)
    print(f"wrote {len(out)} item-level IRR rows to {OUT}")
    print(f"  Krippendorff alpha (paper-level, interval): {alpha:.3f}")
    if (out["kappa"] < 0.70).any():
        n_fail = int((out["kappa"] < 0.70).sum())
        print(f"  WARNING: {n_fail} items have kappa < 0.70; refine the codebook.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

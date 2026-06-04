#!/usr/bin/env python3
"""Print a preliminary RQ1 summary to stdout."""
import pandas as pd
import numpy as np
from scipy import stats

def wilson_ci(k, n, alpha=0.05):
    if n == 0:
        return (float('nan'), float('nan'))
    z = stats.norm.ppf(1 - alpha / 2)
    p = k / n
    denom = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denom
    half = (z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2))) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def main():
    df = pd.read_csv("data/coding/coded_full_minimax-m3_cloud.csv")
    ITEM_COLS = [f"item_{i}" for i in range(1, 20)]
    print("=" * 70)
    print(f"RQ1 PRELIMINARY (n={len(df)} arXiv records from minimax-m3:cloud)")
    print("=" * 70)
    print(f"{'Item':<7} {'n':>4} {'k':>4} {'compl':>7} {'CI_low':>7} {'CI_high':>8}")
    items = []
    for i in range(1, 20):
        c = df[f"item_{i}"].fillna(0).astype(int)
        n = len(c)
        k = int((c >= 1).sum())
        items.append((i, k / n, n, k))
    items.sort(key=lambda x: -x[1])
    for i, compl, n, k in items:
        lo, hi = wilson_ci(k, n)
        print(f"item_{i:<2} {n:>4} {k:>4} {compl:>6.1%} {lo:>6.1%} {hi:>7.1%}")
    print()
    df["overall"] = df[ITEM_COLS].apply(
        lambda r: (r >= 1).sum() / r.notna().sum() if r.notna().sum() else 0,
        axis=1,
    )
    print(f"Per-paper overall compliance:")
    print(f"  n: {len(df)}")
    print(f"  mean: {df['overall'].mean():.3f}")
    print(f"  median: {df['overall'].median():.3f}")
    print(f"  IQR: [{df['overall'].quantile(0.25):.3f}, {df['overall'].quantile(0.75):.3f}]")
    print(f"  range: [{df['overall'].min():.3f}, {df['overall'].max():.3f}]")


if __name__ == "__main__":
    main()

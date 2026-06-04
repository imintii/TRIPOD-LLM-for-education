#!/usr/bin/env python3
"""RQ4 paired preprint-vs-published analysis.

Inputs
------
* ``data/corpus/pairs.csv``         (the pairs from Task 2.6)
* ``data/coding/coded_full.csv``    (the fully-coded dataset; both members
                                     of each pair must be present)

Output
------
``data/analysis/rq4_paired.csv`` with one row per pair:
    pair_id, n_items, preprint_compliance, published_compliance,
    delta, mcnemar_items
plus an aggregate row at the top: Wilcoxon signed-rank statistic, p-value,
rank-biserial correlation, and bootstrap 95% CI on the median delta.

Statistical tests
-----------------
* Wilcoxon signed-rank test on the per-pair compliance delta.
* McNemar's test per item (binary "reported yes/no" per paper) on the
  19 items.
* Matched-pairs rank-biserial correlation as effect size.
* Bootstrap of the median delta: 1000 resamples, 95% CI.

Run from the project root:
    python3 scripts/compute_rq4.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PAIRS = PROJECT_ROOT / "data" / "corpus" / "pairs.csv"
CODED = PROJECT_ROOT / "data" / "coding" / "coded_full.csv"
OUT = PROJECT_ROOT / "data" / "analysis" / "rq4_paired.csv"

ITEM_COLS = [f"item_{i}" for i in range(1, 20)]


def matched_pairs_rank_biserial(x: np.ndarray, y: np.ndarray) -> float:
    """Matched-pairs rank-biserial correlation.

    Defined as (W+ - W-) / (W+ + W-), where W+ is the sum of ranks of
    positive differences and W- is the sum of ranks of negative differences.
    """
    diff = x - y
    diff = diff[diff != 0]
    if len(diff) == 0:
        return float("nan")
    ranks = stats.rankdata(np.abs(diff))
    W_plus = ranks[diff > 0].sum()
    W_minus = ranks[diff < 0].sum()
    return (W_plus - W_minus) / (W_plus + W_minus)


def bootstrap_median_ci(x: np.ndarray, n_boot: int = 1000, seed: int = 42,
                        alpha: float = 0.05) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    n = len(x)
    if n == 0:
        return (float("nan"), float("nan"))
    samples = np.array([np.median(rng.choice(x, size=n, replace=True))
                        for _ in range(n_boot)])
    return (float(np.quantile(samples, alpha / 2)),
            float(np.quantile(samples, 1 - alpha / 2)))


def mcnemar_per_item(pre: pd.DataFrame, post: pd.DataFrame) -> pd.DataFrame:
    """Per-item McNemar test on binary 'reported yes/no' outcome."""
    rows = []
    for item in ITEM_COLS:
        if item not in pre.columns or item not in post.columns:
            continue
        # Binary: reported = (code >= 1).
        a = (pre[item] >= 1).fillna(False).astype(int).to_numpy()
        b = (post[item] >= 1).fillna(False).astype(int).to_numpy()
        # Discordant pairs.
        both = int(((a == 1) & (b == 1)).sum())
        none = int(((a == 0) & (b == 0)).sum())
        only_pre = int(((a == 1) & (b == 0)).sum())
        only_post = int(((a == 0) & (b == 1)).sum())
        n_disc = only_pre + only_post
        if n_disc == 0:
            p = float("nan")
        else:
            # Exact binomial McNemar (no continuity correction by default).
            p = float(stats.binom_test(only_post, n_disc, 0.5)) \
                if hasattr(stats, "binom_test") else \
                float(stats.binomtest(only_post, n_disc, 0.5).pvalue)
        rows.append({
            "item": item, "both": both, "none": none,
            "only_preprint": only_pre, "only_published": only_post,
            "mcnemar_p": p,
        })
    return pd.DataFrame(rows)


def main() -> int:
    if not PAIRS.exists() or not CODED.exists():
        print("missing pairs.csv or coded_full.csv", file=sys.stderr)
        return 1
    pairs = pd.read_csv(PAIRS)
    coded = pd.read_csv(CODED)
    coded_indexed = coded.set_index("id")

    rows = []
    pre_compliances: list[float] = []
    post_compliances: list[float] = []
    per_pair_deltas: list[float] = []
    pre_records, post_records = [], []

    for _, p in pairs.iterrows():
        arxiv_id = p["arxiv_id"]
        pub_id = p["published_id"]
        if arxiv_id not in coded_indexed.index or pub_id not in coded_indexed.index:
            continue
        a = coded_indexed.loc[arxiv_id]
        b = coded_indexed.loc[pub_id]
        a_score = (a[ITEM_COLS] >= 1).sum() / a[ITEM_COLS].notna().sum()
        b_score = (b[ITEM_COLS] >= 1).sum() / b[ITEM_COLS].notna().sum()
        pre_compliances.append(float(a_score))
        post_compliances.append(float(b_score))
        per_pair_deltas.append(float(b_score - a_score))
        pre_records.append(a)
        post_records.append(b)
        rows.append({
            "pair_id": p["pair_id"],
            "arxiv_id": arxiv_id,
            "published_id": pub_id,
            "preprint_compliance": a_score,
            "published_compliance": b_score,
            "delta": b_score - a_score,
        })

    n_pairs = len(rows)
    if n_pairs == 0:
        print("no pairs in the coded dataset; cannot compute RQ4", file=sys.stderr)
        return 1
    pre = pd.DataFrame(pre_records)
    post = pd.DataFrame(post_records)

    # Aggregate tests.
    wilcoxon = stats.wilcoxon(post_compliances, pre_compliances, zero_method="wilcox",
                              alternative="two-sided", correction=False)
    r_rb = matched_pairs_rank_biserial(np.array(post_compliances),
                                       np.array(pre_compliances))
    lo, hi = bootstrap_median_ci(np.array(per_pair_deltas))

    per_item = mcnemar_per_item(pre, post)
    item_rows_str = " | ".join(
        f"{r['item']}:p={r['mcnemar_p']:.3f}"
        for _, r in per_item.iterrows() if pd.notna(r["mcnemar_p"])
    )

    # Combine: aggregate rows first, then per-pair rows.
    agg = pd.DataFrame([
        {"pair_id": "AGGREGATE", "n_pairs": n_pairs,
         "wilcoxon_stat": float(wilcoxon.statistic), "wilcoxon_p": float(wilcoxon.pvalue),
         "rank_biserial": r_rb, "median_delta": float(np.median(per_pair_deltas)),
         "boot_ci_low": lo, "boot_ci_high": hi,
         "mcnemar_items": item_rows_str[:2000]},
        {"pair_id": "META", "n_pairs": n_pairs,
         "wilcoxon_stat": float("nan"), "wilcoxon_p": float("nan"),
         "rank_biserial": float("nan"), "median_delta": float("nan"),
         "boot_ci_low": float("nan"), "boot_ci_high": float("nan"),
         "mcnemar_items": "see per-item CSV"},
    ])
    per_pair = pd.DataFrame(rows)
    out = pd.concat([agg, per_pair], ignore_index=True, sort=False)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False)

    # Also write the per-item McNemar table separately.
    per_item.to_csv(OUT.with_name("rq4_paired_per_item.csv"), index=False)
    print(f"wrote {len(out)} rows to {OUT}")
    print(f"  n_pairs={n_pairs}, median delta={np.median(per_pair_deltas):.3f}, "
          f"Wilcoxon p={wilcoxon.pvalue:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

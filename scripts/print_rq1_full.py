#!/usr/bin/env python3
"""Print the full RQ1 inventory: per-item compliance, broken down by source channel.

Reads the per-model coded CSVs (including the journal candidate sample)
and reports per-item compliance per source channel + overall.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CODING_DIR = PROJECT_ROOT / "data" / "coding"


def main() -> None:
    # Combine the per-model coded CSVs.
    by_id: dict[str, dict] = {}
    for f in sorted(CODING_DIR.glob("coded_full_*.csv")):
        if f.name == "coded_full_consensus.csv":
            continue
        with f.open() as fh:
            for r in csv.DictReader(fh):
                # Take the first occurrence per id (the primary model).
                if r["id"] not in by_id:
                    by_id[r["id"]] = r
    if not by_id:
        print("no coded CSVs found", file=sys.stderr)
        sys.exit(1)
    print(f"Total unique coded papers: {len(by_id)}")
    by_source: dict[str, int] = defaultdict(int)
    for r in by_id.values():
        by_source[r["source_channel"]] += 1
    for src, n in sorted(by_source.items()):
        print(f"  {src}: {n}")

    ITEM_COLS = [f"item_{i}" for i in range(1, 20)]
    sources = sorted(by_source)
    print()
    print("=" * 78)
    print("RQ1: per-item compliance (code >= 1) by source channel + overall")
    print("=" * 78)
    header = f"{'item':<7}"
    for s in sources:
        header += f" {s[:11]:>11}"
    header += f" {'ALL':>6}"
    print(header)
    print("-" * 78)
    for i, col in enumerate(ITEM_COLS, 1):
        line = f"item_{i:<2}"
        all_n = all_k = 0
        for s in sources:
            sub = [r for r in by_id.values() if r["source_channel"] == s]
            n = sum(1 for r in sub if r.get(col) not in (None, ""))
            k = sum(1 for r in sub if r.get(col) not in (None, "") and int(r[col]) >= 1)
            line += f" {k / n:>5.0%} ({n:>3})" if n else f" {'-':>11}"
            all_n += n
            all_k += k
        line += f" {all_k / all_n:>5.0%} ({all_n:>3})" if all_n else f" {'-':>11}"
        print(line)
    # Mean across items per source
    print("-" * 78)
    line = f"{'mean':<7}"
    for s in sources:
        sub = [r for r in by_id.values() if r["source_channel"] == s]
        means = []
        for col in ITEM_COLS:
            n = sum(1 for r in sub if r.get(col) not in (None, ""))
            k = sum(1 for r in sub if r.get(col) not in (None, "") and int(r[col]) >= 1)
            if n:
                means.append(k / n)
        line += f" {sum(means) / len(means):>10.0%}" if means else f" {'-':>11}"
    all_means = []
    for col in ITEM_COLS:
        n = sum(1 for r in by_id.values() if r.get(col) not in (None, ""))
        k = sum(1 for r in by_id.values() if r.get(col) not in (None, "") and int(r[col]) >= 1)
        if n:
            all_means.append(k / n)
    line += f" {sum(all_means) / len(all_means):>5.0%}" if all_means else f" {'-':>11}"
    print(line)

    # Per-paper overall compliance
    print()
    print("=" * 78)
    print("Per-paper overall compliance (fraction of 19 items reported as partial or full)")
    print("=" * 78)
    for s in sources:
        sub = [r for r in by_id.values() if r["source_channel"] == s]
        overall = []
        for r in sub:
            n = sum(1 for col in ITEM_COLS if r.get(col) not in (None, ""))
            k = sum(1 for col in ITEM_COLS if r.get(col) not in (None, "") and int(r[col]) >= 1)
            if n:
                overall.append(k / n)
        if overall:
            overall.sort()
            n_papers = len(overall)
            median = overall[n_papers // 2]
            iqr_lo = overall[n_papers // 4]
            iqr_hi = overall[3 * n_papers // 4]
            print(f"  {s:<45}  n={n_papers:>3}  median={median:.0%}  "
                  f"IQR=[{iqr_lo:.0%}, {iqr_hi:.0%}]  range=[{overall[0]:.0%}, {overall[-1]:.0%}]")


if __name__ == "__main__":
    main()

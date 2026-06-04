#!/usr/bin/env python3
"""RQ3 predictive-factors analysis: which paper features predict compliance?

Reads ``data/coding/coded_full_combined.csv``. The pre-registered descriptive
predictors were country of first author, AI role, empirical design, sample size,
and funding/COI disclosure. In this corpus, coded conservatively from
titles+abstracts, three of those five are **near-constant** and cannot support
inference:

* ``country_first_author`` (item_20): 193/220 = "unknown".
* ``funding_coi``          (item_27): only "unknown"/"unclear" (no yes/no).
* ``sample_size``          (item_24): numeric in only ~35% of papers.

RQ3 is therefore restricted to the predictors that carry real variation:
source channel (arXiv vs journal), AI role (item_22), and empirical design
(item_23). The degeneracy of the other three is itself a reporting finding and
is reported in the Limitations.

Model: an item-level logistic GEE (the same well-powered, within-paper-clustered
framework as RQ2), outcome = item reported (code >= 1) over the 19
TRIPOD-LLM-adapted items, with an exchangeable working correlation clustered by
paper and robust SEs. Fixed effects: channel + AI role + design. This is the
*adjusted* analogue of the RQ2 channel test and correctly accounts for the
correlation among a paper's items (a binomial-count GLM would treat the 19 items
as independent trials and badly understate the SEs). Coefficients are reported
as odds ratios with Holm-Bonferroni-adjusted p-values across the predictor terms.

Output ``data/analysis/rq3_predictors.csv``.

Run from the project root:
    python3 scripts/compute_rq3.py
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
IN = PROJECT_ROOT / "data" / "coding" / "coded_full_combined.csv"
OUT = PROJECT_ROOT / "data" / "analysis" / "rq3_predictors.csv"

ITEM_COLS = [f"item_{i}" for i in range(1, 20)]

# Descriptive-item column map (confirmed against scripts/code_ollama.py schema).
COL_AI_ROLE = "item_22"
COL_DESIGN = "item_23"

# Largest category as the reference level for numerical stability.
REF_AI_ROLE = "object_of_study"
REF_DESIGN = "simulation"


def main() -> int:
    if not IN.exists():
        print(f"missing {IN}; run scripts/build_coded_corpus.py first.", file=sys.stderr)
        return 1
    df = pd.read_csv(IN).reset_index(drop=True)
    if "channel" not in df.columns:
        df["channel"] = df["source_channel"].apply(
            lambda s: "arxiv" if str(s).strip().lower() == "arxiv" else "journal")
    df["paper_idx"] = np.arange(len(df))
    df["ai_role"] = df[COL_AI_ROLE].fillna("unknown").astype(str)
    df["design"] = df[COL_DESIGN].fillna("unknown").astype(str)
    for c in ITEM_COLS:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    long = df.melt(id_vars=["paper_idx", "channel", "ai_role", "design"],
                   value_vars=ITEM_COLS, var_name="item", value_name="code")
    long["code"] = pd.to_numeric(long["code"], errors="coerce")
    long = long.dropna(subset=["code"])
    long["reported"] = (long["code"] >= 1).astype(int)

    formula = (
        "reported ~ C(channel, Treatment(reference='arxiv')) + "
        f"C(ai_role, Treatment(reference='{REF_AI_ROLE}')) + "
        f"C(design, Treatment(reference='{REF_DESIGN}'))"
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        result = smf.gee(
            formula, groups="paper_idx", data=long,
            cov_struct=sm.cov_struct.Exchangeable(),
            family=sm.families.Binomial(),
        ).fit()

    params, conf = result.params, result.conf_int()
    names = [n for n in params.index if n != "Intercept"]
    raw_p = np.array([result.pvalues[n] for n in names])
    holm = multipletests(raw_p, method="holm")[1] if len(raw_p) else np.array([])

    rows = []
    for i, name in enumerate(names):
        rows.append({
            "predictor": name,
            "coef": float(params[name]),
            "se": float(result.bse[name]),
            "z": float(result.tvalues[name]),
            "pvalue_raw": float(result.pvalues[name]),
            "pvalue_holm": float(holm[i]),
            "odds_ratio": float(np.exp(params[name])),
            "or_ci_low": float(np.exp(conf.loc[name, 0])),
            "or_ci_high": float(np.exp(conf.loc[name, 1])),
        })
    meta = {"predictor": "META", "n_papers": int(len(df)),
            "n_item_obs": int(len(long)),
            "outcome": "item reported (item-level logistic GEE, exchangeable, "
                       "robust SE, clustered by paper)",
            "excluded_predictors": "country/funding/sample_size (near-constant)"}
    out = pd.concat([pd.DataFrame([meta]), pd.DataFrame(rows)],
                    ignore_index=True, sort=False)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False)
    print(f"wrote {len(out)} rows to {OUT}")
    for r in rows:
        star = "*" if r["pvalue_holm"] < 0.05 else " "
        print(f" {star} {r['predictor']}: OR={r['odds_ratio']:.2f} "
              f"[{r['or_ci_low']:.2f}, {r['or_ci_high']:.2f}] "
              f"p_holm={r['pvalue_holm']:.3g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

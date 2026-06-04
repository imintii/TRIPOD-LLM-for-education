#!/usr/bin/env python3
"""RQ2 source-difference analysis: does reporting compliance differ by channel?

Reads ``data/coding/coded_full_combined.csv`` (arXiv + journal, single-coder
primary model). The data structure is two-level: 19 TRIPOD-LLM-adapted items
(level 1) nested within papers (level 2), with papers drawn from a source
channel (arXiv vs one of six journals).

A pre-registered paper-level binary outcome (compliance >= 0.5) is **degenerate**
in this corpus (only ~10/220 papers reach it), so it cannot support a stable
paper-level logistic regression. We therefore answer RQ2 with three honest,
well-powered analyses:

1. Paper-level descriptive: mean/median per-paper compliance by channel, with a
   Mann-Whitney U test (the overall-compliance comparison).
2. Item-level GEE logistic (primary inferential model): outcome = item reported
   (code >= 1), fixed effect = channel (journal vs arXiv reference), with an
   exchangeable working correlation clustered by paper and robust SEs. This uses
   all 220 x 19 item observations and gives the odds that a journal article
   reports any given item relative to an arXiv preprint.
3. Between-venue / between-paper heterogeneity: a random-intercept logistic
   mixed model yields the paper-level ICC.

Output ``data/analysis/rq2_source_mixedlm.csv``: a META row with the descriptive
and ICC quantities, then the GEE fixed-effect coefficient row(s).

Run from the project root:
    python3 scripts/compute_rq2.py
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats

PROJECT_ROOT = Path(__file__).resolve().parent.parent
IN = PROJECT_ROOT / "data" / "coding" / "coded_full_combined.csv"
OUT = PROJECT_ROOT / "data" / "analysis" / "rq2_source_mixedlm.csv"

ITEM_COLS = [f"item_{i}" for i in range(1, 20)]
REFERENCE_CHANNEL = "arxiv"


def add_channel(df: pd.DataFrame) -> pd.DataFrame:
    if "channel" not in df.columns:
        df["channel"] = df["source_channel"].apply(
            lambda s: "arxiv" if str(s).strip().lower() == "arxiv" else "journal")
    return df


def paper_long(df: pd.DataFrame) -> pd.DataFrame:
    """One row per (paper, item): reported in {0,1}, channel, paper index."""
    df = df.reset_index(drop=True).copy()
    df["paper_idx"] = np.arange(len(df))
    long = df.melt(id_vars=["paper_idx", "channel", "source_channel"],
                   value_vars=ITEM_COLS, var_name="item", value_name="code")
    long["code"] = pd.to_numeric(long["code"], errors="coerce")
    long = long.dropna(subset=["code"])
    long["reported"] = (long["code"] >= 1).astype(int)
    return long


def icc_random_intercept(long: pd.DataFrame) -> float:
    """Paper-level ICC from a random-intercept logistic model (latent-scale)."""
    try:
        vc = {"paper": "0 + C(paper_idx)"}
        model = sm.BinomialBayesMixedGLM.from_formula(
            "reported ~ C(channel, Treatment(reference='%s'))" % REFERENCE_CHANNEL,
            vc, long)
        res = model.fit_vb(verbose=False)
        # vcp_mean is the log-sd of the random effect; variance = exp(2*logsd).
        log_sd = float(res.vcp_mean[0])
        var_re = float(np.exp(2 * log_sd))
        return var_re / (var_re + np.pi**2 / 3.0)
    except Exception as exc:  # noqa: BLE001
        print(f"ICC model failed: {exc}", file=sys.stderr)
        return float("nan")


def main() -> int:
    if not IN.exists():
        print(f"missing {IN}; run scripts/build_coded_corpus.py first.", file=sys.stderr)
        return 1
    df = add_channel(pd.read_csv(IN))

    # 1. Paper-level compliance + Mann-Whitney.
    for c in ITEM_COLS:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["n_items"] = df[ITEM_COLS].notna().sum(axis=1)
    df["compliance"] = (df[ITEM_COLS] >= 1).sum(axis=1) / df["n_items"].replace(0, np.nan)
    arx = df.loc[df["channel"] == "arxiv", "compliance"].dropna()
    jou = df.loc[df["channel"] == "journal", "compliance"].dropna()
    mw = stats.mannwhitneyu(jou, arx, alternative="two-sided")

    # 2. Item-level GEE logistic (primary inferential model).
    long = paper_long(df)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        gee = smf.gee(
            "reported ~ C(channel, Treatment(reference='%s'))" % REFERENCE_CHANNEL,
            groups="paper_idx", data=long,
            cov_struct=sm.cov_struct.Exchangeable(),
            family=sm.families.Binomial(),
        ).fit()

    # 3. ICC.
    icc = icc_random_intercept(long)

    params, conf = gee.params, gee.conf_int()
    coef_rows = []
    for name in params.index:
        if name == "Intercept":
            continue
        coef_rows.append({
            "predictor": name,
            "coef": float(params[name]),
            "se": float(gee.bse[name]),
            "z": float(gee.tvalues[name]),
            "pvalue": float(gee.pvalues[name]),
            "odds_ratio": float(np.exp(params[name])),
            "or_ci_low": float(np.exp(conf.loc[name, 0])),
            "or_ci_high": float(np.exp(conf.loc[name, 1])),
        })

    meta = {
        "predictor": "META",
        "n_papers": int(df["compliance"].notna().sum()),
        "n_arxiv": int(len(arx)),
        "n_journal": int(len(jou)),
        "paper_compliance_mean_arxiv": round(float(arx.mean()), 4),
        "paper_compliance_mean_journal": round(float(jou.mean()), 4),
        "paper_compliance_median_arxiv": round(float(arx.median()), 4),
        "paper_compliance_median_journal": round(float(jou.median()), 4),
        "mannwhitney_U": float(mw.statistic),
        "mannwhitney_p": float(mw.pvalue),
        "icc_paper": round(icc, 4) if icc == icc else float("nan"),
        "model": "item-level GEE logistic (exchangeable, robust SE, clustered by paper)",
    }

    out = pd.concat([pd.DataFrame([meta]), pd.DataFrame(coef_rows)],
                    ignore_index=True, sort=False)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False)
    print(f"wrote {len(out)} rows to {OUT}")
    print(f"  paper-level compliance: arxiv mean={arx.mean():.3f} journal mean={jou.mean():.3f} "
          f"Mann-Whitney p={mw.pvalue:.3f}")
    for r in coef_rows:
        print(f"  GEE {r['predictor']}: OR={r['odds_ratio']:.2f} "
              f"[{r['or_ci_low']:.2f}, {r['or_ci_high']:.2f}] p={r['pvalue']:.3g}")
    print(f"  ICC (paper) = {icc:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

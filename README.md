# Reporting AI in education research: a methodological audit of 2025–2026 publications against an adapted TRIPOD-LLM checklist

This repository contains a methodological audit of how AI use is
reported in 2025–2026 education research, scored against a 19-item
TRIPOD-LLM-derived education checklist adapted by a 5-expert panel.

## What's in here

```
.
├── data/                                      (the audit data)
│   ├── corpus/                                (raw and screened corpora)
│   ├── coding/                                (codebooks, pilot data, IRR)
│   ├── analysis/                              (RQ1–RQ4 analysis outputs)
│   └── protocol/                              (OSF protocol deposit; search-strategy log)
├── scripts/                                   (Python pipeline: fetch, screen, code, analyse)
│   ├── fetch_arxiv.py                         (arXiv API)
│   ├── fetch_journals.py                      (Elsevier, Wiley, SAGE)
│   ├── find_pairs.py                          (RQ4 pairing pass)
│   ├── screen_titles.py                       (LLM-assisted title/abstract screening)
│   ├── compute_irr.py                         (inter-rater reliability)
│   ├── compute_rq1.py                         (per-item compliance, Wilson CIs)
│   ├── compute_rq2.py                         (mixed-effects logistic regression)
│   ├── compute_rq3.py                         (multivariable logistic regression)
│   └── compute_rq4.py                         (Wilcoxon, McNemar, bootstrap)
├── requirements.txt                           (Python dependencies)
└── README.md                                  (this file)
```

## Reproducing the audit

To reproduce the audit:

1. Set the environment variables: `ANTHROPIC_API_KEY` (or
   `OPENAI_API_KEY`) for the screening LLM; `ELSEVIER_API_KEY`,
   `WILEY_API_KEY` for the journal fetches.
2. Run `python3 scripts/fetch_arxiv.py` (in the background; takes
   10–20 minutes).
3. Run `python3 scripts/fetch_journals.py` (5–15 minutes per
   journal).
4. Run `python3 scripts/screen_titles.py --provider claude` (or
   `openai`) to screen title/abstract.
5. Run `python3 scripts/find_pairs.py` for the RQ4 pairing pass.
6. Run the dual-coding pipeline manually (Task 4.5 in
   `docs/superpowers/plans/2026-06-02-ai-in-edu-research-audit-plan.md`).
7. Run `python3 scripts/compute_irr.py` for the IRR analysis.
8. Run the four RQ analyses (`compute_rq1.py` through
   `compute_rq4.py`).

## License and citation

The TRIPOD-LLM statement is by Collins et al. (2024); we cite it
throughout and adapt the checklist to education research with
attribution. The PRISMA-2020 statement is by Page et al. (2021);
we follow it for the protocol and the flow diagram.

When citing the audit, please cite the *manuscript* once it is
accepted.

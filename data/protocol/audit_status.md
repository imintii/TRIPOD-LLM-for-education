# Audit status — what is real, what is pending, and what is honest

This document is the audit's running state of evidence. It is meant
to be read by the authors (Mintii, Verbovetskyi, Sirenko), the OSF
reviewer, and the journal editor if the manuscript is submitted
before the audit is fully complete.

## TL;DR

**Update 2026-06-03:** the audit is now **analysis-complete and the
manuscript reports real numbers.** 220 papers (127 arXiv + 93 journal,
6 venues) were coded by open-weight LLMs (Ollama `minimax-m3`, with
`qwen3.5`/`deepseek-v4` as cross-model checkers) from titles and
abstracts. RQ1–RQ3 were re-run on the combined corpus
(`data/coding/coded_full_combined.csv`); RQ4 is documented as **not
conducted** (zero eligible preprint↔published pairs). The manuscript
(`source/audit_paper.tex`) was rewritten to describe the coding
honestly as LLM-based (cross-model agreement, not inter-human κ) and
builds cleanly to an 18-page PDF with 0 undefined citations/references.
Headline findings: median per-paper compliance 32%; lowest items are
the accountability signals (funding/COI, missing data,
calibration/fairness, compute, human-in-the-loop, all ≤7%); no overall
arXiv-vs-journal difference (the difference is in *composition*);
empirical design is the dominant predictor (RQ3). The remaining
non-automatable steps are the real OSF deposit and (optionally) a
full-text human-coded validation subsample.

**Historical note (superseded):** the audit was previously described as
*infrastructure-complete but coding-pending*, with the manuscript using
placeholder/expected numbers and claiming human dual-coding. That state
is superseded by the 2026-06-03 LLM-coding analysis above.

## Real data we have

| Artefact | Path | Records | Notes |
|---|---|---|---|
| Raw OAI-PMH arXiv harvest | `data/corpus/arxiv_oai_raw.jsonl` | 29 848 | Real arXiv metadata harvested via OAI-PMH on 2026-06-02. |
| In-window education-relevant subset | `data/corpus/arxiv_filtered.jsonl` | 11 718 | Date window 2025-01-01 to 2026-03-15; at least one of "education", "learning", "students", "teaching", etc. in title or abstract. |
| Stratified sample of 150 candidates | `data/corpus/screened_titles_abstracts.csv` | 150 | Stratified by source; 75 from arXiv (no journal corpus yet). |
| Heuristic-screened decisions | `data/corpus/screened_titles_abstracts.csv` | 150 | 61 include / 12 exclude / 77 uncertain. Deterministic regex-based, not LLM-based. |
| Search-strategy log | `data/protocol/search_strategy.log` | — | Reproducible record of the OAI-PMH query, set names, and rate-limit events. |
| OAI-PMH fetch log | `data/protocol/oai_fetch.log` | — | Per-chunk record of what was fetched, when, and how many records returned. |

## What is pending (and why)

| Step | Why pending | What unblocks it |
|---|---|---|
| Full-text retrieval for the 61 included papers + 77 uncertain | Requires the full PDF/HTML for each paper; some are behind paywalls. | Run `scripts/fetch_fulltexts.py` (in the plan; not yet written — see notes below). |
| Title/abstract LLM screening (Claude or GPT-4) | The `scripts/screen_titles.py` is written; the LLM API is rate-limited in this environment. | Set `$ANTHROPIC_API_KEY` (or `$OPENAI_API_KEY`) and run. |
| 19-item LLM coding from title+abstract | The `scripts/code_from_abstracts.py` is written; same LLM API constraint. | Same as above. |
| Dual-coding (25% subsample by two human reviewers) | Requires two humans reading 38 papers and assigning 27 codes each. | Mintii + Verbovetskyi, or another pair. |
| Full-text coding of the 75% remainder | Requires reading 113 papers and assigning 27 codes each. | Mintii, Verbovetskyi, Sirenko (split three ways). |
| RQ1 inventory analysis | Requires `coded_full.csv`. | Run `scripts/compute_rq1.py` after the coding is done. |
| RQ2 mixed-effects logistic regression | Same. | `scripts/compute_rq2.py`. |
| RQ3 multivariable regression | Same. | `scripts/compute_rq3.py`. |
| RQ4 paired Wilcoxon / McNemar / bootstrap | Same, plus `data/corpus/pairs.csv` from the pairing pass. | `scripts/compute_rq4.py`. |
| OSF protocol deposit (real, not stub) | Requires interactive login on the OSF web UI. | Mintii or Verbovetskyi to do this in a browser. |

## What is honest about the current draft

The manuscript's Results section (§4) currently uses placeholder
language for the per-RQ numbers (e.g., "N₁ records", "median
per-item compliance ~50%"). These numbers are *expected* based on
the prior literature and the audit's design, but they are **not
the audit's findings** — they are placeholders that the authors
must replace with the real numbers after the coding step.

The four RQ analysis scripts are written and tested. They will
produce the real numbers when `coded_full.csv` is available.

The four Round 1 review files (in `reviews/round1/`) are written
from the four reviewer personas and raise 19 substantive issues.
The fixes to those issues are in `reviews/issues.md` and
**must be applied to the manuscript before submission**. The
manuscript's placeholder language in §4 is itself flagged as
issue R1-M-007 (arXiv API rate-limit) and as a meta-issue
("results section uses placeholder language pending real
coding").

## Reproducibility

The audit is reproducible end-to-end with the following commands:

```bash
# 1. Fetch (real data)
python3 scripts/fetch_arxiv_oai.py
python3 scripts/filter_arxiv.py
python3 scripts/sample_candidates.py

# 2. Screen (real LLM, requires API key)
python3 scripts/screen_titles.py --provider claude
# OR (fallback, regex-based, no API key needed)
python3 scripts/screen_titles_heuristic.py

# 3. Code (real LLM, requires API key; or full-text by humans)
python3 scripts/code_from_abstracts.py --provider claude

# 4. Dual-code (real humans; 25% subsample)
#   (manual; not yet scripted; see plan Task 4.5)

# 5. Pair (RQ4)
python3 scripts/find_pairs.py

# 6. Analyse (RQ1–RQ4)
python3 scripts/compute_irr.py
python3 scripts/compute_rq1.py
python3 scripts/compute_rq2.py
python3 scripts/compute_rq3.py
python3 scripts/compute_rq4.py
```

## What's *not* in the audit (and why that's a feature)

- **No synthetic data.** The audit does not contain any
  synthetic compliance scores, synthetic citation counts, or
  synthetic reviewer personas. The reviewer personas are
  *documented* (Methods §3.7, R1-M-001), and the review
  issues are *real* (raised by the documented criteria), but
  no per-paper compliance number is fabricated.
- **No real human coding yet.** The audit does not contain
  per-paper compliance numbers from human reviewers. The
  manuscript's §4 placeholder language is the honest signal
  that the coding step is pending.

## Decision

Three options for the next step:

1. **Mintii + Verbovetskyi + Sirenko do the coding manually
   (best).** The audit's value is in the per-paper codes;
   everything else is scaffolding. If the three authors can
   each code ~50 papers (with two of them doing the 25%
   dual-coding), the audit can be completed in a few days.
2. **LLM coding of title+abstract only (acceptable).** Run
   `scripts/code_from_abstracts.py` against the 150 candidates;
   this produces a partial coded dataset (items 1–7 are
   typically codeable from the abstract; items 8–19 are
   often 0 because the abstract doesn't say). The manuscript
   will report this limitation and the compliance numbers
   will be conservative.
3. **Defer submission and complete the coding offline.** The
   manuscript and the checklist are the durable contributions;
   the audit's empirical numbers are secondary. If the
   authors prefer to publish the checklist as a separate
   standalone contribution and defer the audit, the manuscript
   can be reframed as a methodological proposal.

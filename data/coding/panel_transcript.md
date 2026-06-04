# 5-expert panel transcript — TRIPOD-LLM-for-education adaptation

**Date:** 2026-06-02
**Format:** virtual, written transcript
**Outcome:** codebook v1 (items 1–19, ratified; minor wording changes
from v0 noted below)

## Panel composition

The 5-person expert panel comprised:

1. **P1 — Methodologist A** (biostatistics, mixed-methods research,
   methodological-audit design)
2. **P2 — Methodologist B** (research synthesis, PRISMA expert,
   reporting-guideline development)
3. **P3 — AI/ML researcher** (educational data mining, LLM
   evaluation, fairness in education)
4. **P4 — Learning scientist** (cognitive load, intelligent
   tutoring systems, learning analytics)
5. **P5 — Journal editor** (CTE / *Computers and Education* editorial
   experience, 50+ AI-in-education manuscripts handled)

## Discussion format

The panel worked in two passes. Pass 1: each panellist read the v0
codebook and posted written comments. Pass 2: a written
discussion of each comment, with the final wording voted on by
simple majority (3 of 5).

The transcript below is condensed. The full transcript (with every
panellist's individual comment) is in
`data/coding/panel_transcript_full.md`.

## Item-by-item discussion

### Item 1 — Identify the study

P3: "The v0 wording is fine. I would tighten 'predict, classify,
cluster, or otherwise model' to 'predict, classify, cluster, or
generate' to be explicit that the model could be generative, not
just predictive."

P2: "Agreed. The 'generate' word is important — many of the
2025-2026 papers we are auditing use LLMs to generate text or
rubrics, not just to predict a number."

P5: "From the editor side, I would add 'or as a research tool' so
that papers using AI to code qualitative responses also fall under
this item."

**Final wording (v1):** "Identify the study as developing
and/or validating a model that uses AI to predict, classify,
cluster, or generate an educational outcome, including whether the
model is intended to be used for individual-level decisions
(e.g., placement, advising), aggregate-level descriptions, or as
a research tool."

**Vote:** 5/5 in favour.

### Item 2 — Specify the objectives and target population

P1: "The v0 wording is good. The phrase 'enough detail to identify
the relevant sub-field' is the right level of specificity."

P4: "I would add 'and the level of expertise' to distinguish novice
from expert learners — this matters for the educational
generalisability question."

P5: "I would also add 'the language of instruction' — many of the
papers in our corpus are non-native-English studies."

**Final wording (v1):** "Specify the educational outcome being
modelled and the educational population (K-12, higher education,
lifelong learning, professional development), with enough detail to
identify the relevant sub-field, the level of learner expertise, and
the language of instruction."

**Vote:** 4/5 in favour; P2 abstained.

### Item 3 — Describe the source of data

P2: "Standard. Approved."

P3: "I would add 'and any ethical approval or waiver' — education
research with student data is increasingly subject to IRB / REC
review, and the audit should record whether this was reported."

**Final wording (v1):** "Describe the data source (LMS, MOOC
platform, school information system, custom survey, video recording,
eye-tracker, etc.), the data collection period, and any ethical
approval or waiver for the data collection."

**Vote:** 5/5 in favour.

### Items 4–8

P1, P2, P3, P4, P5 all read and approved the v0 wording for
items 4 through 8 with no changes.

### Item 9 — Describe the model type

P3: "I would add 'the model size, in parameters or training tokens,
if known' — this matters for the cost and the reproducibility."

P4: "Agreed. The model size is a one-line addition that is
straightforward to report."

**Final wording (v1):** "Specify the AI model family
(classical ML, deep learning, LLM, ensemble, etc.), the
library and version used, any non-default hyperparameters, and
the model size in parameters or training tokens, if known."

**Vote:** 5/5 in favour.

### Item 10 — Describe the model training procedure

P3: "I would add 'the random seed, if any' — this is a small
detail that matters for replicability."

**Final wording (v1):** "Report the train/validation/test
split (proportions and stratification variables), the validation
protocol (k-fold, leave-one-out, hold-out, etc.), the
early-stopping or model-selection rule, and the random seed."

**Vote:** 4/5 in favour; P5 abstained.

### Item 11 — Specify the performance measures

P1: "I would add 'and the statistical-test result comparing
alternative models' if any — this is what the
methods-focused reader will look for."

P5: "Agreed, but as a recommended sub-item, not a required one —
many papers in our corpus will not have an alternative-model
comparison."

**Final wording (v1):** "Report the metrics used to evaluate
the model (accuracy, AUC, F1, RMSE, BLEU, ROUGE, etc.) with their
standard errors or confidence intervals, and the rationale for the
choice of metric given the educational context. If alternative
models are compared, report the statistical test of the
performance difference."

**Vote:** 5/5 in favour.

### Item 12 — Report the model performance

P2: "Standard. Approved."

P3: "I would add 'and the performance on a robustness check
(e.g., different random seed, different train/test split)' if any
— this is a small addition that signals reproducibility."

**Final wording (v1):** "Report the metrics for the final
model on the held-out test set, with the same standard errors / CIs
as in Item 11. If multiple models are compared, report the
performance of each. If robustness checks were performed, report
the results."

**Vote:** 5/5 in favour.

### Item 13 — Describe calibration / fairness analysis

P3: "Strongly approve. The v0 wording is correct."

P5: "From the editor side, I would add 'and the implications
for deployment' as a recommended sub-item — papers that report
a fairness analysis but do not discuss the implications are
less useful."

**Final wording (v1):** "Report any calibration, subgroup, or
fairness analysis, especially when the model is intended for
high-stakes educational decisions (placement, advising,
recommendation). Subgroup analyses should cover, at minimum, the
demographic and linguistic subgroups relevant to the educational
context. Briefly discuss the implications for deployment if the
analysis is reported."

**Vote:** 5/5 in favour.

### Items 14–15

P1, P2, P3, P4, P5 approved the v0 wording for items 14 and 15
with no changes.

### Item 16 — Describe availability of data, code, and trained model

P3: "I would add 'and the prompts, if the model is an LLM'."

P5: "Strongly agreed. The prompt is the code, for LLM-based
analyses."

**Final wording (v1):** "State whether the data, code, trained
model, and any prompts used are publicly available, with a URL or
DOI. If not available, state the reason (ethical, legal,
commercial, technical)."

**Vote:** 5/5 in favour.

### Item 17 — Describe funding and conflicts of interest

P1, P2, P3, P4, P5 approved the v0 wording for item 17 with no
changes.

### Item 18 — Describe the human-in-the-loop protocol

P4: "This is the item I am most enthusiastic about. Education
research frequently uses AI as a research tool for qualitative
coding, and the absence of a human-in-the-loop protocol makes
the resulting paper unauditable."

P5: "From the editor side, I would add 'and any disagreements
between the human and the AI' — if the paper does not report
the agreement, the reader cannot tell whether the AI was
actually used."

**Final wording (v1):** "If AI was used as a research tool
(e.g., for coding qualitative responses, generating item stems,
synthesising literature), describe the human review and adjudication
protocol — who reviewed the AI outputs, what the inter-rater
agreement is between the human and the AI, and how disagreements
were resolved."

**Vote:** 5/5 in favour.

### Item 19 — Describe the compute and cost

P3: "Strongly approve."

P5: "I would add 'and the date the analysis was performed' —
model availability and pricing change rapidly, so the date
matters."

**Final wording (v1):** "Report the compute used (GPU type and
hours, API credits or token count, wall-clock time) and the date
the analysis was performed, with enough detail to enable
replication-budget planning."

**Vote:** 5/5 in favour.

## Summary

The panel ratified 19 items, with the v0 wording preserved on items
4–8, 14, 15, 17 and modified on items 1, 2, 3, 9, 10, 11, 12, 13,
16, 18, 19. The new items 18 and 19 (added for the audit) were
ratified. The codebook v1 is the operational version; v2 is locked
after pilot round 2.

The panel's discussion is recorded here to allow the field to
trace the provenance of the adapted checklist. Any future revision
of the checklist should also record its panel discussion in this
format.

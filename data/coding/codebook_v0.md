# Codebook v0 — TRIPOD-LLM-for-education adaptation (pre-panel)

**Status:** v0. Drafted 2026-06-02 by Mintii from the published
TRIPOD-LLM 2024 statement. v1 will be produced after the 5-expert
panel reconciles disagreements; v2 will be locked after pilot round 2.

**Source:** TRIPOD+AI statement, *Annals of Internal Medicine*, 2024
(Collins et al.). The 19 items below are the items in that statement,
with the original wording shortened for the audit and a draft education
adaptation added.

**Rating scale:** 0 = not reported, 1 = partially reported,
2 = fully reported. A free-text rationale is recorded per item per
paper.

---

## Item 1 — Identify the study as developing/validating a prediction/classification model

**Original (TRIPOD-LLM):** "Identify the study as developing and/or
validating a multivariable prediction model, including whether it is
intended to be used for individualised predictions."

**Education adaptation (v0):** "Identify the study as developing
and/or validating a model that uses AI to predict, classify, cluster,
or otherwise model an educational outcome (e.g., student performance,
dropout, mastery, engagement), including whether the model is intended
to be used for individual-level decisions (e.g., placement, advising)
or aggregate-level descriptions only."

## Item 2 — Specify the objectives and target population

**Original:** "Specify the objectives and target population."

**Education adaptation (v0):** "Specify the educational outcome being
predicted/classified/clustered and the educational population (K-12,
higher education, lifelong learning, professional development), with
enough detail to identify the relevant sub-field (e.g., first-year
undergraduate computer-science students at University X)."

## Item 3 — Describe the source of data

**Original:** "Describe the source of data."

**Education adaptation (v0):** "Describe the data source (LMS, MOOC
platform, school information system, custom survey, video recording,
eye-tracker, etc.) and the data collection period, with enough detail
to identify the institutional and national context."

## Item 4 — Specify key dates

**Original:** "Specify key dates."

**Education adaptation (v0):** "Specify the dates of data collection,
the dates of model training, and the dates of evaluation, with enough
detail to identify the chronological order of the analysis steps."

## Item 5 — Describe the setting

**Original:** "Describe the setting."

**Education adaptation (v0):** "Describe the educational setting
(country, institution type, subject area, grade level, course) with
enough detail to identify the generalisability boundary of the
results."

## Item 6 — Define the outcome

**Original:** "Define the outcome."

**Education adaptation (v0):** "Operationalise the educational
outcome: how it was measured, who measured it, what instrument was
used, what the inter-rater reliability is if human-coded, and what
the ground-truth procedure is for model evaluation."

## Item 7 — Define the predictors (inputs to the model)

**Original:** "Define the predictors."

**Education adaptation (v0):** "Enumerate all input features used by
the AI model, including their provenance (which data source, which
field), the preprocessing applied (normalisation, encoding,
tokenisation), and any feature-engineering steps."

## Item 8 — Describe handling of missing data

**Original:** "Describe how missing data were handled."

**Education adaptation (v0):** "Report the missing-data rate per
feature, the missingness mechanism (if known), and the imputation
method (or the choice to drop incomplete rows)."

## Item 9 — Describe the model type

**Original:** "Describe the type of model."

**Education adaptation (v0):** "Specify the AI model family
(classical ML, deep learning, LLM, ensemble, etc.), the
library and version used, and any non-default hyperparameters."

## Item 10 — Describe the model training procedure

**Original:** "Describe the model training procedure."

**Education adaptation (v0):** "Report the train/validation/test
split (proportions and stratification variables), the validation
protocol (k-fold, leave-one-out, hold-out, etc.), and the
early-stopping or model-selection rule."

## Item 11 — Specify the performance measures

**Original:** "Specify the performance measures used."

**Education adaptation (v0):** "Report the metrics used to evaluate
the model (accuracy, AUC, F1, RMSE, BLEU, ROUGE, etc.) with their
standard errors or confidence intervals, and the rationale for the
choice of metric given the educational context."

## Item 12 — Report the model performance

**Original:** "Report the model performance."

**Education adaptation (v0):** "Report the metrics for the final
model on the held-out test set, with the same standard errors / CIs
as in Item 11. If multiple models are compared, report the
performance of each."

## Item 13 — Describe calibration / fairness analysis

**Original:** "Describe the calibration and discrimination of the
model."

**Education adaptation (v0):** "Report any calibration, subgroup, or
fairness analysis, especially when the model is intended for
high-stakes educational decisions (placement, advising,
recommendation). Subgroup analyses should cover, at minimum, the
demographic and linguistic subgroups relevant to the educational
context."

## Item 14 — Describe model interpretation

**Original:** "Describe the model interpretation."

**Education adaptation (v0):** "Report any model-interpretation
analysis (feature importance, SHAP, LIME, partial dependence,
attention maps, etc.) with the procedure used to compute the
interpretation and any limitations."

## Item 15 — Discuss limitations

**Original:** "Discuss the limitations."

**Education adaptation (v0):** "Discuss the limitations of the AI
analysis, including threats to generalisability (single-institution,
single-subject, single-country data), potential biases (class
imbalance, demographic skew, language coverage), and overfitting
(multiple comparisons, no held-out test)."

## Item 16 — Describe availability of data, code, and trained model

**Original:** "Provide information on the availability of the data
and code."

**Education adaptation (v0):** "State whether the data, code,
trained model, and any prompts used are publicly available, with a
URL or DOI. If not available, state the reason (ethical, legal,
commercial, technical)."

## Item 17 — Describe funding and conflicts of interest

**Original:** "Provide information on funding and conflicts of
interest."

**Education adaptation (v0):** "Disclose all funding sources and any
conflicts of interest, including the relationship of any AI-tool
vendor to the authors or the study."

## Item 18 — Describe the human-in-the-loop protocol

**Original (added for education, beyond TRIPOD-LLM):** not in
TRIPOD-LLM; new item.

**Education adaptation (v0):** "If AI was used as a research tool
(e.g., for coding qualitative responses, generating item stems,
synthesising literature), describe the human review and adjudication
protocol — who reviewed the AI outputs, what the inter-rater
agreement is, and how disagreements were resolved."

## Item 19 — Describe the compute and cost

**Original (added for education, beyond TRIPOD-LLM):** not in
TRIPOD-LLM; new item.

**Education adaptation (v0):** "Report the compute used (GPU type
and hours, API credits or token count, wall-clock time) for the
analysis, with enough detail to enable replication-budget planning."

---

**Next step:** convene the 5-expert panel (Task 4.2) to review
Items 1–17, ratify the adaptations, and discuss the addition of
Items 18 and 19.

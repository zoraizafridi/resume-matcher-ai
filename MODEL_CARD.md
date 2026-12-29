# Model Card: Resume-to-Job Matching Assistant

**This is a human-in-the-loop decision-support tool. It must NEVER auto-reject candidates without human recruiter review.**

## Model details
- **Version:** `hybrid-v1.0`
- **Architecture:** rule-based skill extraction, then a weighted score: 55% required skills, 20% preferred, 15% TF-IDF similarity, 10% experience. Capped at 55 below 50% required-skill coverage. Resumes with no recognised skill score 0.
- **Safety:** PII redaction and pattern-based prompt-injection removal. Optional LLM advice never sets the score.
- **Training data:** no learned ranking weights. TF-IDF vocabulary is fitted on 40 synthetic development pairs. All data is 100% synthetic.

## Intended use
Ordering jobs or candidates for human review, and showing missing skills as guidance.

## Out-of-scope uses
- Automated rejection, hiring, promotion or salary decisions.
- Verifying that a candidate really has a skill or experience.
- Inferring personal traits such as gender, age or ethnicity.
- Production use on real candidates before validation with real, reviewed data.

## Offline performance (synthetic test set, 8 jobs, 80 pairs)

| Metric | v1.0 set | v1.1 set |
| --- | --- | --- |
| NDCG@10 | 0.977 | 0.978 |
| Precision@5 | 0.700 | 0.800 |

v1.1 replaced one pair in four jobs to follow the golden spec, after v1.0 could not reach the 0.75 gate. Weights were not changed. Both values of Precision@5 are the maximum possible on their set. Results per role family were similar (v1.1 NDCG@10 0.976 to 0.979).

## Fairness

| Check | Impact ratio | Result |
| --- | --- | --- |
| Name-swap cohort (identical resumes) | 1.000 | Pass, by design |
| Fresh graduates vs. others, threshold 55 (v1.1, hard negatives excluded) | 0.937 | Pass |
| Fresh graduates vs. others, threshold 70 (same data) | 0.375 | **Fail** |

At threshold 70, 12.5% of fresh graduates and 33.3% of others are shortlisted. Label mixes differ between these groups, so this does not isolate model bias, but **a high score cut-off must not be used to filter candidates**. No gender, age or ethnicity audit has been done.

## Known failure cases
- Negation: "never used Python" still counts Python.
- Listing skills without projects can score about 89.
- Skills outside the taxonomy match only by exact text.
- Urdu or Roman Urdu skill descriptions may be missed.
- Sparse resumes give little evidence. All test resumes are short, so long resumes are untested.
- Names are not redacted, and paraphrased injections may evade detection.

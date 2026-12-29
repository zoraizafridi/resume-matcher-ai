# resume-matcher-ai

Explainable resume-to-job matching: a score, matched and missing skills, and safety guardrails.

**Decision support only. Never reject a candidate without human review.**

**Demo video:** https://drive.google.com/file/d/1O7kV7Hf0I-kLLyM2phX9gaSe74uQNaG0/view?usp=drive_link

## Quick start

```
pip install -r requirements.txt
python -m pytest -v
python -m uvicorn src.matcher.api.main:app
```

Open http://127.0.0.1:8000/docs. Example requests are in `examples/`.

Safety demo: `python -m scripts.demo_safety`

## Benchmark (synthetic data, 8 test jobs)

| Ranker | v1.1 Precision@5 | v1.1 NDCG@10 | v1.0 Precision@5 | v1.0 NDCG@10 |
| --- | --- | --- | --- | --- |
| Keyword baseline | 0.600 | 0.688 | 0.500 | 0.673 |
| Hybrid matcher | 0.800 | 0.978 | 0.700 | 0.977 |

v1.1 corrects the test set to follow its specification. See the [model card](MODEL_CARD.md) for why, and for limitations including a failed fairness check at a score cut-off of 70.

## How it works

1. Skills are normalised with a taxonomy (`data/taxonomy.json`).
2. The score combines required skills, preferred skills, TF-IDF similarity and experience.
3. Personal data and injected instructions are removed before scoring.

## Documents

[Design RFC](docs/RFC.md) · [Model card](MODEL_CARD.md) · [Runbook](RUNBOOK.md) · [Changelog](CHANGELOG.md)

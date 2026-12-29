# Changelog

## [1.0.0]

### Added
- Seeded synthetic data generator.
- Skill normalizer with a JSON taxonomy.
- Explainable hybrid matcher and golden benchmark.
- FastAPI service with `/healthz` and `/api/v1/match`.
- PII redaction, prompt-injection removal and offline advice fallback.
- Ranking, behavioral, fairness and API test gates with CI.
- Model card, runbook and `deterministic_only` mode.

### Fixed
- The API now applies guardrails before scoring.
- Resumes with no recognised skill score 0.

### Known limitations
- All evaluation data is synthetic.
- Negated skills are still counted.

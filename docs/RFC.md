# RFC: Smart Resume-to-Job Matching Assistant

Status: Draft · Week 1, Task 2 · Repository: zoraizafridi/resume-matcher-ai

**Goal:** for any of 50,000 candidates, rank 5,000 active jobs and explain every score. **Non-goal:** automated hiring or rejection decisions. All latency figures below are p95 targets, not measurements.

## 1. Two-stage architecture

```
Resume/job update → normalise skills → embed → update index      (offline)

Request(candidate_id)
  → Stage 1: skill index + vector search → top 100 jobs          (<25 ms)
  → Stage 2: score, explain, sort → top N as JSON                (<125 ms)
```

**Offline.** Embeddings are computed when a resume or job changes, never during a match request. With a 384-dimension model (proposed: all-MiniLM-L6-v2), 5,000 job vectors take about 7.7 MB and 50,000 candidate vectors about 77 MB.

**Stage 1: recall.** Two searches run over active jobs:

- An in-memory inverted index (`skill → job_ids`) ranks jobs by overlap, weighting rare skills higher.
- Exact cosine search over the job matrix finds similar skill profiles. At 5,000 rows, no approximate-nearest-neighbour service is needed.

The two ranked lists are merged with reciprocal rank fusion and cut to 100. Target: at least 95% of the top 10 from scoring all 5,000 jobs must appear in these 100.

**Stage 2: explainable re-ranking.** A deterministic scorer, with no LLM call, computes:

| Component | Points |
| --- | --- |
| Required skills: matched ÷ total × 70 | 0–70 |
| Preferred skills: matched ÷ total × 15 | 0–15 |
| Semantic similarity: cosine, clipped to 0–1, × 15 | 0–15 |

If a job lists no preferred skills, that component is dropped and the rest is rescaled to 100. A candidate with no recognised skills gets `status: "insufficient_data"` and no score. The weights are a starting policy, not learned values.

**Mandatory-skill cap.** If a candidate is missing 50% or more of a job’s required skills, the final score is `min(score, 40)`, however high the semantic similarity is. For example, with 2 of 4 required skills missing, 35 + 15 + 14 = 64 becomes 40. The response shows the deduction as `mandatory_gap_penalty` (here −24), so the breakdown still adds up. Capped jobs are ordered among themselves by their score before the cap. A job with no required skills is rejected at ingestion.

## 2. Canonical skill taxonomy

A versioned alias file maps raw text to one ID. Normalise Unicode, lowercase, trim and collapse spaces, then do an exact alias lookup. There is no substring or fuzzy matching, so `java` never matches `javascript`.

| Raw variants | Canonical ID |
| --- | --- |
| Vue3, Vue.js | `vue` |
| sklearn, scikit-learn | `scikit-learn` |
| Postgres, PostgreSQL | `postgresql` |
| NodeJS, Node.js | `node.js` |
| ReactJS, React.js, `react ` | `react` |
| JS, JavaScript | `javascript` |
| Python3, PYTHON, `python ` | `python` |
| Torch, PyTorch | `pytorch` |
| ML, Machine Learning | `machine-learning` |
| Amazon Web Services, AWS | `aws` |

Unknown terms go to a review queue. A separate one-way table handles implications: `postgresql` satisfies `sql`, but `sql` does not satisfy `postgresql`.

**Mandatory vs. nice-to-have.** Jobs store `required_skills` and `preferred_skills` separately. When parsing free text, “must” and “required” mean mandatory; “plus” and “nice to have” mean preferred. Unclear skills default to preferred and are flagged for the employer. If a skill is in both lists, required wins. A missing required skill lowers the score but does not hide the job.

## 3. Explainable API contract

`GET /v1/candidates/{candidate_id}/matches?limit=10` returns `200` with this shape (one result shown, values illustrative):

```json
{
  "candidate_id": "CAND-0042",
  "status": "ok",
  "model_version": "hybrid-1.0.0",
  "taxonomy_version": "1.0.0",
  "retrieval_mode": "hybrid",
  "results": [
    {
      "job_id": "JOB-014",
      "title": "Backend Developer",
      "score": 72.0,
      "matched_required": ["python", "fastapi", "postgresql"],
      "missing_required": ["docker"],
      "matched_preferred": ["linux"],
      "missing_preferred": ["aws"],
      "score_breakdown": {
        "required_skills": {"points": 52.5, "max": 70},
        "preferred_skills": {"points": 7.5, "max": 15},
        "semantic_similarity": {"points": 12.0, "max": 15},
        "mandatory_gap_penalty": {"points": 0.0, "applied": false, "cap": 40}
      },
      "upskilling_tip": "Learn Docker: it is required for this job and adds 17.5 points from skill coverage."
    }
  ]
}
```

The breakdown adds up to the score. Any points quoted in a tip come from re-scoring the job with that skill added, so they account for the cap and for fallback rescaling. The tip comes from a template and picks the missing required skill that appears most often in the candidate’s top 100 jobs. If none is missing, it uses a preferred skill, or is `null`. An unknown candidate returns `404`.

## 4. Evaluation, fairness and fallback

**Chronological split.** Train on January–April 2025, validate on May, test once on June. A random split would let future applications and hiring patterns inform predictions about the past. Vocabulary statistics and weights are fitted on training data only, and features reflect what was known at `applied_at`. With real data, a label counts for training only if it was decided before the cutoff.

The current synthetic data gives 503 training, 334 validation and 363 test rows. Its `shortlisted` label is drawn at random (30% positive), independent of skills. It can test the pipeline, but it cannot show that the ranking is good or be used to learn weights.

**Excluded from retrieval and scoring:** name, city and city stereotypes, gender, age, date of birth, photo, university name, and years of experience (an age proxy, and jobs currently state no minimum). The current `resume_text` contains name and city, so it must not be embedded. Embed only canonical skills for candidates, and title plus canonical skills for jobs.

Removing these fields does not prove fairness. Test that changing name or city leaves scores identical, and audit outcomes by group separately, since historical shortlisting may be biased.

**Fallback.** If the embedding model fails to load, or vector versions do not match, the service stays up:

- Stage 1 uses the skill index only and may return fewer than 100 jobs.
- Stage 2 drops the semantic component and rescales: `(required + preferred) / 85 × 100`. The example above becomes 70.6. The mandatory-skill cap still applies after rescaling.
- The response sets `retrieval_mode: "skills_only"`, `model_version: "skills-only-1.0.0"` and `semantic_similarity: null`.
- The health check reports `degraded` and raises an alert.

## Acceptance checks

- Stage 1 under 25 ms and Stage 2 under 125 ms (p95), load-tested with 50,000 candidates and 5,000 jobs.
- A candidate missing 50% or more of required skills never scores above 40, in both hybrid and fallback modes, even with cosine similarity of 1.
- Alias, score-sum, counterfactual fairness and fallback tests pass in CI.

"""Hybrid ranker: skill coverage, TF-IDF similarity and experience."""

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.matcher.taxonomy.normalizer import (
    LEFT_BOUNDARY,
    RIGHT_BOUNDARY,
    extract_skills,
    load_taxonomy,
)

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "ranking.json"


@dataclass(frozen=True)
class Job:
    text: str
    required_skills: list[str]
    preferred_skills: list[str]
    min_years: float = 0


@dataclass(frozen=True)
class MatchResult:
    score: float
    matched_required: list[str]
    missing_required: list[str]
    breakdown: dict[str, float]
    cap_applied: bool


def deterministic_only() -> bool:
    return os.getenv("MATCHER_MODE") == "deterministic_only"


class HybridMatcher:
    def __init__(self, corpus: list[str], config_path: Path = CONFIG_PATH):
        """Fit TF-IDF once on development text, never on the test set."""
        config = json.loads(config_path.read_text(encoding="utf-8"))
        self.weights: dict[str, float] = config["weights"]
        self.cap: dict[str, float] = config["cap"]
        if abs(sum(self.weights.values()) - 1) > 1e-9 or min(self.weights.values()) < 0:
            raise ValueError("Weights must be non-negative and sum to 1")
        self.vectorizer = TfidfVectorizer(sublinear_tf=True, ngram_range=(1, 2), stop_words="english").fit(corpus)

    def score(self, job: Job, resume_text: str, years: float = 0) -> MatchResult:
        required = set(job.required_skills)
        if not required:
            raise ValueError("A job needs at least one required skill")
        preferred = set(job.preferred_skills) - required
        found = set(extract_skills(resume_text)["canonical_skills"])
        # Skills unknown to the taxonomy fall back to a literal match.
        known = set(load_taxonomy().alias_to_skill.values())
        found |= {
            skill for skill in (required | preferred) - known
            if re.search(LEFT_BOUNDARY + re.escape(skill) + RIGHT_BOUNDARY, resume_text, re.I)
        }
        vectors = self.vectorizer.transform([job.text, resume_text])

        parts = {
            "mandatory": len(required & found) / len(required),
            "text": float(cosine_similarity(vectors[0], vectors[1])[0, 0]),
            "experience": min(max(years, 0) / job.min_years, 1.0) if job.min_years else 1.0,
        }
        if preferred:
            parts["preferred"] = len(preferred & found) / len(preferred)

        # Without preferred skills, the other weights are rescaled to 100.
        if deterministic_only():
            parts.pop("text")
        total = sum(self.weights[name] for name in parts)
        breakdown = {
            name: 100 * self.weights[name] * min(max(value, 0.0), 1.0) / total
            for name, value in parts.items()
        }
        raw = sum(breakdown.values())
        capped = (
            parts["mandatory"] < self.cap["min_mandatory_coverage"]
            and raw > self.cap["max_score"]
        )
        score = self.cap["max_score"] if capped else raw
        if not found:  # no recognised skill: experience alone earns nothing
            score, capped, breakdown = 0.0, False, dict.fromkeys(breakdown, 0.0)
        return MatchResult(
            score=round(min(max(score, 0.0), 100.0), 2),
            matched_required=sorted(required & found),
            missing_required=sorted(required - found),
            breakdown={name: round(value, 2) for name, value in breakdown.items()},
            cap_applied=capped,
        )

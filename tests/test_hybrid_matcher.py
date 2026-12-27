import pytest

from scripts.evaluate import ndcg_at_k, precision_at_k
from src.matcher.ranking.hybrid_matcher import HybridMatcher, Job

JOB = Job("Python FastAPI SQL Git Docker", ["fastapi", "git", "python", "sql"], ["docker"], 2)
MATCHER = HybridMatcher([JOB.text, "Java Spring Boot developer"])


def test_cap_reduces_a_high_raw_score():
    job = Job("Docker AWS Linux", ["fastapi", "git", "python"], ["aws", "docker", "linux"])
    result = MATCHER.score(job, "Python, Docker, AWS, Linux")
    assert sum(result.breakdown.values()) > 55
    assert result.cap_applied and result.score == 55.0


def test_half_coverage_is_not_capped():
    result = MATCHER.score(JOB, "Python, SQL, Docker", 5)
    assert not result.cap_applied and result.score > 55


@pytest.mark.parametrize(
    "resume", ["", "Java", JOB.text, "Python " * 500, "Python, FastAPI, SQL, Git, Docker"]
)
def test_score_and_components_are_bounded(resume):
    result = MATCHER.score(JOB, resume, 40)
    assert 0.0 <= result.score <= 100.0
    assert all(0.0 <= value <= 100.0 for value in result.breakdown.values())


def test_matched_and_missing_skills():
    result = MATCHER.score(JOB, "Python, SQL")
    assert result.matched_required == ["python", "sql"]
    assert result.missing_required == ["fastapi", "git"]


def test_deterministic():
    assert MATCHER.score(JOB, "Python, Git", 1) == MATCHER.score(JOB, "Python, Git", 1)


def test_job_without_required_skills_is_rejected():
    with pytest.raises(ValueError):
        MATCHER.score(Job("x y", [], []), "Python")


def test_metrics():
    assert precision_at_k([3, 2, 0, 0, 0]) == 0.4
    assert ndcg_at_k([3, 2, 1, 0]) == 1.0
    assert ndcg_at_k([0, 1, 2, 3]) < 1.0

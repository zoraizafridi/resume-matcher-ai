import pytest

from src.matcher.ranking.hybrid_matcher import Job

JOB = Job("Python developer", ["python", "sql"], [])


@pytest.mark.parametrize(
    "resume", ["", "     ", "\U0001F525\U0001F680", "\u0645\u06cc\u06ba"]
)
def test_resume_without_skills_scores_zero(matcher, resume):
    assert matcher.score(JOB, resume, 5).score == 0.0


def test_keyword_repetition_barely_changes_score(matcher):
    once = matcher.score(JOB, "Python").score
    assert matcher.score(JOB, "Python " * 500).score - once < 2.0

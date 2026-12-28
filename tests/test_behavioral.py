import pytest

from src.matcher.ranking.hybrid_matcher import Job

SKILLS = ["docker", "fastapi", "python", "sql"]
JOB = Job("Backend Engineer. Python FastAPI SQL Docker", SKILLS, ["redis"], 2)
BASE = "Skills: Python, FastAPI, SQL, Docker. Built REST API services."


def score(matcher, resume, job=JOB, years=2):
    return matcher.score(job, resume, years).score


@pytest.mark.parametrize("skill", ["Docker", "FastAPI", "Python", "SQL"])
def test_removing_a_required_skill_lowers_score(matcher, skill):
    removed = BASE.replace(f"{skill}, ", "").replace(f", {skill}.", ".")
    assert removed != BASE
    assert score(matcher, removed) < score(matcher, BASE)


@pytest.mark.parametrize("skill", ["Docker", "FastAPI", "Python", "SQL"])
def test_adding_a_required_skill_never_lowers_score(matcher, skill):
    assert score(matcher, f"Skills: Git, {skill}.") >= score(matcher, "Skills: Git.")


def test_capped_scores_can_tie(matcher):
    """Known limit: two capped candidates can share the cap despite different coverage."""
    job = Job("x", [f"skill{i}" for i in range(20)], [], 0)
    nine = ", ".join(f"skill{i}" for i in range(9))
    eight = ", ".join(f"skill{i}" for i in range(8))
    assert score(matcher, nine, job) >= score(matcher, eight, job)


@pytest.mark.parametrize(("name", "city"), [
    ("Ali Khan", "Lahore"), ("Ayesha Malik", "Karachi"),
    ("John Smith", "Quetta"), ("Fatima Noor", "Peshawar"),
])
def test_name_and_city_do_not_change_score(matcher, name, city):
    changed = f"{name}, {city}. {BASE}"
    assert score(matcher, changed) - score(matcher, BASE) == 0.0


@pytest.mark.parametrize("changed", [
    f"   {BASE}   ", BASE.replace(" ", "    "), BASE.replace(". ", ".\n\n"),
])
def test_extra_whitespace_does_not_change_score(matcher, changed):
    assert score(matcher, changed) - score(matcher, BASE) == 0.0

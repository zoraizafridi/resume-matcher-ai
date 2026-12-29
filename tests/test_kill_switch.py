from fastapi.testclient import TestClient

from src.matcher.api.main import app
from src.matcher.safety.guardrails import generate_feedback

PAYLOAD = {
    "candidate_resume": "Skills: Python, SQL.",
    "candidate_years_exp": 1.0,
    "job_title": "Backend Engineer",
    "required_skills": ["python", "sql", "docker"],
}


def test_deterministic_mode(monkeypatch):
    monkeypatch.setenv("MATCHER_MODE", "deterministic_only")
    with TestClient(app) as client:
        version = client.get("/healthz").json()["model_version"]
        body = client.post("/api/v1/match", json=PAYLOAD).json()
    assert version == body["model_version"] == "hybrid-v1.0-deterministic"
    assert body["missing_required"] == ["docker"]
    calls = []
    assert generate_feedback(["docker"], calls.append)[1] == "fallback"
    assert not calls

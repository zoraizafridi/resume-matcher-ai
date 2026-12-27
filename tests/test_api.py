import pytest
from fastapi.testclient import TestClient

from src.matcher.api import main

VALID = {
    "candidate_resume": "BSCS grad skilled in Python, SQL, FastAPI, Git and pytest.",
    "candidate_years_exp": 1.5,
    "job_title": "Junior AI Engineer",
    "required_skills": ["python", "fastapi", "sql", "docker"],
    "preferred_skills": ["pytest", "redis"],
}


@pytest.fixture(scope="module")
def client():
    with TestClient(main.app) as test_client:
        yield test_client


def test_health(client):
    assert client.get("/healthz").json() == {"status": "ok", "model_version": "hybrid-v1.0"}


def test_valid_match_and_missing_skill(client):
    response = client.post("/api/v1/match", json=VALID)
    body = response.json()
    assert response.status_code == 200
    assert body["matched_required"] == ["fastapi", "python", "sql"]
    assert body["missing_required"] == ["docker"]
    assert 0 <= body["score"] <= 100
    assert body["latency_ms"] >= 0 and body["request_id"].startswith("req_")


def test_skill_outside_taxonomy_can_match(client):
    payload = VALID | {"required_skills": ["pytest"], "preferred_skills": []}
    assert client.post("/api/v1/match", json=payload).json()["matched_required"] == ["pytest"]


def test_aliases_are_normalised(client):
    payload = VALID | {
        "candidate_resume": "Skills: Postgres, Go.",
        "required_skills": ["PostgreSQL", "go"],
    }
    assert client.post("/api/v1/match", json=payload).json()["missing_required"] == []


def test_model_is_loaded_once(monkeypatch):
    calls = []
    original = main.load_matcher
    monkeypatch.setattr(main, "load_matcher", lambda: calls.append(1) or original())
    with TestClient(main.app) as test_client:
        for _ in range(3):
            test_client.post("/api/v1/match", json=VALID)
    assert len(calls) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"candidate_resume": ""},
        {"candidate_resume": "a" * 51_201},
        {"candidate_resume": "é" * 30_000},
        {"candidate_years_exp": -1},
        {"candidate_years_exp": "1.5"},
        {"required_skills": []},
        {"required_skills": ["  "]},
        {"required_skills": "python"},
        {"required_skills": ["x"] * 101},
        {"required_skills": ["x"] * 60, "preferred_skills": ["y"] * 41},
        {"unexpected": True},
    ],
)
def test_invalid_payloads_return_422(client, change):
    assert client.post("/api/v1/match", json=VALID | change).status_code == 422


def test_missing_field_and_bad_json_return_422(client):
    assert client.post("/api/v1/match", json={}).status_code == 422
    headers = {"Content-Type": "application/json"}
    assert client.post("/api/v1/match", content="{bad", headers=headers).status_code == 422


def test_errors_do_not_echo_the_resume(client):
    payload = VALID | {"candidate_resume": "SECRET" * 10_000}
    assert "SECRET" not in client.post("/api/v1/match", json=payload).text

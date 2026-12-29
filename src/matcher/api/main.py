"""FastAPI service around the hybrid matcher."""

import json
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.matcher.api.schemas import HealthResponse, MatchRequest, MatchResponse
from src.matcher.ranking.hybrid_matcher import HybridMatcher, Job, deterministic_only
from src.matcher.safety.guardrails import sanitize
from src.matcher.taxonomy.normalizer import load_taxonomy

MODEL_VERSION = "hybrid-v1.0"
CORPUS_PATH = Path(__file__).resolve().parents[3] / "data" / "eval" / "golden_dev.jsonl"


def model_version() -> str:
    return f"{MODEL_VERSION}-deterministic" if deterministic_only() else MODEL_VERSION


def load_matcher() -> HybridMatcher:
    if deterministic_only():  # must start even if the corpus is broken
        return HybridMatcher(["unused"])
    lines = CORPUS_PATH.read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in lines]
    return HybridMatcher([r["resume_text"] for r in rows] + [r["job_text"] for r in rows])


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs once at startup: compile the taxonomy and fit TF-IDF.
    load_taxonomy()
    app.state.matcher = load_matcher()
    yield


app = FastAPI(title="Resume Matcher API", version=MODEL_VERSION, lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Do not echo the input back: it may hold a large resume with personal data.
    errors = [
        {"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]} for e in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


def canonical(skills: list[str]) -> list[str]:
    aliases = load_taxonomy().alias_to_skill
    keys = (" ".join(skill.lower().split()) for skill in skills)
    return sorted({aliases.get(key, key) for key in keys})


@app.get("/healthz", response_model=HealthResponse)
def healthz():
    return HealthResponse(status="ok", model_version=model_version())


@app.post("/api/v1/match", response_model=MatchResponse)
def match(body: MatchRequest, request: Request):
    started = time.perf_counter()
    required = canonical(body.required_skills)
    preferred = canonical(body.preferred_skills)
    job = Job(
        text=" ".join([body.job_title, *required, *preferred]),
        required_skills=required,
        preferred_skills=preferred,
        min_years=body.min_years_exp,
    )
    result = request.app.state.matcher.score(
        job, sanitize(body.candidate_resume).text, body.candidate_years_exp
    )
    return MatchResponse(
        score=result.score,
        matched_required=result.matched_required,
        missing_required=result.missing_required,
        model_version=model_version(),
        latency_ms=round((time.perf_counter() - started) * 1000, 2),
        request_id=f"req_{uuid.uuid4().hex[:12]}",
    )

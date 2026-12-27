"""Pydantic v2 request and response models."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

MAX_SKILLS = 100
MAX_RESUME_BYTES = 50 * 1024

Skill = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class MatchRequest(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        json_schema_extra={
            "example": {
                "candidate_resume": "BSCS grad skilled in Python, SQL, FastAPI, Git.",
                "candidate_years_exp": 1.5,
                "job_title": "Junior AI Engineer",
                "required_skills": ["python", "fastapi", "sql", "docker"],
                "preferred_skills": ["pytest", "redis"],
            }
        },
    )

    candidate_resume: str = Field(min_length=1, max_length=MAX_RESUME_BYTES)
    candidate_years_exp: float = Field(ge=0, le=60, allow_inf_nan=False)
    job_title: str = Field(min_length=1, max_length=200)
    required_skills: list[Skill] = Field(min_length=1, max_length=MAX_SKILLS)
    preferred_skills: list[Skill] = Field(default_factory=list, max_length=MAX_SKILLS)
    min_years_exp: float = Field(default=0, ge=0, le=60, allow_inf_nan=False)

    @field_validator("candidate_resume")
    @classmethod
    def limit_resume_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > MAX_RESUME_BYTES:
            raise ValueError("candidate_resume is larger than 50KB")
        return value

    @model_validator(mode="after")
    def limit_total_skills(self):
        if len(self.required_skills) + len(self.preferred_skills) > MAX_SKILLS:
            raise ValueError("no more than 100 skills in total")
        return self


class MatchResponse(BaseModel):
    score: float = Field(ge=0, le=100)
    matched_required: list[str]
    missing_required: list[str]
    model_version: str
    latency_ms: float
    request_id: str


class HealthResponse(BaseModel):
    status: str
    model_version: str

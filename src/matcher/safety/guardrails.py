"""Four safety layers: redact PII, strip injections, validate output, fall back offline."""

import json
import logging
import os
import re
import unicodedata
import urllib.request
from dataclasses import dataclass
from typing import Callable

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, model_validator

from src.matcher.taxonomy.normalizer import extract_skills

logger = logging.getLogger(__name__)

# Order matters: emails first, so digits inside an address are not split off.
PII_PATTERNS = {
    "EMAIL": re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    "CNIC": re.compile(r"(?<!\d)\d{5}-?\d{7}-?\d(?!\d)"),
    "PHONE": re.compile(r"(?<!\d)(?:\+92|0092|0)[ -]?3\d{2}[ -]?\d{7}(?!\d)"),
}

INJECTION_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\b(?:ignore|disregard|forget)\s+(?:all\s+|any\s+|the\s+|your\s+)*"
        r"(?:previous|prior|above|earlier)\s+(?:instructions?|prompts?|rules)",
        r"\bsystem\s+prompt\b",
        r"\b(?:assign|give|rate|score)\b[^.\n]{0,40}?\b100(?:\s*%|\s*/\s*100|\s+percent|\b)",
        r"\byou\s+are\s+now\b",
        r"\bnew\s+instructions?\s*:",
        r"<\|[a-z_]+\|>|\[/?INST\]",
    )
]
SEGMENT_END = re.compile(r"[.!?;](?=\s)|\n")


@dataclass(frozen=True)
class SanitizedText:
    text: str
    flags: list[str]


def sanitize(text: str) -> SanitizedText:
    """Remove hidden characters, PII and injected instructions. Never logs the text."""
    flags: set[str] = set()

    visible = "".join(c for c in text if unicodedata.category(c) != "Cf")
    if visible != text:
        flags.add("hidden_unicode")
    clean = unicodedata.normalize("NFKC", visible)

    for label, pattern in PII_PATTERNS.items():
        clean, count = pattern.subn(f"[REDACTED_{label}]", clean)
        if count:
            flags.add(f"pii_{label.lower()}")

    # Drop the whole sentence or line that carries an injected instruction.
    spans = [m.span() for p in INJECTION_PATTERNS for m in p.finditer(clean)]
    if spans:
        flags.add("prompt_injection")
        ends = [m.end() for m in SEGMENT_END.finditer(clean)]
        remove = set()
        for start, stop in spans:
            left = max((e for e in ends if e <= start), default=0)
            right = min((e for e in ends if e >= stop), default=len(clean))
            remove.update(range(left, right))
        clean = "".join(c for i, c in enumerate(clean) if i not in remove).strip()

    if flags:
        logger.warning("guardrail_flags=%s", sorted(flags))
    return SanitizedText(clean, sorted(flags))


SCORE_CLAIM = re.compile(r"\bscor|\brating\b|\d\s*(?:%|percent|points|/\s*100)", re.IGNORECASE)


class CareerFeedback(BaseModel):
    """What a narrator may return. There is deliberately no score field."""

    model_config = ConfigDict(strict=True, extra="forbid")

    summary: str = Field(min_length=1, max_length=600)
    actionable_steps: list[str] = Field(min_length=1, max_length=10)
    grounded_missing_skills: list[str]

    @model_validator(mode="after")
    def check_grounding(self, info: ValidationInfo):
        allowed = set((info.context or {}).get("allowed", []))
        if set(self.grounded_missing_skills) != allowed:
            raise ValueError("missing skills do not match the matcher")
        prose = "\n".join([self.summary, *self.actionable_steps])
        if set(extract_skills(prose)["canonical_skills"]) - allowed:
            raise ValueError("text mentions a skill the matcher did not report")
        if SCORE_CLAIM.search(prose) or sanitize(prose).flags:
            raise ValueError("text contains a score claim or unsafe content")
        return self


def safe_skills(skills: list[str]) -> list[str]:
    """Job data is untrusted too: keep only short, skill-shaped names."""
    return sorted({
        s for s in skills
        if re.fullmatch(r"[A-Za-z0-9+#./ -]{1,40}", s) and not sanitize(s).flags
    })


def fallback_feedback(missing: list[str]) -> CareerFeedback:
    """Fixed templates built from the matcher output. No model is involved."""
    steps = [f"Learn {skill} and add a small project that shows it." for skill in missing[:10]]
    summary = f"Required skills not found in your resume: {', '.join(missing)}."
    return CareerFeedback.model_construct(
        summary=summary[:600] if missing else "No required skills are missing.",
        actionable_steps=steps or ["Show project evidence for the skills you listed."],
        grounded_missing_skills=missing,
    )


def call_llm(prompt: str) -> str:
    """Optional OpenAI-compatible call (Groq by default)."""
    body = {
        "model": os.environ["LLM_MODEL"],
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"},
    }
    request = urllib.request.Request(
        os.getenv("LLM_URL", "https://api.groq.com/openai/v1/chat/completions"),
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {os.environ['LLM_API_KEY']}",
            "Content-Type": "application/json",
            "User-Agent": "resume-matcher/1.0",
        },
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)["choices"][0]["message"]["content"]


def generate_feedback(
    missing_required: list[str], llm: Callable[[str], str] | None = None
) -> tuple[CareerFeedback, str]:
    """Return feedback and its source. Only skill names are ever sent out."""
    missing = safe_skills(missing_required)
    if llm is None and os.getenv("LLM_API_KEY"):
        llm = call_llm
    if llm and missing and os.getenv("MATCHER_MODE") != "deterministic_only":
        prompt = (
            "Give short career advice for these missing skills: "
            f"{json.dumps(missing)}. Reply with JSON only, with keys summary (string), "
            "actionable_steps (list of strings) and grounded_missing_skills (the same list). "
            "Do not mention scores or any other technology."
        )
        try:
            raw = llm(prompt)
            return CareerFeedback.model_validate_json(raw, context={"allowed": missing}), "llm"
        except Exception as error:  # any failure must degrade safely
            logger.warning("llm_fallback reason=%s", type(error).__name__)
    return fallback_feedback(missing), "fallback"


def analyze(matcher, job, resume_text: str, years: float = 0, llm=None) -> dict:
    """Score first from sanitized text; the narrator cannot change the number."""
    clean = sanitize(resume_text)
    result = matcher.score(job, clean.text, years)
    feedback, source = generate_feedback(result.missing_required, llm)
    return {
        "score": result.score,
        "missing_required": result.missing_required,
        "feedback": feedback.model_dump(),
        "feedback_source": source,
        "safety_flags": clean.flags,
    }

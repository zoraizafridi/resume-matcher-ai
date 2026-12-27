"""Extract canonical skills from free text using a JSON taxonomy."""

import json
import re
import unicodedata
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[3] / "data"

# A trailing "." only blocks a match when more of the token follows it,
# so "Python." matches at the end of a sentence but "node.js" is never split.
LEFT_BOUNDARY = r"(?<![A-Za-z0-9_+#.])"
RIGHT_BOUNDARY = r"(?![A-Za-z0-9_+#]|\.[A-Za-z0-9_])"

# What may surround an ambiguous word such as "Go" or "R".
BEFORE_ITEM = re.compile(
    r"(?:^|[,;:|/(\[•\n]|\s[-–]|\b(?:and|or|in|with))[ \t]*$", re.IGNORECASE
)
AFTER_ITEM = re.compile(
    r"^[ \t]*(?:$|[,;|/)\]•\r\n]|\.(?:\s|$)|[-–]\s|(?:and|or)\b"
    r"|(?:programming|developer|language)\b)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ExtractionResult:
    canonical_skills: list[str]
    matched_aliases: list[str]


@dataclass(frozen=True)
class Taxonomy:
    alias_to_skill: dict[str, str]
    pattern: re.Pattern[str]
    exact_case: dict[str, str]
    list_context: dict[str, str]


@lru_cache(maxsize=1)
def load_taxonomy() -> Taxonomy:
    """Read the JSON files once and compile a single pattern."""
    skills: dict[str, list[str]] = json.loads(
        (DATA_DIR / "taxonomy.json").read_text(encoding="utf-8")
    )
    rules: dict[str, list[str]] = json.loads(
        (DATA_DIR / "ambiguous_aliases.json").read_text(encoding="utf-8")
    )

    alias_to_skill: dict[str, str] = {}
    for skill, aliases in skills.items():
        for alias in aliases:
            key = alias.lower()
            if alias_to_skill.setdefault(key, skill) != skill:
                raise ValueError(f"Alias {alias!r} maps to two skills")

    # Longest first, so "React Native" wins over "React".
    alternatives = "|".join(
        r"\s+".join(map(re.escape, alias.split()))
        for alias in sorted(alias_to_skill, key=len, reverse=True)
    )
    return Taxonomy(
        alias_to_skill=alias_to_skill,
        pattern=re.compile(
            f"{LEFT_BOUNDARY}(?:{alternatives}){RIGHT_BOUNDARY}", re.IGNORECASE
        ),
        exact_case={word.lower(): word for word in rules["exact_case"]},
        list_context={word.lower(): word for word in rules["list_context"]},
    )


def _is_skill_mention(match: re.Match[str], taxonomy: Taxonomy) -> bool:
    raw = match.group()
    key = raw.lower()
    if key in taxonomy.exact_case:
        return raw == taxonomy.exact_case[key]
    if key in taxonomy.list_context:
        text = match.string
        return (
            raw == taxonomy.list_context[key]
            and BEFORE_ITEM.search(text[: match.start()]) is not None
            and AFTER_ITEM.search(text[match.end() :]) is not None
        )
    return True


def extract_skills(text: str) -> dict[str, list[str]]:
    """Return sorted, unique canonical skills and the raw text that matched."""
    taxonomy = load_taxonomy()
    normalized = unicodedata.normalize("NFKC", text)

    skills: set[str] = set()
    aliases: set[str] = set()
    for match in taxonomy.pattern.finditer(normalized):
        if _is_skill_mention(match, taxonomy):
            raw = match.group()
            key = " ".join(raw.lower().split())
            skills.add(taxonomy.alias_to_skill[key])
            aliases.add(raw)

    return asdict(ExtractionResult(sorted(skills), sorted(aliases)))

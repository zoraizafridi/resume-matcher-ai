import json

import pytest

from src.matcher.data_gen import SKILLS
from src.matcher.taxonomy.normalizer import DATA_DIR, extract_skills


def skills(text):
    return extract_skills(text)["canonical_skills"]


def test_taxonomy_size():
    data = json.loads((DATA_DIR / "taxonomy.json").read_text(encoding="utf-8"))
    assert len(data) >= 60
    assert sum(map(len, data.values())) >= 80


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("C++, C#, .NET", ["cpp", "csharp", "dotnet"]),
        ("Node.js and Vue.js", ["nodejs", "vue"]),
        ("NodeJS, Vue 3, C++, sklearn", ["cpp", "nodejs", "scikit-learn", "vue"]),
        ("I write Python.", ["python"]),
        ("(Docker/Kubernetes)", ["docker", "kubernetes"]),
        ("Skills: Go, R, C", ["c", "go", "r"]),
        ("Experienced in Go and Python", ["go", "python"]),
        ("golang services", ["go"]),
        ("React Native", ["react-native"]),
        ("Machine\nLearning", ["machine-learning"]),
    ],
)
def test_matches(text, expected):
    assert skills(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "Google Sheets & good leadership",
        "Django-free: Gopher, Mongolia, ago",
        "Ready to go above and beyond",
        "Go above and beyond for clients",
        "R&D department",
        "C-level stakeholders",
        "I excel at communication",
        "Added 5 ml and paid the ai tax",
        "Call main.py today",
        "Javanese, Scalability, Gitarist",
    ],
)
def test_false_positives(text):
    result = skills(text)
    assert not {"go", "r", "c", "excel", "machine-learning",
                "artificial-intelligence", "python", "java", "scala", "git"} & set(result)


def test_react_does_not_imply_r():
    assert skills("React") == ["react"]


def test_duplicates_are_removed():
    result = extract_skills("Python, python3, PYTHON, Python")
    assert result["canonical_skills"] == ["python"]
    assert result["matched_aliases"] == ["PYTHON", "Python", "python3"]


@pytest.mark.parametrize("text", ["", "   \n\t", "No relevant skills here."])
def test_empty_results(text):
    assert extract_skills(text) == {"canonical_skills": [], "matched_aliases": []}


@pytest.mark.parametrize("raw", SKILLS)
def test_every_dataset_skill_is_recognised(raw):
    assert len(skills(f"Skills: {raw}.")) == 1

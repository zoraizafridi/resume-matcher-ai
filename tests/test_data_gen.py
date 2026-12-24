from pathlib import Path
from src.matcher.data_gen import generate_dataset
def test_reproducibility(tmp_path):
    dir1 = tmp_path / "run1"
    dir2 = tmp_path / "run2"
    generate_dataset(dir1, seed=42)
    generate_dataset(dir2, seed=42)
    files = [
        "candidates.jsonl",
        "jobs.jsonl",
        "outcomes.jsonl"
    ]
    for filename in files:
        content1 = (dir1 / filename).read_bytes()
        content2 = (dir2 / filename).read_bytes()
        assert content1 == content2
def test_dataset_counts(tmp_path):
    candidates, jobs, outcomes = generate_dataset(
        tmp_path / "data", seed=42
    )
    assert len(candidates) == 300
    assert len(jobs) == 60
    assert len(outcomes) == 1200
def test_outcome_dates_span_six_months(tmp_path):
    _, _, outcomes = generate_dataset(
        tmp_path / "data", seed=42
    )
    dates = [item["applied_at"] for item in outcomes]
    assert min(dates) == "2025-01-01"
    assert max(dates) == "2025-06-30"
def test_shortlisted_values_are_binary(tmp_path):
    _, _, outcomes = generate_dataset(
        tmp_path / "data", seed=42
    )

    assert all(
        item["shortlisted"] in (0, 1)
        for item in outcomes
    )

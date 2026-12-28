import hashlib
from collections import defaultdict

import pytest

from scripts.evaluate import ndcg_at_k, precision_at_k, to_job
from tests.conftest import EVAL_DIR, load_rows

GATE_SET = "golden_v1.1_test.jsonl"


@pytest.fixture(scope="module")
def ranked_labels(matcher):
    jobs = defaultdict(list)
    for row in load_rows(GATE_SET):
        score = matcher.score(to_job(row), row["resume_text"], row["years"]).score
        jobs[row["job_id"]].append((-score, row["candidate_id"], row["label"]))
    return [[label for _, _, label in sorted(rows)] for rows in jobs.values()]


def mean(values):
    values = list(values)
    return sum(values) / len(values)


@pytest.mark.parametrize("name", ["golden_test", "golden_v1.1_test"])
def test_benchmark_is_unchanged(name):
    expected = (EVAL_DIR / f"{name}.sha256").read_text().split()[0]
    assert hashlib.sha256((EVAL_DIR / f"{name}.jsonl").read_bytes()).hexdigest() == expected


def test_ndcg_at_10_gate(ranked_labels):
    assert mean(ndcg_at_k(labels, 10) for labels in ranked_labels) >= 0.80


def test_precision_at_5_gate(ranked_labels):
    assert mean(precision_at_k(labels, 5) for labels in ranked_labels) >= 0.75

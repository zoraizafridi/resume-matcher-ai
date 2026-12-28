import json
from pathlib import Path

import pytest

from src.matcher.api.main import load_matcher

EVAL_DIR = Path(__file__).resolve().parents[1] / "data" / "eval"


def load_rows(name):
    lines = (EVAL_DIR / name).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


@pytest.fixture(scope="session")
def matcher():
    return load_matcher()

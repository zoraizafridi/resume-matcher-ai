"""Compare keyword overlap with the hybrid matcher on the golden test set."""

import hashlib
import json
import math
import re
from collections import defaultdict
from pathlib import Path

from src.matcher.ranking.hybrid_matcher import HybridMatcher, Job
from src.matcher.taxonomy.normalizer import extract_skills

EVAL_DIR = Path(__file__).resolve().parents[1] / "data" / "eval"


def load(name):
    lines = (EVAL_DIR / name).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def precision_at_k(labels, k=5):
    return sum(label >= 2 for label in labels[:k]) / k


def ndcg_at_k(labels, k=10):
    def dcg(values):
        return sum((2**v - 1) / math.log2(i + 2) for i, v in enumerate(values[:k]))

    ideal = dcg(sorted(labels, reverse=True))
    return dcg(labels) / ideal if ideal else 0.0


def keyword_overlap(job_text, resume_text):
    job = set(re.findall(r"[a-z0-9+#.]+", job_text.lower()))
    resume = set(re.findall(r"[a-z0-9+#.]+", resume_text.lower()))
    return len(job & resume) / len(job) if job else 0.0


def to_job(row):
    def canon(skills):
        return extract_skills(", ".join(skills))["canonical_skills"]

    return Job(row["job_text"], canon(row["required"]), canon(row["preferred"]), row["min_years"])


def main():
    expected = (EVAL_DIR / "golden_test.sha256").read_text().split()[0]
    actual = hashlib.sha256((EVAL_DIR / "golden_test.jsonl").read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit("golden_test.jsonl does not match its SHA-256")

    dev = load("golden_dev.jsonl")
    matcher = HybridMatcher([r["resume_text"] for r in dev] + [r["job_text"] for r in dev])
    jobs = defaultdict(list)
    for row in load("golden_test.jsonl"):
        jobs[row["job_id"]].append(row)

    rankers = {
        "Keyword baseline": lambda r: keyword_overlap(r["job_text"], r["resume_text"]),
        "Hybrid matcher": lambda r: matcher.score(to_job(r), r["resume_text"], r["years"]).score,
    }
    print(f"SHA-256: {actual}\nJobs: {len(jobs)}\n")
    print("| Ranker | Precision@5 | NDCG@10 | Hard negatives in top 5 |")
    print("| --- | --- | --- | --- |")
    for name, ranker in rankers.items():
        p, n, bad = [], [], 0
        for rows in jobs.values():
            ranked = sorted(rows, key=lambda r: (-ranker(r), r["candidate_id"]))
            labels = [r["label"] for r in ranked]
            p.append(precision_at_k(labels))
            n.append(ndcg_at_k(labels))
            bad += sum(r["tag"] == "hard_negative" for r in ranked[:5])
        print(f"| {name} | {sum(p) / len(p):.3f} | {sum(n) / len(n):.3f} | {bad} of {5 * len(jobs)} |")


if __name__ == "__main__":
    main()

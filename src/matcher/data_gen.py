import json
import random
from datetime import date, timedelta
from pathlib import Path
CITIES = [
    "Karachi", "Lahore", "Islamabad", "Rawalpindi",
    "Peshawar", "Quetta", "Faisalabad", "Multan"]
SKILLS = [
    "Python", "python ", "PYTHON",
    "Java", "JavaScript", "Node.js", "NodeJS",
    "React", "react ", "SQL", "PostgreSQL",
    "Docker", "Git", "FastAPI", "Flask",
    "Machine Learning", "TensorFlow", "PyTorch",
    "AWS", "Linux", "HTML", "CSS"]
SKILL_POOLS = {
    "Software Engineer": ["Python", "Java", "Git", "SQL", "Docker"],
    "Backend Developer": ["Python", "Node.js", "FastAPI", "PostgreSQL", "Docker"],
    "Frontend Developer": ["JavaScript", "React", "HTML", "CSS"],
    "ML Engineer": ["Python", "Machine Learning", "TensorFlow", "PyTorch", "SQL"],
    "DevOps Engineer": ["Docker", "AWS", "Linux", "Git", "Python"],
    "Data Analyst": ["Python", "SQL", "PostgreSQL", "Machine Learning"],}
TITLES = list(SKILL_POOLS.keys())
START_DATE = date(2025, 1, 1)
END_DATE = date(2025, 6, 30)
def random_date(rng, start, end):
    "Generate a reproducible random date between two dates."
    days = (end - start).days
    return start + timedelta(days=rng.randint(0, days))
def generate_candidates(rng, count=300):
    candidates = []
    for i in range(count):
        if rng.random() < 0.25:
            years_exp = 0
        else:
            years_exp = rng.randint(1, 12)
        skill_count = rng.choices(
            [0, 1, 2, 3, 4, 5, 6],
            weights=[5, 10, 15, 20, 20, 20, 10]
        )[0]
        raw_skills = rng.sample(SKILLS, k=min(skill_count, len(SKILLS)))
        name = f"Candidate {i + 1}"
        city = rng.choice(CITIES)
        resume_text = (
            f"{name} is based in {city}. "
            f"Has {years_exp} years of experience. "
            f"Skills: {', '.join(raw_skills) if raw_skills else 'Not specified'}."
        )
        candidates.append({
            "candidate_id": f"CAND-{i + 1:04d}",
            "city": city,
            "years_exp": years_exp,
            "raw_skills": raw_skills,
            "resume_text": resume_text
        })
    return candidates
def generate_jobs(rng, count=60):
    jobs = []
    for i in range(count):
        title = rng.choice(TITLES)
        available_skills = SKILL_POOLS[title]
        required_count = rng.randint(2, min(4, len(available_skills)))
        required_skills = rng.sample(
            available_skills, k=required_count
        )
        remaining_skills = [
            skill for skill in available_skills
            if skill not in required_skills
        ]
        preferred_count = rng.randint(
            0, min(2, len(remaining_skills))
        )
        preferred_skills = rng.sample(
            remaining_skills, k=preferred_count
        )
        if i < 2:
            created_at = START_DATE
        else:
            created_at = random_date(
                rng, START_DATE, date(2025, 4, 30)
            )
        jobs.append({
            "job_id": f"JOB-{i + 1:03d}",
            "title": title,
            "required_skills": required_skills,
            "preferred_skills": preferred_skills,
            "created_at": created_at.isoformat()
        })
    return jobs
def generate_outcomes(rng, jobs, count=1200):
    outcomes = []
    combinations = [
        (candidate_id, job["job_id"], job)
        for candidate_id in range(1, 301)
        for job in jobs
    ]
    selected = rng.sample(combinations, count)
    first_valid = next(i for i, (_, _, job) in enumerate(selected)
    if job["created_at"] == START_DATE.isoformat())
    selected[0],selected[first_valid]=(selected[first_valid], selected[0])
    for i, (candidate_number, job_id, job) in enumerate(selected):
        job_date = date.fromisoformat(job["created_at"])
        if i == 0:
            applied_date = START_DATE
        elif i == count - 1:
            applied_date = END_DATE
        else:
            applied_date = random_date(
                rng, job_date, END_DATE
            )
        shortlisted = rng.choices(
            [0, 1], weights=[70, 30]
        )[0]
        outcomes.append({
            "candidate_id": f"CAND-{candidate_number:04d}",
            "job_id": job_id,
            "applied_at": applied_date.isoformat(),
            "shortlisted": shortlisted
        })
    return outcomes
def save_jsonl(records, filepath):
    "Save records in deterministic JSON Lines format."
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with filepath.open("w", encoding="utf-8", newline="\n") as file:
        for record in records:
            line = json.dumps(
                record,
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":")
            )
            file.write(line + "\n")
def generate_dataset(output_dir="data/synthetic", seed=42):
    "Generate all synthetic datasets using a fixed seed."
    rng = random.Random(seed)
    candidates = generate_candidates(rng, 300)
    jobs = generate_jobs(rng, 60)
    outcomes = generate_outcomes(rng, jobs, 1200)
    output_dir = Path(output_dir)
    save_jsonl(candidates, output_dir / "candidates.jsonl")
    save_jsonl(jobs, output_dir / "jobs.jsonl")
    save_jsonl(outcomes, output_dir / "outcomes.jsonl")
    print("Synthetic dataset generated successfully!")
    print(f"Candidates: {len(candidates)}")
    print(f"Jobs: {len(jobs)}")
    print(f"Application outcomes: {len(outcomes)}")
    print(f"Output directory: {output_dir}")
    return candidates, jobs, outcomes
if __name__ == "__main__":
    generate_dataset()
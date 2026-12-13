from __future__ import annotations

from src.models import JobRecord


PROFILE = {
    "name": "Test Candidate",
    "email": "test@example.com",
    "location": "Ghaziabad",
    "education": {"graduation_year": 2028, "end_date": "2028-09"},
    "_skills_flat": ["python", "sql"],
    "_skill_terms": [("python", ["python"]), ("sql", ["sql"])],
    "preferences": {"target_roles": ["python developer"], "locations": ["Noida"]},
}


def make_job(**overrides) -> JobRecord:
    data = dict(
        id="job-1",
        canonical_key="acme|python developer intern|noida",
        title="Python Developer Intern",
        company="Acme",
        location="Noida",
        city="Noida",
        work_mode="onsite",
        employment_type="internship",
        description="Python and SQL internship. PPO available. Graduating batch 2028 welcome.",
        skills=["Python", "SQL"],
        stipend="10000",
        url="https://example.com/job/1",
        apply_url="https://example.com/job/1",
        source="internshala",
        sources=["internshala"],
        source_urls=["https://example.com/job/1"],
        posted_at="2026-12-12",
        ppo="",
        is_paid=True,
        status="active",
        verification_status="source_live",
        first_seen_at="2026-12-12T10:00:00+00:00",
        last_seen_at="2026-12-13T10:00:00+00:00",
    )
    data.update(overrides)
    return JobRecord(**data)


def job_to_row(job: JobRecord) -> dict:
    return {
        "id": job.id,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "city": job.city,
        "work_mode": job.work_mode,
        "employment_type": job.employment_type,
        "description": job.description,
        "skills": job.skills,
        "stipend": job.stipend,
        "salary": job.salary,
        "duration": job.duration,
        "url": job.url,
        "apply_url": job.apply_url,
        "source": job.source,
        "sources": job.sources,
        "posted_at": job.posted_at,
        "ppo": job.ppo,
        "ppo_details": job.ppo_details,
        "is_paid": job.is_paid,
        "status": job.status,
        "match_score": job.match_score,
        "match_reasons": job.match_reasons,
        "first_seen_at": job.first_seen_at,
        "last_seen_at": job.last_seen_at,
    }

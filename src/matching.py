from __future__ import annotations

from .config import MATCH_WEIGHTS, NCR_CITIES, SOURCE_TRUST, TARGET_ROLE_WEIGHTS
from .models import JobRecord
from .utils import clamp, contains_any, days_since, has_term, normalize_token, parse_experience_min_years


def score_job(job: JobRecord, profile: dict) -> JobRecord:
    text = f"{job.title} {' '.join(job.skills)} {job.description}"
    overlap = _skill_overlap(text, profile)
    reasons: list[str] = []

    skill_ratio = min(1.0, len(overlap) / 6)
    skill_score = MATCH_WEIGHTS["skills"] * skill_ratio
    if overlap:
        reasons.append(f"Resume skill overlap: {', '.join(overlap[:5])}")

    role_score, role_label = _role_score(job.title)
    if role_label:
        reasons.append(f"Role fit: {role_label}")

    location_score = _location_score(job)
    if job.city in NCR_CITIES:
        reasons.append(f"NCR location: {job.city}")
    elif job.work_mode == "remote":
        reasons.append("Remote role")

    eligibility_score = _eligibility_score(job)
    if job.employment_type == "internship":
        reasons.append("Internship / trainee level")
    elif eligibility_score >= 7:
        reasons.append("Entry-level experience signal")

    employment_score = 0.0
    if job.ppo in {"confirmed", "mentioned"}:
        employment_score += 4 if job.ppo == "mentioned" else 5
        reasons.append("PPO mentioned (not guaranteed)" if job.ppo == "mentioned" else "Confirmed PPO stated")
    if job.is_paid is True:
        employment_score += 1
        reasons.append("Paid role")
    elif job.is_paid is None:
        reasons.append("Compensation not disclosed")
    employment_score = min(employment_score, MATCH_WEIGHTS["employment"])

    days = days_since(job.posted_at)
    if days is None:
        recency_score = 1.0
    elif days <= 7:
        recency_score = 5.0
        reasons.append(f"Posted {days} day{'s' if days != 1 else ''} ago" if days else "Posted today")
    elif days <= 30:
        recency_score = 4.0
        reasons.append(f"Posted {days} days ago")
    elif days <= 90:
        recency_score = 2.0
    else:
        recency_score = 0.0

    trust_score = float(SOURCE_TRUST.get(job.source, 1))
    if trust_score >= 4:
        reasons.append("Official / verified source feed")
    elif trust_score >= 3:
        reasons.append("Community job board")

    total = skill_score + role_score + location_score + eligibility_score + employment_score + recency_score + trust_score
    job.match_score = clamp(total)
    job.match_reasons = _unique(reasons)[:7]
    return job


def score_jobs(jobs: list[JobRecord], profile: dict) -> list[JobRecord]:
    for job in jobs:
        score_job(job, profile)
    jobs.sort(key=lambda item: (item.match_score, item.posted_at or ""), reverse=True)
    return jobs


def _skill_overlap(text: str, profile: dict) -> list[str]:
    found: list[str] = []
    for display, aliases in profile.get("_skill_terms", []):
        if any(has_term(text, alias) for alias in aliases):
            found.append(display)
    return found


def _role_score(title: str) -> tuple[float, str]:
    normalized = normalize_token(title)
    best_weight = 0.0
    best_label = ""
    for role, weight in TARGET_ROLE_WEIGHTS.items():
        if has_term(normalized, role):
            if weight > best_weight:
                best_weight = float(weight)
                best_label = role
    if not best_label:
        if contains_any(normalized, ["developer", "engineer", "programmer"]):
            best_weight = 12.0
            best_label = "software role"
    return best_weight, best_label


def _location_score(job: JobRecord) -> float:
    if job.city in NCR_CITIES:
        return float(MATCH_WEIGHTS["location"])
    if job.work_mode == "remote":
        return 10.0
    if contains_any(job.location, NCR_CITIES):
        return float(MATCH_WEIGHTS["location"])
    return 4.0


def _eligibility_score(job: JobRecord) -> float:
    if job.employment_type in {"internship", "apprenticeship"}:
        return 10.0
    if job.employment_type == "trainee":
        return 10.0
    if contains_any(job.title, ["fresher", "entry level", "junior", "graduate", "trainee", "associate"]):
        return 9.0
    experience_min = parse_experience_min_years(f"{job.experience} {job.description}")
    if job.employment_type == "full_time" and experience_min is not None and experience_min <= 2:
        return 7.0
    return 4.0


def _unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result

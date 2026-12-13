from __future__ import annotations

from .config import (
    CANDIDATE_GRAD_YEAR,
    MATCH_TIERS,
    MATCH_WEIGHTS,
    MAX_EXPERIENCE_YEARS,
    NCR_CITIES,
    SOURCE_TRUST,
    TARGET_ROLE_WEIGHTS,
)
from .models import JobRecord
from .utils import (
    candidate_graduation_year,
    clamp,
    clean_text,
    contains_any,
    days_since,
    has_term,
    normalize_token,
    parse_experience_min_years,
    years_mentioned,
)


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
    if job.employment_type in {"internship", "apprenticeship"}:
        reasons.append("Internship / trainee level")
    elif eligibility_score >= 7:
        reasons.append("Entry-level experience signal")

    grad_bonus, grad_penalty, grad_reason = _grad_year_signal(job, profile)
    if grad_reason:
        reasons.append(grad_reason)

    experience_min = parse_experience_min_years(f"{job.experience} {job.description}")
    experience_penalty = 0.0
    if experience_min is not None and experience_min > MAX_EXPERIENCE_YEARS:
        experience_penalty = min(10.0, 2.0 * (experience_min - MAX_EXPERIENCE_YEARS))
        reasons.append(f"Experience gap: asks ~{experience_min}+ yrs")

    employment_score = 0.0
    if job.ppo == "confirmed":
        employment_score += 5
        reasons.append("Confirmed PPO stated")
    elif job.ppo == "conversion":
        employment_score += 4
        reasons.append("Full-time conversion mentioned")
    elif job.ppo == "mentioned":
        employment_score += 3
        reasons.append("PPO mentioned (not guaranteed)")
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

    for gap in _skill_gaps(job, profile)[:2]:
        reasons.append(f"Skill gap (learnable): {gap}")

    total = (
        skill_score
        + role_score
        + location_score
        + eligibility_score
        + employment_score
        + recency_score
        + trust_score
        + grad_bonus
        - grad_penalty
        - experience_penalty
    )
    job.match_score = clamp(total)
    job.match_reasons = _unique(reasons)[:9]
    return job


def match_tier(score: int) -> str:
    for threshold, label in MATCH_TIERS:
        if score >= threshold:
            return label
    return MATCH_TIERS[-1][1]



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
    if contains_any(job.title, ["fresher", "entry level", "junior", "graduate", "trainee", "associate"]):
        return 9.0
    experience_min = parse_experience_min_years(f"{job.experience} {job.description}")
    if job.employment_type == "full_time" and experience_min is not None and experience_min <= MAX_EXPERIENCE_YEARS:
        return 7.0
    return 4.0


_GRAD_PHRASES = (
    "batch",
    "pass out",
    "passout",
    "passing out",
    "graduat",
    "final year",
    "pre final",
    "pre-final",
)


def _grad_year_signal(job: JobRecord, profile: dict) -> tuple[float, float, str]:
    """Return (bonus, penalty, reason) for graduation-batch eligibility."""
    normalized = normalize_token(f"{job.title} {job.description}")
    if not any(phrase in normalized for phrase in _GRAD_PHRASES):
        return 0.0, 0.0, ""
    candidate_year = candidate_graduation_year(profile) or CANDIDATE_GRAD_YEAR
    years = {
        year
        for year in years_mentioned(normalized)
        if candidate_year - 4 <= year <= candidate_year + 2
    }
    if not years:
        return 0.0, 0.0, ""
    if candidate_year in years:
        return 2.0, 0.0, f"Batch-year window includes {candidate_year}"
    listing = ", ".join(str(year) for year in sorted(years))
    return 0.0, 6.0, f"Batch-year mismatch (listing targets {listing})"


def _skill_gaps(job: JobRecord, profile: dict) -> list[str]:
    aliases = [alias for _, terms in profile.get("_skill_terms", []) for alias in terms]
    if not aliases:
        aliases = [normalize_token(skill) for skill in profile.get("_skills_flat", [])]
    gaps: list[str] = []
    for skill in job.skills:
        normalized = normalize_token(skill)
        if len(normalized) < 2:
            continue
        if any(normalized == alias or alias in normalized or normalized in alias for alias in aliases):
            continue
        gaps.append(clean_text(skill))
    return _unique(gaps)


def _unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result

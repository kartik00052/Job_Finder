from __future__ import annotations

import logging
import re

from .config import (
    ENTRY_TERMS,
    INELIGIBLE_TITLE_TERMS,
    NON_TECH_COMPANY_TERMS,
    NON_TECH_TITLE_TERMS,
    SENIOR_TERMS,
    TECH_TITLE_TERMS,
)
from .models import JobRecord, RawJob
from .utils import (
    canonical_key,
    clean_text,
    contains_any,
    dedupe_skills,
    detect_ppo,
    detect_work_mode,
    extract_city,
    has_term,
    infer_paid,
    is_expired,
    is_india_eligible,
    is_ncr,
    is_remote,
    is_unpaid,
    normalize_token,
    now_iso,
    parse_experience_min_years,
    sha1_text,
    stable_id,
    truncate,
)

logger = logging.getLogger(__name__)

INDIA_PLATFORM_SOURCES = {
    "internshala",
    "interndoor",
    "unstop",
    "hasjob",
    "community",
    "community_sarthz",
    "community_fresherflow",
    "community_tivrin",
}

FULL_TIME_LEVEL_TERMS = [
    "engineer i",
    "engineer 1",
    "sde i",
    "sde 1",
    "developer i",
    "developer 1",
    "software engineer i",
    "software engineer 1",
    "associate software",
    "graduate engineer",
    "graduate trainee",
    "management trainee",
    "junior",
    "entry level",
    "new grad",
    "fresher",
]

INTERNSHIP_TYPES = {"internship", "intern", "apprenticeship", "apprentice", "trainee"}


def normalize_job(raw: RawJob, profile: dict) -> JobRecord | None:
    record, _ = normalize_job_ex(raw, profile)
    return record


def normalize_job_ex(raw: RawJob, profile: dict) -> tuple[JobRecord | None, str]:
    """Normalize one raw job.

    Returns (record, rejection_reason). On success the reason is "".
    Rejection reasons are short, stable codes used for pipeline reconciliation.
    """
    title = clean_text(raw.title)
    company = clean_text(raw.company)
    url = clean_text(raw.url)
    if not title or not company or not url:
        return None, "missing_required_fields"
    if not url.startswith(("http://", "https://")):
        return None, "invalid_url"
    if clean_text(raw.status).lower() in {"closed", "expired", "inactive", "removed"}:
        return None, "source_closed"
    if contains_any(title, NON_TECH_TITLE_TERMS) or contains_any(title, SENIOR_TERMS):
        return None, "non_tech_or_senior_title"
    if contains_any(title, INELIGIBLE_TITLE_TERMS) or contains_any(company, NON_TECH_COMPANY_TERMS):
        return None, "ineligible_level"

    employment_type = normalize_employment_type(raw.employment_type, title)
    if employment_type == "full_time" and not _entry_relevant(title, raw.description, employment_type):
        return None, "not_entry_level"

    description = truncate(raw.description, 8000)
    location = clean_text(raw.location)
    work_mode = detect_work_mode(f"{raw.work_mode} {location} {title}")

    if not _location_relevant(raw.source, location, work_mode, description):
        return None, "location_not_relevant"

    if not _tech_relevant(title, raw.skills, description, profile):
        return None, "no_tech_relevance"

    experience_min = parse_experience_min_years(f"{raw.experience} {description}")
    if experience_min is not None and experience_min > 2:
        return None, "experience_too_high"

    if is_unpaid(f"{raw.stipend} {raw.salary} {description}"):
        return None, "unpaid"
    is_paid = infer_paid(raw.stipend, raw.salary, employment_type, raw.is_paid)
    if is_paid is False:
        return None, "unpaid"

    if raw.deadline and is_expired(raw.deadline):
        return None, "deadline_expired"

    skills = _extract_skills(f"{title} {' '.join(raw.skills)} {description}", profile)
    skills = dedupe_skills(list(raw.skills) + skills)

    ppo = raw.ppo
    ppo_details = clean_text(raw.ppo_details)
    if not ppo:
        ppo, detected_details = detect_ppo(f"{description} {ppo_details}")
        ppo_details = ppo_details or detected_details

    city = extract_city(location)
    if work_mode == "remote" and not city:
        city = "Remote"

    key = canonical_key(company, title, location)
    job_id = stable_id(key)
    description_hash = sha1_text(f"{title}|{company}|{location}|{description}|{url}")

    record = JobRecord(
        id=job_id,
        canonical_key=key,
        title=title,
        company=company,
        location=location,
        city=city,
        work_mode=work_mode or "unknown",
        employment_type=employment_type,
        description=description,
        skills=skills,
        stipend=clean_text(raw.stipend),
        salary=clean_text(raw.salary),
        duration=clean_text(raw.duration),
        url=url,
        apply_url=clean_text(raw.apply_url) or url,
        source=raw.source,
        sources=[raw.source],
        source_urls=[raw.source_url or url],
        posted_at=raw.posted_at,
        deadline=raw.deadline,
        ppo=ppo,
        ppo_details=ppo_details,
        is_paid=is_paid,
        experience=clean_text(raw.experience),
        category=clean_text(raw.category),
        status="active",
        verification_status="source_live",
        verification_note="Present in a live source feed at retrieval time.",
        first_seen_at=now_iso(),
        last_seen_at=now_iso(),
        content_hash=description_hash,
        match_score=0,
        match_reasons=[],
        raw_json=raw.raw,
    )
    return record, ""



def normalize_employment_type(value: str, title: str) -> str:
    lowered = normalize_token(value)
    if any(term in lowered for term in ("intern", "apprentice", "trainee")):
        return "internship"
    if "part time" in lowered or "part-time" in lowered or "contract" in lowered or "freelance" in lowered:
        return "part_time"
    if "full" in lowered or "permanent" in lowered:
        return "full_time"
    if contains_any(title, ["intern", "internship"]):
        return "internship"
    if contains_any(title, ["trainee", "apprentice"]):
        return "apprenticeship"
    return "full_time"


def _location_relevant(source: str, location: str, work_mode: str, description: str) -> bool:
    if is_ncr(location):
        return True
    remote_signal = work_mode == "remote" or is_remote(location)
    if not remote_signal:
        return False
    if source in INDIA_PLATFORM_SOURCES:
        if source == "community_fresherflow":
            return is_india_eligible(location) or is_india_eligible(description)
        return True
    if source == "ats":
        return is_india_eligible(location) or is_india_eligible(description)
    return is_india_eligible(location) or is_india_eligible(description)


def _entry_relevant(title: str, description: str, employment_type: str) -> bool:
    if employment_type in INTERNSHIP_TYPES:
        return True
    text = f"{title} {description}"
    if contains_any(title, ENTRY_TERMS) or contains_any(title, FULL_TIME_LEVEL_TERMS):
        return True
    if contains_any(
        description,
        [
            "fresher",
            "0-2 years",
            "0–2",
            "0 - 2",
            "1-2 years",
            "1–2",
            "entry level",
            "new grad",
            "recent graduate",
            "2027 batch",
            "2028 batch",
        ],
    ):
        return True
    experience_min = parse_experience_min_years(text)
    return experience_min is not None and experience_min <= 2


def _tech_relevant(title: str, skills: list[str], description: str, profile: dict) -> bool:
    if contains_any(title, TECH_TITLE_TERMS):
        return True
    text = f"{title} {' '.join(skills)} {description}"
    overlap = _skill_overlap(text, profile)
    return len(overlap) >= 2


def _skill_overlap(text: str, profile: dict) -> list[str]:
    found: list[str] = []
    for display, aliases in profile.get("_skill_terms", []):
        if any(has_term(text, alias) for alias in aliases):
            found.append(display)
    return found


def _extract_skills(text: str, profile: dict) -> list[str]:
    found = _skill_overlap(text, profile)
    return found[:15]

from __future__ import annotations

import logging

from ..config import ENTRY_TERMS, NON_TECH_TITLE_TERMS, SENIOR_TERMS, TECH_TITLE_TERMS
from ..http_client import HttpClient
from ..models import RawJob
from ..utils import (
    clean_text,
    contains_any,
    detect_ppo,
    detect_work_mode,
    has_term,
    is_ncr,
    is_remote,
    parse_date,
    parse_experience_min_years,
)
from .base import BaseSource

logger = logging.getLogger(__name__)

DATA_URL = "https://interndoor.com/data/jobs.json"


class InterndoorSource(BaseSource):
    name = "interndoor"

    async def fetch(self, client: HttpClient, profile: dict, limit: int) -> list[RawJob]:
        payload = await client.get_json(DATA_URL)
        jobs_data = payload.get("jobs", payload) if isinstance(payload, dict) else payload
        if not isinstance(jobs_data, list):
            raise ValueError("Interndoor payload did not contain a jobs list")

        jobs: list[RawJob] = []
        for item in jobs_data:
            if not isinstance(item, dict):
                continue
            if not item.get("isTech"):
                continue
            if item.get("region") and item.get("region") != "IN":
                continue

            title = clean_text(item.get("title"))
            company = clean_text(item.get("company"))
            location = clean_text(item.get("location"))
            if not title or not company:
                continue
            if not (
                is_ncr(location)
                or is_ncr(item.get("city", ""))
                or is_remote(location)
                or is_remote(item.get("workplaceType", ""))
            ):
                continue
            if contains_any(title, NON_TECH_TITLE_TERMS) or contains_any(title, SENIOR_TERMS):
                continue
            if not contains_any(title, TECH_TITLE_TERMS):
                continue

            employment_raw = clean_text(item.get("employmentType")).lower()
            employment_type = "internship" if employment_raw in {"intern", "internship"} else "full_time"
            description_parts = [
                clean_text(item.get("summary")),
                " ".join(clean_text(bullet) for bullet in item.get("bullets", []) if bullet),
            ]
            requirements = item.get("requirements") or {}
            for key in ("required", "preferred"):
                for requirement in requirements.get(key, []) or []:
                    if isinstance(requirement, (list, tuple)):
                        description_parts.append(" ".join(clean_text(part) for part in requirement))
                    else:
                        description_parts.append(clean_text(requirement))
            for condition in item.get("conditions", []) or []:
                if isinstance(condition, (list, tuple)):
                    description_parts.append(" ".join(clean_text(part) for part in condition))
                else:
                    description_parts.append(clean_text(condition))
            description = " ".join(part for part in description_parts if part)

            if employment_type == "full_time" and not (
                contains_any(title, ENTRY_TERMS)
                or contains_any(description, ["fresher", "0-2 years", "0–2", "0 - 2", "entry level", "new grad", "recent graduate"])
                or (parse_experience_min_years(description) is not None and parse_experience_min_years(description) <= 2)
            ):
                continue

            stipend_status = clean_text(item.get("stipendStatus")).lower()
            if stipend_status == "unpaid":
                continue
            if stipend_status == "paid":
                is_paid: bool | None = True
            elif employment_type == "full_time":
                is_paid = True
            else:
                is_paid = None

            skills = [
                clean_text(skill)
                for skill in (item.get("skills") or []) + (item.get("keySkills") or [])
                if clean_text(skill)
            ]
            stipend = clean_text(item.get("stipend"))
            if not stipend and stipend_status == "unknown":
                stipend = "Not disclosed"

            url = clean_text(item.get("url"))
            apply_url = clean_text(item.get("applyUrl")) or url
            if not url:
                continue

            ppo, ppo_details = detect_ppo(description)
            jobs.append(
                RawJob(
                    source=self.name,
                    source_job_id=clean_text(item.get("id")) or url,
                    title=title,
                    company=company,
                    url=url,
                    apply_url=apply_url,
                    location=location,
                    work_mode=detect_work_mode(
                        f"{item.get('workplaceType') or ''} {location}"
                    ),
                    employment_type=employment_type,
                    description=description,
                    skills=skills,
                    stipend=stipend,
                    duration=clean_text(item.get("duration")),
                    posted_at=parse_date(item.get("postedAt") or item.get("postedText")),
                    deadline=parse_date(item.get("listedUntil")),
                    ppo=ppo,
                    ppo_details=ppo_details,
                    is_paid=is_paid,
                    experience=clean_text(item.get("experience")),
                    category=clean_text(item.get("category")),
                    source_url=url,
                    raw={
                        "id": item.get("id"),
                        "location": location,
                        "workplaceType": item.get("workplaceType"),
                        "employmentType": employment_type,
                        "stipendStatus": stipend_status,
                        "verified": item.get("verified"),
                        "postedText": item.get("postedText"),
                        "roleLabel": item.get("roleLabel"),
                        "family": item.get("family"),
                    },
                )
            )

        jobs.sort(key=lambda item: item.posted_at or "", reverse=True)
        logger.info("Interndoor: %d relevant listings", len(jobs))
        return self.trim(jobs, limit)

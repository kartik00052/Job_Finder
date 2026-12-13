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
    is_ncr,
    is_remote,
    is_unpaid,
    parse_date,
    parse_experience_min_years,
)
from .base import BaseSource

logger = logging.getLogger(__name__)

API_URL = "https://unstop.com/api/public/opportunity/search-result"


class UnstopSource(BaseSource):
    name = "unstop"

    async def fetch(self, client: HttpClient, profile: dict, limit: int) -> list[RawJob]:
        jobs: list[RawJob] = []
        seen: set[str] = set()
        headers = {"Accept": "application/json", "Referer": "https://unstop.com/internships"}

        for subtype in ("internships", "jobs"):
            for page in range(1, 6):
                url = f"{API_URL}?opportunity={subtype}&page={page}"
                try:
                    payload = await client.get_json(url, headers=headers)
                except Exception as exc:
                    logger.warning("Unstop page failed: %s/%s (%s)", subtype, page, exc)
                    break
                items = ((payload or {}).get("data") or {}).get("data") or []
                if not items:
                    break
                for item in items:
                    job = self._parse_item(item, subtype)
                    if job and job.source_job_id not in seen:
                        seen.add(job.source_job_id)
                        jobs.append(job)
                if len(items) < 10:
                    break

        jobs.sort(key=lambda item: item.posted_at or "", reverse=True)
        logger.info("Unstop: %d relevant listings", len(jobs))
        return self.trim(jobs, limit)

    def _parse_item(self, item: dict, subtype: str) -> RawJob | None:
        title = clean_text(item.get("title"))
        organisation = item.get("organisation") or {}
        company = clean_text(organisation.get("name") if isinstance(organisation, dict) else organisation)
        if not title or not company:
            return None
        if contains_any(title, NON_TECH_TITLE_TERMS) or contains_any(title, SENIOR_TERMS):
            return None
        if not contains_any(title, TECH_TITLE_TERMS):
            return None

        job_detail = item.get("jobDetail") or {}
        raw_locations = job_detail.get("locations") or item.get("locations") or []
        locations: list[str] = []
        for loc in raw_locations:
            if isinstance(loc, dict):
                value = loc.get("city") or loc.get("name") or loc.get("location") or ""
            else:
                value = loc
            value = clean_text(value)
            if value and value not in locations:
                locations.append(value)
        location = ", ".join(locations)

        region = clean_text(item.get("region")).lower()
        detail_type = clean_text(job_detail.get("type")).lower()
        work_mode = detect_work_mode(f"{detail_type} {location}")
        if not work_mode or work_mode == "unknown":
            if region == "online" and (not location or detail_type in {"wfh", "remote"}):
                work_mode = "remote"

        if not (is_ncr(location) or work_mode == "remote" or is_remote(location)):
            return None

        paid_status = clean_text(job_detail.get("paid_unpaid")).lower()
        if paid_status == "unpaid" or is_unpaid(clean_text(job_detail.get("stipend"))):
            return None
        is_paid: bool | None = True if paid_status == "paid" else None

        description_parts = [
            clean_text(job_detail.get("description")),
            clean_text(item.get("description")),
            clean_text(job_detail.get("eligibility")),
        ]
        for key in ("skills", "requirements", "responsibilities", "perks"):
            value = job_detail.get(key) or item.get(key)
            if isinstance(value, list):
                for entry in value:
                    if isinstance(entry, dict):
                        description_parts.append(clean_text(entry.get("name") or entry.get("skill_name") or entry))
                    else:
                        description_parts.append(clean_text(entry))
            elif value:
                description_parts.append(clean_text(value))
        description = " ".join(part for part in description_parts if part)

        employment_type = "internship" if subtype == "internships" else "full_time"
        if employment_type == "full_time" and not (
            contains_any(title, ENTRY_TERMS)
            or contains_any(description, ["fresher", "0-2 years", "0–2", "entry level", "new grad", "recent graduate"])
            or (parse_experience_min_years(description) is not None and parse_experience_min_years(description) <= 2)
        ):
            return None

        skills: list[str] = []
        for skill in item.get("required_skills") or job_detail.get("skills") or []:
            if isinstance(skill, dict):
                value = skill.get("skill_name") or skill.get("skill") or skill.get("name")
            else:
                value = skill
            value = clean_text(value)
            if value:
                skills.append(value)

        min_salary = job_detail.get("min_salary")
        max_salary = job_detail.get("max_salary")
        pay_in = clean_text(job_detail.get("pay_in")) or "monthly"
        stipend = ""
        if min_salary or max_salary:
            if min_salary and max_salary and str(min_salary) != str(max_salary):
                stipend = f"₹{min_salary} - {max_salary} /{pay_in}"
            else:
                stipend = f"₹{max_salary or min_salary} /{pay_in}"

        public_url = clean_text(item.get("public_url") or item.get("url"))
        url = public_url if public_url.startswith("http") else f"https://unstop.com/{public_url.lstrip('/')}"
        if not public_url:
            return None

        ppo, ppo_details = detect_ppo(description)
        return RawJob(
            source=self.name,
            source_job_id=clean_text(item.get("id")) or url,
            title=title,
            company=company,
            url=url,
            apply_url=url,
            location=location,
            work_mode=work_mode or "unknown",
            employment_type=employment_type,
            description=description,
            skills=skills,
            stipend=stipend,
            posted_at=parse_date(item.get("created_at") or item.get("published_at")),
            deadline=parse_date(item.get("end_date")),
            ppo=ppo,
            ppo_details=ppo_details,
            is_paid=is_paid,
            experience=clean_text(job_detail.get("experience")),
            category="internship" if employment_type == "internship" else "job",
            source_url=url,
            raw={
                "id": item.get("id"),
                "region": region,
                "detail_type": detail_type,
                "paid_unpaid": paid_status,
                "locations": locations,
                "public_url": public_url,
            },
        )

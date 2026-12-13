from __future__ import annotations

import asyncio
import logging
from typing import Any

from ..config import (
    ATS_COMPANIES,
    ENTRY_TERMS,
    NON_TECH_TITLE_TERMS,
    SENIOR_TERMS,
    TECH_TITLE_TERMS,
)
from ..http_client import HttpClient
from ..models import RawJob
from ..utils import (
    clean_text,
    contains_any,
    detect_ppo,
    detect_work_mode,
    is_india_eligible,
    is_ncr,
    is_remote,
    is_unpaid,
    parse_date,
    parse_experience_min_years,
    strip_html,
    truncate,
)
from .base import BaseSource

logger = logging.getLogger(__name__)

DISPLAY_NAMES = {
    "groww": "Groww",
    "porter": "Porter",
    "inmobi": "InMobi",
    "glance": "Glance",
    "cred": "CRED",
    "meesho": "Meesho",
    "mindtickle": "Mindtickle",
    "sarvam": "Sarvam AI",
    "atlan": "Atlan",
    "scaler": "Scaler",
    "swiggy": "Swiggy",
    "freshworks": "Freshworks",
    "cars24": "Cars24",
    "unacademy": "Unacademy",
    "whatfix": "Whatfix",
}


class AtsSource(BaseSource):
    name = "ats"

    async def fetch(self, client: HttpClient, profile: dict, limit: int) -> list[RawJob]:
        semaphore = asyncio.Semaphore(4)
        tasks = []
        for platform, companies in ATS_COMPANIES.items():
            for company in companies:
                tasks.append(self._fetch_company(client, semaphore, platform, company))

        results = await asyncio.gather(*tasks, return_exceptions=True)
        jobs: list[RawJob] = []
        for result in results:
            if isinstance(result, Exception):
                logger.warning("ATS board failed: %s", result)
                continue
            jobs.extend(result)

        seen: set[str] = set()
        unique: list[RawJob] = []
        for job in jobs:
            if job.source_job_id in seen:
                continue
            seen.add(job.source_job_id)
            unique.append(job)
        unique.sort(key=lambda item: item.posted_at or "", reverse=True)
        logger.info("ATS: %d relevant listings", len(unique))
        return self.trim(unique, limit)

    async def _fetch_company(
        self,
        client: HttpClient,
        semaphore: asyncio.Semaphore,
        platform: str,
        company: str,
    ) -> list[RawJob]:
        async with semaphore:
            if platform == "greenhouse":
                payload = await client.get_json(
                    f"https://boards-api.greenhouse.io/v1/boards/{company}/jobs?content=true"
                )
                return self._parse_greenhouse(payload, company)
            if platform == "lever":
                payload = await client.get_json(f"https://api.lever.co/v0/postings/{company}?mode=json")
                return self._parse_lever(payload, company)
            if platform == "ashby":
                payload = await client.get_json(f"https://api.ashbyhq.com/posting-api/job-board/{company}")
                return self._parse_ashby(payload, company)
            if platform == "smartrecruiters":
                payload = await client.get_json(
                    f"https://api.smartrecruiters.com/v1/companies/{company}/postings?limit=100"
                )
                return self._parse_smartrecruiters(payload, company)
            return []

    def _parse_greenhouse(self, payload: Any, company: str) -> list[RawJob]:
        jobs: list[RawJob] = []
        for item in (payload or {}).get("jobs", []) if isinstance(payload, dict) else []:
            title = clean_text(item.get("title"))
            location = clean_text((item.get("location") or {}).get("name"))
            description = truncate(strip_html(item.get("content")), 8000)
            employment_type = "internship" if contains_any(title, ["intern", "internship", "trainee"]) else "full_time"
            if not self._keep(title, location, description, employment_type):
                continue
            ppo, ppo_details = detect_ppo(description)
            url = clean_text(item.get("absolute_url"))
            jobs.append(
                RawJob(
                    source=self.name,
                    source_job_id=f"greenhouse:{company}:{item.get('id')}",
                    title=title,
                    company=DISPLAY_NAMES.get(company, company.title()),
                    url=url,
                    apply_url=url,
                    location=location,
                    work_mode=detect_work_mode(location),
                    employment_type=employment_type,
                    description=description,
                    posted_at=parse_date(item.get("updated_at") or item.get("first_published")),
                    deadline=parse_date(item.get("application_deadline")),
                    ppo=ppo,
                    ppo_details=ppo_details,
                    is_paid=True if employment_type == "full_time" else None,
                    category="internship" if employment_type == "internship" else "job",
                    source_url=url,
                    raw={
                        "platform": "greenhouse",
                        "board": company,
                        "id": item.get("id"),
                        "updated_at": item.get("updated_at"),
                        "metadata": item.get("metadata"),
                    },
                )
            )
        return jobs

    def _parse_lever(self, payload: Any, company: str) -> list[RawJob]:
        jobs: list[RawJob] = []
        for item in payload if isinstance(payload, list) else []:
            title = clean_text(item.get("text"))
            categories = item.get("categories") or {}
            location = clean_text(categories.get("location"))
            commitment = clean_text(categories.get("commitment"))
            description = truncate(
                " ".join(
                    clean_text(part)
                    for part in (item.get("descriptionPlain"), item.get("additionalPlain"))
                    if part
                ),
                8000,
            )
            employment_type = (
                "internship"
                if "intern" in commitment.lower() or contains_any(title, ["intern", "internship", "trainee"])
                else "full_time"
            )
            if not self._keep(title, location, description, employment_type):
                continue
            ppo, ppo_details = detect_ppo(description)
            url = clean_text(item.get("hostedUrl"))
            jobs.append(
                RawJob(
                    source=self.name,
                    source_job_id=f"lever:{company}:{item.get('id')}",
                    title=title,
                    company=DISPLAY_NAMES.get(company, company.title()),
                    url=url,
                    apply_url=clean_text(item.get("applyUrl")) or url,
                    location=location,
                    work_mode=detect_work_mode(location),
                    employment_type=employment_type,
                    description=description,
                    posted_at=parse_date(item.get("createdAt")),
                    ppo=ppo,
                    ppo_details=ppo_details,
                    is_paid=True if employment_type == "full_time" else None,
                    category="internship" if employment_type == "internship" else "job",
                    source_url=url,
                    raw={
                        "platform": "lever",
                        "board": company,
                        "id": item.get("id"),
                        "commitment": commitment,
                        "team": categories.get("team"),
                    },
                )
            )
        return jobs

    def _parse_ashby(self, payload: Any, company: str) -> list[RawJob]:
        jobs: list[RawJob] = []
        for item in (payload or {}).get("jobs", []) if isinstance(payload, dict) else []:
            if item.get("isListed") is False:
                continue
            title = clean_text(item.get("title"))
            location_parts = [clean_text(item.get("location"))]
            location_parts.extend(clean_text(loc) for loc in item.get("secondaryLocations", []) or [])
            location = ", ".join(part for part in location_parts if part)
            description = truncate(strip_html(item.get("descriptionHtml") or item.get("descriptionPlain")), 8000)
            employment_raw = clean_text(item.get("employmentType")).lower()
            employment_type = "internship" if "intern" in employment_raw else "full_time"
            if not self._keep(title, location, description, employment_type):
                continue
            ppo, ppo_details = detect_ppo(description)
            url = clean_text(item.get("jobUrl"))
            jobs.append(
                RawJob(
                    source=self.name,
                    source_job_id=f"ashby:{company}:{item.get('id')}",
                    title=title,
                    company=DISPLAY_NAMES.get(company, company.title()),
                    url=url,
                    apply_url=clean_text(item.get("applyUrl")) or url,
                    location=location,
                    work_mode=detect_work_mode(
                        f"{item.get('workplaceType') or ''} {'Remote' if item.get('isRemote') else ''} {location}"
                    ),
                    employment_type=employment_type,
                    description=description,
                    posted_at=parse_date(item.get("publishedAt")),
                    ppo=ppo,
                    ppo_details=ppo_details,
                    is_paid=True if employment_type == "full_time" else None,
                    category="internship" if employment_type == "internship" else "job",
                    source_url=url,
                    raw={
                        "platform": "ashby",
                        "board": company,
                        "id": item.get("id"),
                        "department": item.get("department"),
                        "team": item.get("team"),
                        "workplaceType": item.get("workplaceType"),
                        "isRemote": item.get("isRemote"),
                    },
                )
            )
        return jobs

    def _parse_smartrecruiters(self, payload: Any, company: str) -> list[RawJob]:
        jobs: list[RawJob] = []
        for item in (payload or {}).get("content", []) if isinstance(payload, dict) else []:
            title = clean_text(item.get("name"))
            location_data = item.get("location") or {}
            location = clean_text(
                location_data.get("fullLocation")
                or ", ".join(
                    part
                    for part in (location_data.get("city"), location_data.get("region"), location_data.get("country"))
                    if part
                )
            )
            employment_data = item.get("typeOfEmployment") or {}
            employment_raw = clean_text(employment_data.get("label")).lower()
            employment_type = "internship" if "intern" in employment_raw or contains_any(title, ["intern", "internship", "trainee"]) else "full_time"
            description = ""
            if not self._keep(title, location, description, employment_type, allow_missing_description=True):
                continue
            url = f"https://jobs.smartrecruiters.com/{company}/{item.get('id')}"
            jobs.append(
                RawJob(
                    source=self.name,
                    source_job_id=f"smartrecruiters:{company}:{item.get('id')}",
                    title=title,
                    company=DISPLAY_NAMES.get(company, company.title()),
                    url=url,
                    apply_url=url,
                    location=location,
                    work_mode=detect_work_mode(
                        f"{'Remote' if location_data.get('remote') else ''} "
                        f"{'Hybrid' if location_data.get('hybrid') else ''} {location}"
                    ),
                    employment_type=employment_type,
                    description=description,
                    posted_at=parse_date(item.get("releasedDate")),
                    is_paid=True if employment_type == "full_time" else None,
                    category="internship" if employment_type == "internship" else "job",
                    source_url=url,
                    raw={
                        "platform": "smartrecruiters",
                        "board": company,
                        "id": item.get("id"),
                        "experienceLevel": item.get("experienceLevel"),
                        "function": item.get("function"),
                    },
                )
            )
        return jobs

    def _keep(
        self,
        title: str,
        location: str,
        description: str,
        employment_type: str,
        allow_missing_description: bool = False,
    ) -> bool:
        if not title:
            return False
        if contains_any(title, NON_TECH_TITLE_TERMS) or contains_any(title, SENIOR_TERMS):
            return False
        if not contains_any(title, TECH_TITLE_TERMS):
            return False
        if not (is_ncr(location) or is_remote(location) or is_india_eligible(location)):
            return False
        if is_unpaid(description):
            return False
        if employment_type == "full_time":
            entry_signal = (
                contains_any(title, ENTRY_TERMS)
                or contains_any(description, ["fresher", "0-2 years", "0–2", "0 - 2", "entry level", "new grad", "recent graduate"])
                or (parse_experience_min_years(description) is not None and parse_experience_min_years(description) <= 2)
            )
            if not entry_signal and not allow_missing_description:
                return False
            if not entry_signal and allow_missing_description:
                return False
        return True

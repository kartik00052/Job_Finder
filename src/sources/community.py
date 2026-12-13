from __future__ import annotations

import asyncio
import logging

from ..config import (
    COMMUNITY_FEEDS,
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
    is_ncr,
    is_remote,
    is_unpaid,
    parse_date,
    parse_stipend_inr_month,
)
from .base import BaseSource

logger = logging.getLogger(__name__)


class CommunitySource(BaseSource):
    name = "community"

    async def fetch(self, client: HttpClient, profile: dict, limit: int) -> list[RawJob]:
        tasks = [
            self._fetch_sarthz(client),
            self._fetch_fresherflow(client),
            self._fetch_tivrin(client),
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        jobs: list[RawJob] = []
        for result in results:
            if isinstance(result, Exception):
                logger.warning("Community feed failed: %s", result)
                continue
            jobs.extend(result)
        jobs.sort(key=lambda item: item.posted_at or "", reverse=True)
        logger.info("Community feeds: %d relevant listings", len(jobs))
        return self.trim(jobs, limit)

    async def _fetch_sarthz(self, client: HttpClient) -> list[RawJob]:
        payload = await client.get_json(COMMUNITY_FEEDS["sarthz"])
        jobs: list[RawJob] = []
        for item in payload if isinstance(payload, list) else []:
            if clean_text(item.get("status")).lower() != "open":
                continue
            title = clean_text(item.get("title"))
            company = clean_text(item.get("company"))
            locations = [clean_text(loc) for loc in item.get("locations", []) if clean_text(loc)]
            if item.get("is_remote"):
                locations.append("Remote")
            location = ", ".join(dict.fromkeys(locations))
            if not self._keep(title, location):
                continue
            enrichment = item.get("enrichment") or {}
            description_parts = [
                clean_text(item.get("category")),
                clean_text(enrichment.get("degree")),
                clean_text(enrichment.get("term")),
                clean_text(enrichment.get("stipend")),
            ]
            description = " ".join(part for part in description_parts if part)
            if is_unpaid(description):
                continue
            stipend = clean_text(enrichment.get("stipend"))
            employment_type = "internship" if contains_any(title, ["intern", "internship", "trainee"]) else "full_time"
            url = clean_text(item.get("url"))
            if not url:
                continue
            ppo, ppo_details = detect_ppo(description)
            jobs.append(
                RawJob(
                    source="community_sarthz",
                    source_job_id=clean_text(item.get("id")) or url,
                    title=title,
                    company=company,
                    url=url,
                    apply_url=url,
                    location=location,
                    work_mode=detect_work_mode(location),
                    employment_type=employment_type,
                    description=description,
                    stipend=stipend,
                    duration=clean_text(enrichment.get("duration_months")),
                    posted_at=parse_date(item.get("date_posted") or item.get("first_seen")),
                    deadline=parse_date(item.get("closed_at")),
                    ppo=ppo,
                    ppo_details=ppo_details,
                    is_paid=True if employment_type == "full_time" else (True if parse_stipend_inr_month(stipend) else None),
                    category=clean_text(item.get("category")),
                    source_url=url,
                    raw={"source": item.get("source"), "status": item.get("status"), "category": item.get("category")},
                )
            )
        return jobs

    async def _fetch_fresherflow(self, client: HttpClient) -> list[RawJob]:
        payload = await client.get_json(COMMUNITY_FEEDS["fresherflow"])
        items = payload.get("jobs", []) if isinstance(payload, dict) else []
        jobs: list[RawJob] = []
        for item in items:
            if clean_text(item.get("status")).upper() != "PUBLISHED":
                continue
            title = clean_text(item.get("title"))
            company = clean_text(item.get("company"))
            locations = [clean_text(loc) for loc in item.get("locations", []) if clean_text(loc)]
            work_mode = clean_text(item.get("workMode"))
            if "remote" in work_mode.lower() or "remote" in " ".join(locations).lower():
                locations.append("Remote")
            location = ", ".join(dict.fromkeys(locations))
            if not self._keep(title, location):
                continue
            description = " ".join(
                part
                for part in (
                    clean_text(item.get("notesHighlights")),
                    " ".join(clean_text(tag) for tag in item.get("tags", []) or []),
                )
                if part
            )
            employment_type = "internship" if clean_text(item.get("type")).upper() == "INTERNSHIP" else "full_time"
            url = clean_text(item.get("applyLink"))
            if not url:
                continue
            ppo, ppo_details = detect_ppo(description)
            jobs.append(
                RawJob(
                    source="community_fresherflow",
                    source_job_id=clean_text(item.get("id")) or url,
                    title=title,
                    company=company,
                    url=url,
                    apply_url=url,
                    location=location,
                    work_mode=detect_work_mode(f"{work_mode} {location}"),
                    employment_type=employment_type,
                    description=description,
                    skills=[clean_text(tag) for tag in item.get("tags", []) or [] if clean_text(tag)],
                    posted_at=parse_date(item.get("dateAdded") or item.get("addedAt")),
                    ppo=ppo,
                    ppo_details=ppo_details,
                    is_paid=True if employment_type == "full_time" else None,
                    category="internship" if employment_type == "internship" else "job",
                    source_url=url,
                    raw={"type": item.get("type"), "status": item.get("status"), "tags": item.get("tags")},
                )
            )
        return jobs

    async def _fetch_tivrin(self, client: HttpClient) -> list[RawJob]:
        payload = await client.get_json(COMMUNITY_FEEDS["tivrin"])
        categories = payload.get("categories", []) if isinstance(payload, dict) else []
        jobs: list[RawJob] = []
        for category in categories:
            for item in category.get("jobs", []) or []:
                title = clean_text(item.get("title"))
                company = clean_text(item.get("employer"))
                location = clean_text(item.get("location"))
                work_mode = clean_text(item.get("work_mode"))
                if "remote" in work_mode.lower():
                    location = f"{location}, Remote" if location else "Remote"
                if not self._keep(title, location):
                    continue
                job_type = clean_text(item.get("job_type"))
                employment_type = (
                    "internship"
                    if any(term in job_type.lower() for term in ("intern", "apprentice"))
                    else "full_time"
                )
                pay = clean_text(item.get("pay"))
                if is_unpaid(pay):
                    continue
                description = " ".join(
                    part
                    for part in (
                        clean_text(category.get("title")),
                        job_type,
                        clean_text(item.get("experience")),
                        pay,
                    )
                    if part
                )
                url = clean_text(item.get("url"))
                if not url:
                    continue
                ppo, ppo_details = detect_ppo(description)
                jobs.append(
                    RawJob(
                        source="community_tivrin",
                        source_job_id=f"tivrin:{item.get('job_id')}",
                        title=title,
                        company=company,
                        url=url,
                        apply_url=url,
                        location=location,
                        work_mode=detect_work_mode(f"{work_mode} {location}"),
                        employment_type=employment_type,
                        description=description,
                        stipend=pay if employment_type == "internship" else "",
                        salary=pay if employment_type == "full_time" else "",
                        posted_at=parse_date(item.get("posted_on")),
                        ppo=ppo,
                        ppo_details=ppo_details,
                        is_paid=True if employment_type == "full_time" else (True if parse_stipend_inr_month(pay) else None),
                        experience=clean_text(item.get("experience")),
                        category=clean_text(category.get("title")),
                        source_url=url,
                        raw={"job_type": job_type, "work_mode": work_mode, "pay": pay},
                    )
                )
        return jobs

    def _keep(self, title: str, location: str) -> bool:
        if not title:
            return False
        if contains_any(title, NON_TECH_TITLE_TERMS) or contains_any(title, SENIOR_TERMS):
            return False
        if not contains_any(title, TECH_TITLE_TERMS):
            return False
        if not (is_ncr(location) or is_remote(location)):
            return False
        return True

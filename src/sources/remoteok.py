from __future__ import annotations

import logging

from ..config import NON_TECH_TITLE_TERMS, SENIOR_TERMS, TECH_TITLE_TERMS
from ..http_client import HttpClient
from ..models import RawJob
from ..utils import (
    clean_text,
    contains_any,
    detect_ppo,
    infer_paid,
    is_india_eligible,
    parse_date,
    strip_html,
)
from .base import BaseSource

logger = logging.getLogger(__name__)

API_URL = "https://remoteok.com/api"


class RemoteOkSource(BaseSource):
    name = "remoteok"

    async def fetch(self, client: HttpClient, profile: dict, limit: int) -> list[RawJob]:
        payload = await client.get_json(API_URL, headers={"Accept": "application/json"})
        jobs: list[RawJob] = []
        for item in payload if isinstance(payload, list) else []:
            if not isinstance(item, dict) or "position" not in item:
                continue
            title = clean_text(item.get("position"))
            company = clean_text(item.get("company"))
            url = clean_text(item.get("url")) or clean_text(item.get("apply_url"))
            if not title or not company or not url:
                continue
            if contains_any(title, NON_TECH_TITLE_TERMS) or contains_any(title, SENIOR_TERMS):
                continue
            description = strip_html(item.get("description"))
            tags = [clean_text(tag) for tag in item.get("tags", []) or [] if clean_text(tag)]
            if not (
                contains_any(title, TECH_TITLE_TERMS)
                or contains_any(" ".join(tags), TECH_TITLE_TERMS)
            ):
                continue
            location = clean_text(item.get("location")) or "Remote"
            if "only" in location.lower() and not is_india_eligible(location):
                continue
            salary = ""
            salary_min = item.get("salary_min")
            salary_max = item.get("salary_max")
            if isinstance(salary_min, (int, float)) and isinstance(salary_max, (int, float)) and salary_max:
                salary = f"USD {int(salary_min):,} - {int(salary_max):,} / year"
            ppo, ppo_details = detect_ppo(f"{title} {description}")
            employment_type = "internship" if contains_any(title, ["intern", "internship", "trainee"]) else "full_time"
            jobs.append(
                RawJob(
                    source=self.name,
                    source_job_id=str(item.get("id") or url),
                    title=title,
                    company=company,
                    url=url,
                    apply_url=clean_text(item.get("apply_url")) or url,
                    location=location,
                    work_mode="remote",
                    employment_type=employment_type,
                    description=description,
                    skills=tags,
                    salary=salary,
                    posted_at=parse_date(item.get("date") or item.get("epoch")),
                    ppo=ppo,
                    ppo_details=ppo_details,
                    is_paid=infer_paid("", salary, employment_type, True),
                    category="job" if employment_type == "full_time" else "internship",
                    source_url=url,
                    raw={"slug": item.get("slug"), "location": location, "tags": tags},
                )
            )
        logger.info("RemoteOK: %d relevant listings", len(jobs))
        return self.trim(jobs, limit)

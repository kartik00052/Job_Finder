from __future__ import annotations

import logging

from bs4 import BeautifulSoup

from ..config import NON_TECH_TITLE_TERMS, SENIOR_TERMS, TECH_TITLE_TERMS
from ..http_client import HttpClient
from ..models import RawJob
from ..utils import (
    clean_text,
    contains_any,
    detect_ppo,
    detect_work_mode,
    is_ncr,
    is_remote,
    parse_date,
    strip_html,
)
from .base import BaseSource

logger = logging.getLogger(__name__)

FEED_URL = "https://hasjob.co/feed"


class HasjobSource(BaseSource):
    name = "hasjob"

    async def fetch(self, client: HttpClient, profile: dict, limit: int) -> list[RawJob]:
        xml = await client.get_text(FEED_URL, headers={"Accept": "application/atom+xml,application/xml;q=0.9,*/*;q=0.8"})
        soup = BeautifulSoup(xml, "xml")
        jobs: list[RawJob] = []
        for entry in soup.find_all("entry"):
            title = clean_text(entry.title.get_text(" ", strip=True) if entry.title else "")
            link_tag = entry.find("link")
            url = clean_text(link_tag.get("href")) if link_tag else ""
            location = clean_text(entry.location.get_text(" ", strip=True) if entry.location else "")
            content = strip_html(entry.content.get_text(" ", strip=True) if entry.content else "")
            if not title or not url:
                continue
            if contains_any(title, NON_TECH_TITLE_TERMS) or contains_any(title, SENIOR_TERMS):
                continue
            if not (contains_any(title, TECH_TITLE_TERMS) or contains_any(content, TECH_TITLE_TERMS)):
                continue
            if not (is_ncr(location) or is_remote(location) or is_remote(title)):
                continue
            if contains_any(title, ["commission only", "commission-only", "unpaid"]):
                continue

            ppo, ppo_details = detect_ppo(content)
            employment_type = "internship" if contains_any(title, ["intern", "internship", "trainee"]) else "full_time"
            jobs.append(
                RawJob(
                    source=self.name,
                    source_job_id=url.rstrip("/").split("/")[-1],
                    title=title,
                    company=clean_text(url.split("/")[3]) if len(url.split("/")) > 3 else "Hasjob",
                    url=url,
                    apply_url=url,
                    location=location,
                    work_mode=detect_work_mode(f"{location} {title}"),
                    employment_type=employment_type,
                    description=content,
                    posted_at=parse_date(entry.published.get_text() if entry.published else ""),
                    ppo=ppo,
                    ppo_details=ppo_details,
                    is_paid=True if employment_type == "full_time" else None,
                    category="job" if employment_type == "full_time" else "internship",
                    source_url=url,
                    raw={"published": entry.published.get_text() if entry.published else "", "location": location},
                )
            )
        logger.info("Hasjob: %d relevant listings", len(jobs))
        return self.trim(jobs, limit)

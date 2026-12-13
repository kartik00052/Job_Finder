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
    is_india_eligible,
    parse_date,
    strip_html,
)
from .base import BaseSource

logger = logging.getLogger(__name__)

FEED_URL = "https://weworkremotely.com/categories/remote-programming-jobs.rss"


class WeWorkRemotelySource(BaseSource):
    name = "weworkremotely"

    async def fetch(self, client: HttpClient, profile: dict, limit: int) -> list[RawJob]:
        xml = await client.get_text(FEED_URL, headers={"Accept": "application/rss+xml,application/xml;q=0.9,*/*;q=0.8"})
        soup = BeautifulSoup(xml, "xml")
        jobs: list[RawJob] = []
        for item in soup.find_all("item"):
            raw_title = clean_text(item.title.get_text(" ", strip=True) if item.title else "")
            if ":" not in raw_title:
                continue
            company, title = (clean_text(part) for part in raw_title.split(":", 1))
            if not company or not title:
                continue
            if contains_any(title, NON_TECH_TITLE_TERMS) or contains_any(title, SENIOR_TERMS):
                continue
            description = strip_html(item.description.get_text(" ", strip=True) if item.description else "")
            if not (
                contains_any(title, TECH_TITLE_TERMS)
                or contains_any(description, TECH_TITLE_TERMS)
            ):
                continue
            guid_tag = item.find("guid")
            link_tag = item.find("link")
            url = clean_text(guid_tag.get_text(strip=True) if guid_tag else "")
            if not url and link_tag:
                url = clean_text(link_tag.get_text(strip=True))
            if not url:
                continue
            region_tag = item.find("region")
            region = clean_text(region_tag.get_text(" ", strip=True) if region_tag else "") or "Remote"
            if not is_india_eligible(region) and "anywhere" not in region.lower():
                continue
            location = "Remote" if "anywhere" in region.lower() else region
            category_tag = item.find("category")
            category = clean_text(category_tag.get_text(" ", strip=True) if category_tag else "")
            ppo, ppo_details = detect_ppo(description)
            employment_type = "internship" if contains_any(title, ["intern", "internship", "trainee"]) else "full_time"
            jobs.append(
                RawJob(
                    source=self.name,
                    source_job_id=url.rstrip("/").split("/")[-1],
                    title=title,
                    company=company,
                    url=url,
                    apply_url=url,
                    location=location,
                    work_mode="remote",
                    employment_type=employment_type,
                    description=description,
                    posted_at=parse_date(item.pubDate.get_text(strip=True) if item.pubDate else ""),
                    ppo=ppo,
                    ppo_details=ppo_details,
                    is_paid=True,
                    category=category or ("job" if employment_type == "full_time" else "internship"),
                    source_url=url,
                    raw={"region": region, "category": category},
                )
            )
        logger.info("We Work Remotely: %d relevant listings", len(jobs))
        return self.trim(jobs, limit)

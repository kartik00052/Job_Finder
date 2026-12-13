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

FEED_URL = "https://himalayas.app/jobs/rss"
WORLDWIDE_TERMS = ("worldwide", "anywhere", "global", "asia", "india")


class HimalayasSource(BaseSource):
    name = "himalayas"

    async def fetch(self, client: HttpClient, profile: dict, limit: int) -> list[RawJob]:
        xml = await client.get_text(FEED_URL, headers={"Accept": "application/rss+xml,application/xml;q=0.9,*/*;q=0.8"})
        soup = BeautifulSoup(xml, "xml")
        jobs: list[RawJob] = []
        for item in soup.find_all("item"):
            title = clean_text(item.title.get_text(" ", strip=True) if item.title else "")
            if not title or contains_any(title, NON_TECH_TITLE_TERMS) or contains_any(title, SENIOR_TERMS):
                continue
            company_tag = item.find("companyName")
            company = clean_text(company_tag.get_text(" ", strip=True) if company_tag else "")
            if not company:
                continue
            restrictions = [
                clean_text(tag.get_text(" ", strip=True))
                for tag in item.find_all("locationRestriction")
                if clean_text(tag.get_text(" ", strip=True))
            ]
            restrictions = list(dict.fromkeys(restrictions))
            region_text = ", ".join(restrictions)
            if restrictions and not any(term in region_text.lower() for term in WORLDWIDE_TERMS):
                continue
            description = strip_html(item.encoded.get_text(" ", strip=True) if item.encoded else "")
            if not description and item.description:
                description = strip_html(item.description.get_text(" ", strip=True))
            categories = [
                clean_text(tag.get_text(" ", strip=True))
                for tag in item.find_all("category")
                if clean_text(tag.get_text(" ", strip=True))
            ]
            categories = list(dict.fromkeys(categories))
            if not (
                contains_any(title, TECH_TITLE_TERMS)
                or contains_any(description, TECH_TITLE_TERMS)
                or contains_any(" ".join(categories).replace("-", " "), TECH_TITLE_TERMS)
            ):
                continue
            guid_tag = item.find("guid")
            link_tag = item.find("link")
            url = clean_text(guid_tag.get_text(strip=True) if guid_tag else "")
            if not url and link_tag:
                url = clean_text(link_tag.get_text(strip=True))
            if not url:
                continue
            location = "Remote" if not restrictions else region_text
            ppo, ppo_details = detect_ppo(description)
            employment_type = "internship" if contains_any(title, ["intern", "internship", "trainee"]) else "full_time"
            skills = [category.replace("-", " ") for category in categories][:12]
            jobs.append(
                RawJob(
                    source=self.name,
                    source_job_id=url.rstrip("/").split("/")[-1] or url,
                    title=title,
                    company=company,
                    url=url,
                    apply_url=url,
                    location=location,
                    work_mode="remote",
                    employment_type=employment_type,
                    description=description,
                    skills=skills,
                    posted_at=parse_date(item.pubDate.get_text(strip=True) if item.pubDate else ""),
                    deadline=parse_date(item.expiryDate.get_text(strip=True) if item.expiryDate else ""),
                    ppo=ppo,
                    ppo_details=ppo_details,
                    is_paid=True,
                    category=categories[0] if categories else ("job" if employment_type == "full_time" else "internship"),
                    source_url=url,
                    raw={"region": region_text, "categories": categories},
                )
            )
        logger.info("Himalayas: %d relevant listings", len(jobs))
        return self.trim(jobs, limit)

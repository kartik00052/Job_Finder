from __future__ import annotations

import asyncio
import logging
import re

from bs4 import BeautifulSoup

from ..config import (
    INTERNSHALA_CATEGORIES,
    INTERNSHALA_LOCATION_PAGES,
    NON_TECH_TITLE_TERMS,
    TECH_TITLE_TERMS,
)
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
    is_unpaid,
    parse_date,
    parse_stipend_inr_month,
)
from .base import BaseSource

logger = logging.getLogger(__name__)


class InternshalaSource(BaseSource):
    name = "internshala"

    async def fetch(self, client: HttpClient, profile: dict, limit: int) -> list[RawJob]:
        paths = [f"https://internshala.com/internships/{slug}/" for slug in INTERNSHALA_CATEGORIES]
        paths.extend(
            f"https://internshala.com/internships/{slug}/page-2/"
            for slug in INTERNSHALA_CATEGORIES[:6]
        )
        paths.extend(f"https://internshala.com/internships/{slug}/" for slug in INTERNSHALA_LOCATION_PAGES)

        semaphore = asyncio.Semaphore(4)

        async def fetch_page(url: str) -> list[RawJob]:
            async with semaphore:
                try:
                    html = await client.get_text(url)
                except Exception as exc:
                    logger.warning("Internshala page failed: %s (%s)", url, exc)
                    return []
                return await asyncio.to_thread(self._parse_page, html, url)

        pages = await asyncio.gather(*(fetch_page(url) for url in paths))
        jobs: list[RawJob] = []
        seen: set[str] = set()
        for page_jobs in pages:
            for job in page_jobs:
                key = job.source_job_id or job.url
                if key in seen:
                    continue
                seen.add(key)
                jobs.append(job)
        jobs.sort(key=lambda item: item.posted_at or "", reverse=True)
        return self.trim(jobs, limit)

    def _parse_page(self, html: str, page_url: str) -> list[RawJob]:
        soup = BeautifulSoup(html, "lxml")
        jobs: list[RawJob] = []
        for card in soup.select("div.individual_internship"):
            anchor = card.select_one("a.job-title-href")
            if not anchor:
                continue
            href = anchor.get("href", "").strip()
            if not href:
                continue
            title = clean_text(anchor.get_text(" ", strip=True))
            company = clean_text(
                card.select_one("p.company-name").get_text(" ", strip=True)
                if card.select_one("p.company-name")
                else ""
            )
            location = clean_text(
                card.select_one("div.locations").get_text(" ", strip=True)
                if card.select_one("div.locations")
                else ""
            )
            stipend = clean_text(
                card.select_one("span.stipend").get_text(" ", strip=True)
                if card.select_one("span.stipend")
                else ""
            )
            skills = [
                clean_text(node.get_text(" ", strip=True))
                for node in card.select("div.job_skill")
                if clean_text(node.get_text(" ", strip=True))
            ]
            description = clean_text(
                card.select_one("div.about_job .text").get_text(" ", strip=True)
                if card.select_one("div.about_job .text")
                else ""
            )
            ppo_details = clean_text(
                card.select_one("div.ppo_status").get_text(" ", strip=True)
                if card.select_one("div.ppo_status")
                else ""
            )
            ppo, _ = detect_ppo(ppo_details)

            if not title or not company:
                continue
            if is_unpaid(stipend):
                continue
            if not (is_ncr(location) or is_remote(location)):
                continue
            title_is_tech = contains_any(title, TECH_TITLE_TERMS) and not contains_any(title, NON_TECH_TITLE_TERMS)
            skills_are_tech = any(
                has_term(skill, term)
                for skill in skills
                for term in ("python", "java", "sql", "machine learning", "data", "react", "node", "api", "aws", "docker")
            )
            if not title_is_tech and not skills_are_tech:
                continue

            posted_text = ""
            card_text = clean_text(card.get_text(" ", strip=True))
            relative = re.search(r"(\d+\s+(?:day|week|month)s?\s+ago)", card_text, re.IGNORECASE)
            if relative:
                posted_text = relative.group(1)
            elif "just posted" in card_text.lower():
                posted_text = "just posted"

            amount = parse_stipend_inr_month(stipend)
            is_paid = False if is_unpaid(stipend) else (True if amount is not None else None)
            url = f"https://internshala.com{href}"
            source_id = href.rstrip("/").split("/")[-1]
            jobs.append(
                RawJob(
                    source=self.name,
                    source_job_id=source_id,
                    title=title,
                    company=company,
                    url=url,
                    apply_url=url,
                    location=location,
                    work_mode=detect_work_mode(location),
                    employment_type="internship",
                    description=description,
                    skills=skills,
                    stipend=stipend,
                    posted_at=parse_date(posted_text),
                    ppo=ppo,
                    ppo_details=ppo_details,
                    is_paid=is_paid,
                    category="internship",
                    source_url=page_url,
                    raw={"stipend": stipend, "ppo": ppo_details, "page": page_url},
                )
            )
        return jobs

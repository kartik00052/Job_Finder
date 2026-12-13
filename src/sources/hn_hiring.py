from __future__ import annotations

import logging
import re
from urllib.parse import urlencode

from ..config import NON_TECH_TITLE_TERMS, SENIOR_TERMS, TECH_TITLE_TERMS
from ..http_client import HttpClient
from ..models import RawJob
from ..utils import (
    clean_text,
    contains_any,
    detect_ppo,
    detect_work_mode,
    is_ncr,
    parse_date,
    strip_html,
)
from .base import BaseSource

logger = logging.getLogger(__name__)

SEARCH_URL = "https://hn.algolia.com/api/v1/search_by_date"
ITEM_URL = "https://hn.algolia.com/api/v1/items/{item_id}"
URL_RE = re.compile(r"https?://[^\s<>()]+")


class HnHiringSource(BaseSource):
    """Mines the monthly "Ask HN: Who is hiring?" thread via the Algolia API.

    Only well-formed top-level comments with a role, a company-looking first
    field and a remote/India signal are kept, to avoid inventing structure.
    """

    name = "hn_hiring"

    async def fetch(self, client: HttpClient, profile: dict, limit: int) -> list[RawJob]:
        query = urlencode({"query": "Ask HN: Who is hiring?", "tags": "story", "hitsPerPage": 30})
        search = await client.get_json(
            f"{SEARCH_URL}?{query}",
            headers={"Accept": "application/json"},
        )
        hits = search.get("hits", []) if isinstance(search, dict) else []
        story = next(
            (
                hit
                for hit in hits
                if "who is hiring" in clean_text(hit.get("title")).lower()
                and (hit.get("num_comments") or 0) > 0
            ),
            None,
        )
        if not story:
            logger.info("HN hiring: no active thread found")
            return []
        payload = await client.get_json(ITEM_URL.format(item_id=story.get("objectID")), headers={"Accept": "application/json"})
        children = payload.get("children", []) if isinstance(payload, dict) else []
        jobs: list[RawJob] = []
        for comment in children:
            job = self._parse_comment(comment)
            if job is not None:
                jobs.append(job)
        logger.info("HN hiring: %d relevant listings", len(jobs))
        return self.trim(jobs, limit)

    def _parse_comment(self, comment: dict) -> RawJob | None:
        raw_text = comment.get("text") or ""
        plain = strip_html(raw_text)
        if len(plain) < 40:
            return None
        lowered = plain.lower()
        if not any(term in lowered for term in ("remote", "india", "anywhere", "worldwide")):
            return None
        segments = [clean_text(segment) for segment in plain.split("|")]
        segments = [segment for segment in segments if segment][:8]
        if len(segments) < 3:
            return None
        company = segments[0]
        if not _valid_company(company):
            return None
        title = segments[1]
        if (
            not contains_any(title, TECH_TITLE_TERMS)
            or _looks_like_location(title)
            or len(title) > 100
            or contains_any(title, NON_TECH_TITLE_TERMS)
            or contains_any(title, SENIOR_TERMS)
        ):
            return None
        location = next((segment for segment in segments[2:6] if _looks_like_location(segment)), "")
        if not location:
            return None
        work_mode = detect_work_mode(f"{location} {plain[:300]}")
        if work_mode in {"onsite", "hybrid"} and not is_ncr(location):
            return None
        match = URL_RE.search(raw_text)
        url = match.group(0).rstrip(".,);") if match else f"https://news.ycombinator.com/item?id={comment.get('id')}"
        ppo, ppo_details = detect_ppo(plain)
        employment_type = "internship" if contains_any(title, ["intern", "internship", "trainee"]) else "full_time"
        return RawJob(
            source=self.name,
            source_job_id=str(comment.get("id")),
            title=title,
            company=company,
            url=url,
            apply_url=url,
            location=location,
            work_mode=work_mode if work_mode != "unknown" else "remote",
            employment_type=employment_type,
            description=plain,
            posted_at=parse_date(comment.get("created_at_i")),
            ppo=ppo,
            ppo_details=ppo_details,
            is_paid=True,
            category="job" if employment_type == "full_time" else "internship",
            source_url=url,
            raw={"author": comment.get("author"), "hn_id": comment.get("id")},
        )


_LOCATION_MARKERS = (
    "remote",
    "onsite",
    "on-site",
    "hybrid",
    "worldwide",
    "anywhere",
    "india",
    "global",
    "time zone",
    "timezone",
    "amer",
    "emea",
    "apac",
    "us only",
    "eu only",
)


def _looks_like_location(segment: str) -> bool:
    lowered = segment.lower()
    if any(marker in lowered for marker in _LOCATION_MARKERS):
        return True
    return "," in segment and len(segment) <= 80


def _valid_company(segment: str) -> bool:
    return (
        2 <= len(segment) <= 60
        and "http" not in segment.lower()
        and not segment.isdigit()
        and not _looks_like_location(segment)
        and not contains_any(segment, TECH_TITLE_TERMS)
        and not contains_any(segment, NON_TECH_TITLE_TERMS)
    )

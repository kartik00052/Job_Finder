from __future__ import annotations

from collections import defaultdict

from .config import SOURCE_TRUST
from .models import JobRecord
from .utils import clean_text, now_iso


def dedupe_jobs(jobs: list[JobRecord]) -> list[JobRecord]:
    groups: dict[str, list[JobRecord]] = defaultdict(list)
    for job in jobs:
        groups[job.canonical_key].append(job)

    merged = [_merge_group(group) for group in groups.values()]
    merged.sort(key=lambda item: (item.match_score, item.posted_at or ""), reverse=True)
    return merged


def _merge_group(group: list[JobRecord]) -> JobRecord:
    primary = max(group, key=_completeness)
    result = primary

    result.sources = sorted({job.source for job in group})
    result.source_urls = sorted({url for job in group for url in job.source_urls if url})
    result.skills = sorted({skill for job in group for skill in job.skills}, key=str.lower)

    for job in group:
        if not result.stipend and job.stipend:
            result.stipend = job.stipend
        if not result.salary and job.salary:
            result.salary = job.salary
        if not result.duration and job.duration:
            result.duration = job.duration
        if not result.deadline and job.deadline:
            result.deadline = job.deadline
        if not result.experience and job.experience:
            result.experience = job.experience
        if len(job.description) > len(result.description):
            result.description = job.description
        if job.ppo == "confirmed":
            result.ppo = "confirmed"
            result.ppo_details = job.ppo_details or result.ppo_details
        elif job.ppo == "mentioned" and result.ppo != "confirmed":
            result.ppo = "mentioned"
            result.ppo_details = result.ppo_details or job.ppo_details
        if job.posted_at and (not result.posted_at or job.posted_at > result.posted_at):
            result.posted_at = job.posted_at
        if job.work_mode != "unknown" and result.work_mode == "unknown":
            result.work_mode = job.work_mode
        if job.first_seen_at and (not result.first_seen_at or job.first_seen_at < result.first_seen_at):
            result.first_seen_at = job.first_seen_at
        if job.last_seen_at and (not result.last_seen_at or job.last_seen_at > result.last_seen_at):
            result.last_seen_at = job.last_seen_at
        if job.is_paid is True:
            result.is_paid = True
        elif result.is_paid is None and job.is_paid is False:
            result.is_paid = False

    result.sources = sorted(set(result.sources) | {job.source for job in group})
    result.last_seen_at = max((job.last_seen_at for job in group if job.last_seen_at), default=now_iso())
    result.first_seen_at = min((job.first_seen_at for job in group if job.first_seen_at), default=result.last_seen_at)
    result.verification_status = "source_live"
    result.verification_note = "Confirmed in at least one live source feed."
    result.company = clean_text(result.company)
    result.title = clean_text(result.title)
    return result


def _completeness(job: JobRecord) -> tuple:
    return (
        SOURCE_TRUST.get(job.source, 1),
        1 if job.apply_url else 0,
        1 if job.is_paid is True else 0,
        len(job.description),
        len(job.skills),
    )

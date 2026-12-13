from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import Counter
from pathlib import Path

from .config import (
    APP_VERSION,
    DB_PATH,
    ENABLED_SOURCES,
    MAX_JOBS_PER_SOURCE,
    PIPELINE_HEALTH_JSON,
    REPORT_PATH,
)
from .audit import render_pipeline_health
from .db import JobDatabase
from .dedupe import dedupe_jobs
from .http_client import HttpClient
from .matching import score_jobs
from .models import JobRecord, SourceResult
from .normalization import normalize_job_ex
from .profile_manager import load_profile
from .report import render_report
from .sources import create_source
from .utils import now_iso, stable_id

logger = logging.getLogger(__name__)


async def run_pipeline(
    sources: list[str] | None = None,
    limit: int = MAX_JOBS_PER_SOURCE,
    report_only: bool = False,
    db_path: Path = DB_PATH,
    report_path: Path = REPORT_PATH,
) -> dict:
    started_at = now_iso()
    run_id = stable_id("run", started_at)
    profile = load_profile()
    db = JobDatabase(db_path)
    try:
        if report_only:
            jobs = db.get_recent_jobs(limit=5000, include_stale=True)
            stats = db.get_stats()
            run_info = db.latest_run()
            path = render_report(jobs, stats, profile, run_info, report_path)
            logger.info("Report regenerated with %d jobs: %s", len(jobs), path)
            return {"jobs": len(jobs), "new": 0, "updated": 0, "report": str(path), "sources": []}

        source_names = sources or ENABLED_SOURCES
        client = HttpClient()
        try:
            source_results = await _run_sources(client, source_names, profile, limit)
        finally:
            await client.close()

        raw_jobs = [job for result in source_results for job in result.jobs]
        normalized: list[JobRecord] = []
        rejection_reasons: Counter[str] = Counter()
        for job in raw_jobs:
            try:
                record, reason = normalize_job_ex(job, profile)
            except Exception as exc:
                logger.debug("Normalization failed for %s: %s", job.url, exc)
                rejection_reasons["normalization_error"] += 1
                continue
            if record:
                normalized.append(record)
            else:
                rejection_reasons[reason or "unknown"] += 1

        unique_jobs = dedupe_jobs(normalized)
        scored_jobs = score_jobs(unique_jobs, profile)
        new_count, updated_count = db.upsert_jobs(scored_jobs)
        successful_sources = [result.name for result in source_results if result.status == "ok"]
        stale_count = db.mark_stale_jobs([job.id for job in scored_jobs], successful_sources)

        finished_at = now_iso()
        source_dicts = [result.to_dict() for result in source_results]
        run_info = {
            "run_id": run_id,
            "started_at": started_at,
            "finished_at": finished_at,
            "sources": source_dicts,
            "new_jobs": new_count,
            "updated_jobs": updated_count,
            "stale_jobs": stale_count,
            "total_seen": len(normalized),
            "report_path": str(report_path),
        }
        report_jobs = db.get_recent_jobs(limit=5000, include_stale=True)
        stats = db.get_stats()
        health = {
            "generated_at": finished_at,
            "run_id": run_id,
            "started_at": started_at,
            "app_version": APP_VERSION,
            "sources": source_dicts,
            "reconciliation": {
                "raw_fetched": len(raw_jobs),
                "normalized": len(normalized),
                "rejected": len(raw_jobs) - len(normalized),
                "rejection_reasons": dict(rejection_reasons.most_common()),
                "deduped": len(unique_jobs),
                "duplicates_removed": len(normalized) - len(unique_jobs),
                "scored": len(scored_jobs),
                "new": new_count,
                "updated": updated_count,
                "stale_marked": stale_count,
                "selected_for_dashboard": len(report_jobs),
                "rendered": len(report_jobs),
            },
            "db_status_counts": db.counts(),
            "stats": stats,
        }
        PIPELINE_HEALTH_JSON.parent.mkdir(parents=True, exist_ok=True)
        PIPELINE_HEALTH_JSON.write_text(json.dumps(health, indent=2, ensure_ascii=False), encoding="utf-8")
        try:
            render_pipeline_health(health)
        except Exception as exc:  # pragma: no cover - report must never break a run
            logger.warning("Could not render pipeline health page: %s", exc)
        path = render_report(report_jobs, stats, profile, run_info, report_path)
        db.record_run(
            run_id=run_id,
            started_at=started_at,
            finished_at=finished_at,
            source_results=source_dicts,
            new_jobs=new_count,
            updated_jobs=updated_count,
            total_seen=len(normalized),
            report_path=str(path),
            notes="; ".join(f"{item.name}: {item.status}" for item in source_results),
        )

        logger.info(
            "Run complete: %d raw, %d normalized, %d unique scored, %d new, %d refreshed, %d stale",
            len(raw_jobs),
            len(normalized),
            len(scored_jobs),
            new_count,
            updated_count,
            stale_count,
        )
        logger.info("Dashboard: %s", path)
        return {
            "jobs": len(report_jobs),
            "new": new_count,
            "updated": updated_count,
            "stale": stale_count,
            "report": str(path),
            "sources": source_dicts,
            "stats": stats,
            "reconciliation": health["reconciliation"],
            "health_report": str(PIPELINE_HEALTH_JSON.with_suffix(".html")),
        }
    finally:
        db.close()


async def _run_sources(
    client: HttpClient,
    source_names: list[str],
    profile: dict,
    limit: int,
) -> list[SourceResult]:
    async def run_one(name: str) -> SourceResult:
        started = time.perf_counter()
        try:
            source = create_source(name)
            jobs = await source.fetch(client, profile, limit)
            duration = time.perf_counter() - started
            logger.info("Source %s: %d jobs in %.1fs", name, len(jobs), duration)
            return SourceResult(
                name=name,
                jobs=jobs,
                fetched_count=len(jobs),
                duration_seconds=duration,
                status="ok",
            )
        except Exception as exc:
            duration = time.perf_counter() - started
            logger.warning("Source %s failed in %.1fs: %s", name, duration, exc)
            return SourceResult(
                name=name,
                jobs=[],
                error=str(exc)[:500],
                duration_seconds=duration,
                status="failed",
            )

    return await asyncio.gather(*(run_one(name) for name in source_names))

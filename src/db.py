from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .config import DB_PATH, REPORT_LOOKBACK_DAYS
from .models import JobRecord


SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    canonical_key TEXT NOT NULL,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    location TEXT,
    city TEXT,
    work_mode TEXT,
    employment_type TEXT,
    description TEXT,
    skills_json TEXT,
    stipend TEXT,
    salary TEXT,
    duration TEXT,
    url TEXT,
    apply_url TEXT,
    source TEXT,
    sources_json TEXT,
    source_urls_json TEXT,
    posted_at TEXT,
    deadline TEXT,
    ppo TEXT,
    ppo_details TEXT,
    is_paid INTEGER,
    experience TEXT,
    category TEXT,
    status TEXT,
    verification_status TEXT,
    verification_note TEXT,
    first_seen_at TEXT,
    last_seen_at TEXT,
    content_hash TEXT,
    match_score INTEGER,
    match_reasons_json TEXT,
    raw_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_jobs_match ON jobs(match_score DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_last_seen ON jobs(last_seen_at DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);

CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    sources_json TEXT,
    new_jobs INTEGER DEFAULT 0,
    updated_jobs INTEGER DEFAULT 0,
    total_seen INTEGER DEFAULT 0,
    report_path TEXT,
    notes TEXT
);
"""


class JobDatabase:
    def __init__(self, path: Path = DB_PATH) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA foreign_keys=ON")
        self.initialize()

    def initialize(self) -> None:
        self.connection.executescript(SCHEMA)
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()

    def upsert_jobs(self, jobs: list[JobRecord]) -> tuple[int, int]:
        new_count = 0
        updated_count = 0
        for job in jobs:
            existing = self.connection.execute(
                "SELECT first_seen_at, sources_json, source_urls_json FROM jobs WHERE id = ?",
                (job.id,),
            ).fetchone()
            sources = sorted(set(job.sources))
            source_urls = sorted(set(job.source_urls))
            if existing:
                try:
                    sources = sorted(set(sources) | set(json.loads(existing["sources_json"] or "[]")))
                    source_urls = sorted(set(source_urls) | set(json.loads(existing["source_urls_json"] or "[]")))
                except json.JSONDecodeError:
                    pass
                first_seen_at = existing["first_seen_at"] or job.first_seen_at
                self.connection.execute(
                    """
                    UPDATE jobs SET
                        canonical_key=?, title=?, company=?, location=?, city=?, work_mode=?,
                        employment_type=?, description=?, skills_json=?, stipend=?, salary=?,
                        duration=?, url=?, apply_url=?, source=?, sources_json=?, source_urls_json=?,
                        posted_at=?, deadline=?, ppo=?, ppo_details=?, is_paid=?, experience=?,
                        category=?, status=?, verification_status=?, verification_note=?,
                        first_seen_at=?, last_seen_at=?, content_hash=?, match_score=?,
                        match_reasons_json=?, raw_json=?
                    WHERE id=?
                    """,
                    self._params(job, sources, source_urls, first_seen_at) + (job.id,),
                )
                updated_count += 1
            else:
                self.connection.execute(
                    """
                    INSERT INTO jobs (
                        canonical_key, title, company, location, city, work_mode,
                        employment_type, description, skills_json, stipend, salary,
                        duration, url, apply_url, source, sources_json, source_urls_json,
                        posted_at, deadline, ppo, ppo_details, is_paid, experience,
                        category, status, verification_status, verification_note,
                        first_seen_at, last_seen_at, content_hash, match_score,
                        match_reasons_json, raw_json, id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    self._params(job, sources, source_urls, job.first_seen_at) + (job.id,),
                )
                new_count += 1
        self.connection.commit()
        return new_count, updated_count

    def _params(self, job: JobRecord, sources: list[str], source_urls: list[str], first_seen_at: str) -> tuple[Any, ...]:
        return (
            job.canonical_key,
            job.title,
            job.company,
            job.location,
            job.city,
            job.work_mode,
            job.employment_type,
            job.description,
            json.dumps(job.skills, ensure_ascii=False),
            job.stipend,
            job.salary,
            job.duration,
            job.url,
            job.apply_url,
            job.source,
            json.dumps(sources, ensure_ascii=False),
            json.dumps(source_urls, ensure_ascii=False),
            job.posted_at,
            job.deadline,
            job.ppo,
            job.ppo_details,
            None if job.is_paid is None else (1 if job.is_paid else 0),
            job.experience,
            job.category,
            job.status,
            job.verification_status,
            job.verification_note,
            first_seen_at,
            job.last_seen_at,
            job.content_hash,
            job.match_score,
            json.dumps(job.match_reasons, ensure_ascii=False),
            json.dumps(job.raw_json, ensure_ascii=False),
        )

    def mark_stale_jobs(self, seen_ids: list[str], successful_sources: list[str]) -> int:
        if not successful_sources:
            return 0
        source_filters: list[str] = []
        params: list[Any] = []
        for name in successful_sources:
            if name == "community":
                source_filters.append("source LIKE 'community_%'")
            else:
                source_filters.append("source = ?")
                params.append(name)
        seen_placeholders = ""
        if seen_ids:
            seen_placeholders = f"AND id NOT IN ({','.join('?' for _ in seen_ids)})"
            params.extend(seen_ids)
        where = " OR ".join(source_filters)
        cursor = self.connection.execute(
            f"""
            UPDATE jobs SET status='stale'
            WHERE status='active'
              AND ({where})
              {seen_placeholders}
            """,
            tuple(params),
        )
        self.connection.commit()
        return cursor.rowcount

    def get_recent_jobs(
        self,
        days: int = REPORT_LOOKBACK_DAYS,
        limit: int = 300,
        include_stale: bool = False,
    ) -> list[dict]:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
        status_clause = "" if include_stale else "AND status = 'active'"
        order = "status = 'active' DESC, match_score DESC" if include_stale else "match_score DESC"
        rows = self.connection.execute(
            f"""
            SELECT * FROM jobs
            WHERE last_seen_at >= ? {status_clause}
            ORDER BY {order}, posted_at DESC, last_seen_at DESC
            LIMIT ?
            """,
            (cutoff, limit),
        ).fetchall()
        return [self._row_to_dict(row) for row in rows]

    def counts(self) -> dict:
        rows = self.connection.execute("SELECT status, COUNT(*) AS count FROM jobs GROUP BY status").fetchall()
        return {row["status"]: row["count"] for row in rows}


    def get_stats(self, days: int = REPORT_LOOKBACK_DAYS) -> dict:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
        row = self.connection.execute(
            "SELECT COUNT(*) AS total, AVG(match_score) AS avg_score, MAX(match_score) AS max_score FROM jobs WHERE status='active' AND last_seen_at >= ?",
            (cutoff,),
        ).fetchone()
        sources = self.connection.execute(
            "SELECT source, COUNT(*) AS count FROM jobs WHERE status='active' AND last_seen_at >= ? GROUP BY source ORDER BY count DESC",
            (cutoff,),
        ).fetchall()
        return {
            "total": row["total"] if row else 0,
            "avg_score": round(row["avg_score"], 1) if row and row["avg_score"] is not None else 0,
            "max_score": row["max_score"] if row else 0,
            "sources": {item["source"]: item["count"] for item in sources},
        }

    def record_run(
        self,
        run_id: str,
        started_at: str,
        finished_at: str,
        source_results: list[dict],
        new_jobs: int,
        updated_jobs: int,
        total_seen: int,
        report_path: str,
        notes: str = "",
    ) -> None:
        self.connection.execute(
            """
            INSERT OR REPLACE INTO runs
            (run_id, started_at, finished_at, sources_json, new_jobs, updated_jobs, total_seen, report_path, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                started_at,
                finished_at,
                json.dumps(source_results, ensure_ascii=False),
                new_jobs,
                updated_jobs,
                total_seen,
                report_path,
                notes,
            ),
        )
        self.connection.commit()

    def latest_run(self) -> dict | None:
        row = self.connection.execute("SELECT * FROM runs ORDER BY started_at DESC LIMIT 1").fetchone()
        if not row:
            return None
        data = dict(row)
        try:
            data["sources"] = json.loads(data.pop("sources_json") or "[]")
        except json.JSONDecodeError:
            data["sources"] = []
        return data

    def _row_to_dict(self, row: sqlite3.Row) -> dict:
        data = dict(row)
        for field, default in (
            ("skills_json", []),
            ("sources_json", []),
            ("source_urls_json", []),
            ("match_reasons_json", []),
            ("raw_json", {}),
        ):
            raw = data.pop(field, None)
            try:
                data[field.replace("_json", "")] = json.loads(raw) if raw else default
            except json.JSONDecodeError:
                data[field.replace("_json", "")] = default
        data["is_paid"] = None if data.get("is_paid") is None else bool(data["is_paid"])
        return data

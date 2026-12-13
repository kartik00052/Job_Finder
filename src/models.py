from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class RawJob:
    source: str
    source_job_id: str
    title: str
    company: str
    url: str
    apply_url: str = ""
    location: str = ""
    work_mode: str = ""
    employment_type: str = ""
    description: str = ""
    skills: list[str] = field(default_factory=list)
    stipend: str = ""
    salary: str = ""
    duration: str = ""
    posted_at: str = ""
    deadline: str = ""
    ppo: str = ""
    ppo_details: str = ""
    is_paid: bool | None = None
    experience: str = ""
    category: str = ""
    status: str = "active"
    source_url: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class JobRecord:
    id: str
    canonical_key: str
    title: str
    company: str
    location: str = ""
    city: str = ""
    work_mode: str = ""
    employment_type: str = ""
    description: str = ""
    skills: list[str] = field(default_factory=list)
    stipend: str = ""
    salary: str = ""
    duration: str = ""
    url: str = ""
    apply_url: str = ""
    source: str = ""
    sources: list[str] = field(default_factory=list)
    source_urls: list[str] = field(default_factory=list)
    posted_at: str = ""
    deadline: str = ""
    ppo: str = ""
    ppo_details: str = ""
    is_paid: bool | None = None
    experience: str = ""
    category: str = ""
    status: str = "active"
    verification_status: str = "source_live"
    verification_note: str = ""
    first_seen_at: str = ""
    last_seen_at: str = ""
    content_hash: str = ""
    match_score: int = 0
    match_reasons: list[str] = field(default_factory=list)
    raw_json: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["skills_json"] = data.pop("skills")
        data["sources_json"] = data.pop("sources")
        data["source_urls_json"] = data.pop("source_urls")
        data["match_reasons_json"] = data.pop("match_reasons")
        data["raw_json"] = data.pop("raw_json")
        return data


@dataclass
class SourceResult:
    name: str
    jobs: list[RawJob] = field(default_factory=list)
    error: str = ""
    fetched_count: int = 0
    duration_seconds: float = 0.0
    status: str = "ok"

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "jobs": len(self.jobs),
            "error": self.error,
            "fetched_count": self.fetched_count,
            "duration_seconds": round(self.duration_seconds, 2),
            "status": self.status,
        }

from __future__ import annotations

from src.db import JobDatabase

from conftest import make_job


def test_upsert_and_stale_lifecycle(tmp_path):
    db = JobDatabase(tmp_path / "jobs.db")
    try:
        new_count, updated_count = db.upsert_jobs([make_job()])
        assert (new_count, updated_count) == (1, 0)

        assert len(db.get_recent_jobs()) == 1
        assert len(db.get_recent_jobs(include_stale=True)) == 1

        stale = db.mark_stale_jobs(seen_ids=[], successful_sources=["internshala"])
        assert stale == 1
        assert db.counts().get("stale") == 1
        assert db.get_recent_jobs() == []
        kept = db.get_recent_jobs(include_stale=True)
        assert len(kept) == 1
        assert kept[0]["status"] == "stale"
    finally:
        db.close()


def test_upsert_is_idempotent(tmp_path):
    db = JobDatabase(tmp_path / "jobs.db")
    try:
        db.upsert_jobs([make_job()])
        new_count, updated_count = db.upsert_jobs([make_job()])
        assert new_count == 0
        assert updated_count == 1
        assert db.counts().get("active") == 1
    finally:
        db.close()

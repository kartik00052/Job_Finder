from __future__ import annotations

from src.models import RawJob
from src.normalization import normalize_job_ex

from conftest import PROFILE


def make_raw(**overrides) -> RawJob:
    data = dict(
        source="internshala",
        source_job_id="1",
        title="Python Developer Intern",
        company="Acme",
        url="https://example.com/job/1",
        location="Noida",
        work_mode="onsite",
        employment_type="internship",
        description="Python and SQL internship with real projects.",
        skills=["Python"],
        stipend="10000",
        is_paid=True,
        posted_at="2026-12-12",
    )
    data.update(overrides)
    return RawJob(**data)


def test_valid_internship_is_kept():
    record, reason = normalize_job_ex(make_raw(), PROFILE)
    assert record is not None
    assert reason == ""
    assert record.city == "Noida"
    assert record.employment_type == "internship"


def test_missing_required_fields_reason():
    record, reason = normalize_job_ex(make_raw(company=""), PROFILE)
    assert record is None
    assert reason == "missing_required_fields"


def test_senior_role_is_rejected():
    record, reason = normalize_job_ex(make_raw(title="Senior Python Developer"), PROFILE)
    assert record is None
    assert reason == "non_tech_or_senior_title"


def test_unpaid_role_is_rejected():
    record, reason = normalize_job_ex(
        make_raw(description="Unpaid internship, no stipend.", stipend="", is_paid=None), PROFILE
    )
    assert record is None
    assert reason == "unpaid"


def test_non_ncr_onsite_is_rejected():
    record, reason = normalize_job_ex(make_raw(location="Pune", work_mode="onsite"), PROFILE)
    assert record is None
    assert reason == "location_not_relevant"


def test_remote_india_is_kept():
    record, reason = normalize_job_ex(
        make_raw(location="Remote (India)", work_mode="remote", description="Python internship open to India."),
        PROFILE,
    )
    assert record is not None
    assert reason == ""

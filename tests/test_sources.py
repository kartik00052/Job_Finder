from __future__ import annotations

import os

import pytest

from src.sources.hn_hiring import HnHiringSource


def test_hn_comment_parsing_extracts_fields():
    source = HnHiringSource()
    job = source._parse_comment(
        {
            "id": 123,
            "author": "alice",
            "created_at_i": 1_797_049_208,
            "text": "Acme Corp | Software Engineer | REMOTE (worldwide) | We build Python systems. Apply https://acme.test/jobs",
        }
    )
    assert job is not None
    assert job.company == "Acme Corp"
    assert job.title == "Software Engineer"
    assert "remote" in job.location.lower()
    assert job.url == "https://acme.test/jobs"


def test_hn_comment_rejects_non_tech_role():
    source = HnHiringSource()
    job = source._parse_comment(
        {
            "id": 124,
            "author": "bob",
            "created_at_i": 1_797_049_208,
            "text": "Acme Corp | Sales Manager | REMOTE (worldwide) | Sell things.",
        }
    )
    assert job is None


def test_hn_comment_rejects_role_list_and_senior_titles():
    source = HnHiringSource()
    job = source._parse_comment(
        {
            "id": 125,
            "author": "carol",
            "created_at_i": 1_797_049_208,
            "text": (
                "Global Development Incubator (GDI) | REMOTE (global; London hub preferred) | "
                "Head of Engineering, Head of Applied AI, Lead Full Stack Engineer"
            ),
        }
    )
    assert job is None


def test_hn_comment_rejects_non_ncr_onsite():
    source = HnHiringSource()
    job = source._parse_comment(
        {
            "id": 126,
            "author": "dave",
            "created_at_i": 1_797_049_208,
            "text": "Acme Corp | Software Engineer Intern | ONSITE (hybrid) | Build Python systems.",
        }
    )
    assert job is None


def test_hn_comment_rejects_swapped_company_role_format():
    source = HnHiringSource()
    job = source._parse_comment(
        {
            "id": 127,
            "author": "erin",
            "created_at_i": 1_797_049_208,
            "text": "Perry Street Software | Full-time | Remote (EU/LatAm/US) | Senior backend work.",
        }
    )
    assert job is None


@pytest.mark.integration
@pytest.mark.skipif(os.environ.get("RUN_INTEGRATION") != "1", reason="set RUN_INTEGRATION=1 to run live probes")
def test_new_sources_are_reachable_live():
    import asyncio

    from src.http_client import HttpClient
    from src.profile_manager import load_profile
    from src.sources import create_source

    async def probe() -> None:
        profile = load_profile()
        client = HttpClient()
        try:
            for name in ("remoteok", "weworkremotely", "himalayas", "hn_hiring"):
                jobs = await create_source(name).fetch(client, profile, 3)
                assert jobs is not None
        finally:
            await client.close()

    asyncio.run(probe())

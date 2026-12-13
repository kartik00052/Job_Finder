from __future__ import annotations

from src.dedupe import dedupe_jobs

from conftest import make_job


def test_dedupe_merges_sources_and_keeps_strongest_ppo():
    weaker = make_job(id="a", source="internshala", ppo="")
    conversion = make_job(id="b", source="unstop", ppo="conversion")
    merged = dedupe_jobs([weaker, conversion])
    assert len(merged) == 1
    assert merged[0].ppo == "conversion"
    assert set(merged[0].sources) == {"internshala", "unstop"}


def test_confirmed_outranks_conversion():
    conversion = make_job(id="a", ppo="conversion")
    confirmed = make_job(id="b", ppo="confirmed")
    merged = dedupe_jobs([conversion, confirmed])
    assert merged[0].ppo == "confirmed"

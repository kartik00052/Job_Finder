from __future__ import annotations

from src.matching import match_tier, score_job

from conftest import PROFILE, make_job


def test_match_tiers_follow_score_thresholds():
    assert match_tier(90) == "Excellent match"
    assert match_tier(70) == "Strong match"
    assert match_tier(55) == "Moderate match"
    assert match_tier(20) == "Weak match"


def test_conversion_ppo_is_scored_and_explained():
    job = score_job(make_job(ppo="conversion"), PROFILE)
    assert any("conversion" in reason.lower() for reason in job.match_reasons)


def test_batch_year_mismatch_is_penalised():
    matching = score_job(make_job(description="Open to 2026 and 2027 graduating batch only."), PROFILE)
    eligible = score_job(make_job(description="Open to the 2028 graduating batch."), PROFILE)
    assert any("Batch-year mismatch" in reason for reason in matching.match_reasons)
    assert any("includes 2028" in reason for reason in eligible.match_reasons)
    assert eligible.match_score > matching.match_score


def test_skill_gap_is_surfaced():
    job = score_job(make_job(skills=["Python", "PyTorch"]), PROFILE)
    assert any("PyTorch" in reason for reason in job.match_reasons)


def test_score_is_bounded():
    job = score_job(make_job(), PROFILE)
    assert 0 <= job.match_score <= 100

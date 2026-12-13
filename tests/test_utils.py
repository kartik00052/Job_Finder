from __future__ import annotations

from src.utils import (
    candidate_graduation_year,
    detect_ppo,
    parse_date,
    ppo_rank,
    years_mentioned,
)


def test_detect_ppo_levels():
    assert detect_ppo("Confirmed PPO after the internship")[0] == "confirmed"
    assert detect_ppo("High performers get a pre-placement offer conversion")[0] == "conversion"
    assert detect_ppo("PPO possible based on performance")[0] == "mentioned"
    assert detect_ppo("Build dashboards in Python")[0] == ""


def test_ppo_rank_orders_levels():
    assert ppo_rank("confirmed") > ppo_rank("conversion") > ppo_rank("mentioned") > ppo_rank("")


def test_parse_date_handles_rss_and_epoch():
    assert parse_date("Wed, 18 Nov 2026 00:12:31 +0000") == "2026-11-18"
    assert parse_date(1_797_049_208) == "2026-12-12"
    assert parse_date("2026-12-12T04:20:08+00:00") == "2026-12-12"


def test_years_mentioned_filters_range():
    assert years_mentioned("batch of 2026, 2027 and 2028") == {2026, 2027, 2028}


def test_candidate_graduation_year_supports_dict_and_list():
    assert candidate_graduation_year({"education": {"graduation_year": 2028}}) == 2028
    assert candidate_graduation_year({"education": [{"end_date": "2027-09"}]}) == 2027

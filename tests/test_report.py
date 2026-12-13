from __future__ import annotations

from src.matching import score_job
from src.report import render_report

from conftest import PROFILE, job_to_row, make_job


def test_report_renders_active_and_stale_with_reconciliation(tmp_path):
    active = score_job(make_job(id="active", status="active"), PROFILE)
    stale = score_job(make_job(id="stale", status="stale", ppo="conversion", title="Data Science Intern"), PROFILE)
    output = tmp_path / "dashboard.html"
    path = render_report([job_to_row(active), job_to_row(stale)], {"total": 1, "max_score": 90, "avg_score": 70, "sources": {"internshala": 1}}, PROFILE, None, output)
    html = path.read_text(encoding="utf-8")
    assert "1 active · 1 closed/stale" in html
    assert 'data-status="stale"' in html
    assert "Dashboard reconciliation" in html
    assert "Full-time conversion mentioned" in html
    assert "rows rendered" in html

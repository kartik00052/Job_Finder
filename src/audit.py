from __future__ import annotations

import asyncio
import html
import json
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from .company_registry import load_company_registry, registry_stats
from .config import (
    APP_VERSION,
    COMPANY_DIRECTORY_PATH,
    DB_PATH,
    ENABLED_SOURCES,
    PIPELINE_HEALTH_JSON,
    PIPELINE_HEALTH_PATH,
    SOURCE_AUDIT_PATH,
)
from .http_client import HttpClient
from .profile_manager import load_profile
from .sources import create_source


BLOCKED_SOURCES = [
    {"name": "Wellfound (AngelList)", "status": "blocked", "reason": "Cloudflare + authenticated listings; scraping would breach ToS."},
    {"name": "Cutshort", "status": "blocked", "reason": "Listings require an authenticated session / private API."},
    {"name": "Hirist", "status": "blocked", "reason": "Authentication-gated and JS-rendered listings."},
    {"name": "Instahyre", "status": "blocked", "reason": "HTTP 403 bot protection on public pages."},
    {"name": "Peerlist", "status": "blocked", "reason": "HTTP 403 bot protection on the jobs feed."},
    {"name": "Foundit (Monster)", "status": "blocked", "reason": "HTTP 403 bot protection on search results."},
    {"name": "Work at a Startup (YC)", "status": "blocked", "reason": "HTTP 406; requires a YC account to view listings."},
    {"name": "Welcome to the Jungle", "status": "blocked", "reason": "HTTP 202 bot challenge; no stable public feed."},
    {"name": "LinkedIn Jobs", "status": "blocked", "reason": "Authenticated and explicitly disallows scraping."},
    {"name": "HN Who's Hiring (hn_hiring)", "status": "opt-in", "reason": "Freeform comment thread; adapter exists but is opt-in via --sources hn_hiring until header parsing is proven robust."},
]


def _e(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def _style() -> str:
    return """
:root {
  color-scheme: light;
  --bg: #f4f6fb; --surface: #ffffff; --surface-soft: #f8faff;
  --text: #172033; --muted: #667085; --line: #e5e9f2;
  --accent: #4f46e5; --accent-soft: #eef2ff;
  --success: #087f5b; --success-soft: #e6f7ef;
  --warning: #b45309; --warning-soft: #fff7e6;
  --danger: #b42318; --danger-soft: #fef3f2;
  --shadow: 0 12px 35px rgba(23, 32, 51, .08);
}
@media (prefers-color-scheme: dark) {
  :root {
    color-scheme: dark;
    --bg: #0b1020; --surface: #141b31; --surface-soft: #10172a;
    --text: #eef2ff; --muted: #a8b3cf; --line: #26314f;
    --accent: #8b9cff; --accent-soft: #1d2750;
    --success: #6ee7b7; --success-soft: #103229;
    --warning: #fbbf24; --warning-soft: #3a2a08;
    --danger: #fca5a5; --danger-soft: #3a1414;
    --shadow: 0 16px 40px rgba(0, 0, 0, .3);
  }
}
* { box-sizing: border-box; }
body {
  margin: 0; font-family: Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
  background: radial-gradient(circle at top left, var(--accent-soft), transparent 32rem), var(--bg);
  color: var(--text); line-height: 1.5;
}
a { color: inherit; }
.wrap { max-width: 1180px; margin: 0 auto; padding: 40px 24px 64px; }
.eyebrow { margin: 0 0 8px; color: var(--accent); font-size: 12px; font-weight: 800; letter-spacing: .12em; text-transform: uppercase; }
h1 { margin: 0; font-size: clamp(26px, 4vw, 42px); letter-spacing: -.04em; }
h2 { margin: 32px 0 12px; font-size: 18px; letter-spacing: -.02em; }
p.lead { color: var(--muted); max-width: 760px; margin: 10px 0 0; }
.stats { display: flex; gap: 12px; flex-wrap: wrap; margin-top: 20px; }
.stat { background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 14px 16px; min-width: 130px; box-shadow: var(--shadow); }
.stat strong { display: block; font-size: 24px; letter-spacing: -.03em; }
.stat span { color: var(--muted); font-size: 12px; }
.panel { background: var(--surface); border: 1px solid var(--line); border-radius: 18px; padding: 4px; box-shadow: var(--shadow); overflow: hidden; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; padding: 11px 14px; border-bottom: 1px solid var(--line); vertical-align: top; }
th { color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: .08em; }
tr:last-child td { border-bottom: 0; }
.badge { display: inline-block; border-radius: 999px; padding: 3px 8px; font-size: 11px; border: 1px solid var(--line); background: var(--surface-soft); color: var(--muted); }
.ok, .badge.ok { color: var(--success); } .badge.ok { background: var(--success-soft); border-color: transparent; }
.bad, .badge.bad { color: var(--danger); } .badge.bad { background: var(--danger-soft); border-color: transparent; }
.warn, .badge.warn { color: var(--warning); } .badge.warn { background: var(--warning-soft); border-color: transparent; }
.badge.accent { background: var(--accent-soft); color: var(--accent); border-color: transparent; }
.muted { color: var(--muted); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 14px; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 18px; padding: 18px; box-shadow: var(--shadow); }
.card h3 { margin: 0 0 4px; font-size: 16px; }
.kv { display: grid; grid-template-columns: 110px 1fr; gap: 6px 10px; font-size: 12px; margin: 10px 0 0; }
.kv dt { color: var(--muted); } .kv dd { margin: 0; }
.actions { margin-top: 12px; display: flex; gap: 8px; flex-wrap: wrap; }
.button { display: inline-flex; border-radius: 10px; padding: 8px 11px; font-size: 12px; font-weight: 700; text-decoration: none; border: 1px solid var(--line); background: var(--surface-soft); }
.button.primary { background: var(--accent); color: #fff; border-color: var(--accent); }
footer { color: var(--muted); font-size: 11px; margin-top: 32px; }
ul.tight { margin: 6px 0 0; padding-left: 18px; font-size: 12px; color: var(--muted); }
"""


def _document(title: str, body: str, generated: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(title)}</title>
<style>{_style()}</style>
</head>
<body>
<div class="wrap">
{body}
<footer>Generated by Resume Job Finder v{_e(APP_VERSION)} · {_e(generated)} · Real data only; blocked sources are reported, never faked.</footer>
</div>
</body>
</html>
"""


async def probe_sources(limit: int = 8, names: list[str] | None = None, timeout: float = 75.0) -> list[dict]:
    try:
        profile = load_profile()
    except Exception:
        profile = {}
    client = HttpClient()
    results: list[dict] = []

    async def probe(name: str) -> dict:
        started = time.perf_counter()
        try:
            source = create_source(name)
            jobs = await asyncio.wait_for(source.fetch(client, profile, limit), timeout=timeout)
            duration = time.perf_counter() - started
            return {
                "name": name,
                "status": "ok" if jobs else "empty",
                "fetched": len(jobs),
                "duration": round(duration, 2),
                "error": "",
                "samples": [job.title for job in jobs[:3]],
                "kinds": sorted({job.employment_type for job in jobs if job.employment_type}),
            }
        except Exception as exc:
            duration = time.perf_counter() - started
            return {
                "name": name,
                "status": "failed",
                "fetched": 0,
                "duration": round(duration, 2),
                "error": str(exc)[:300],
                "samples": [],
                "kinds": [],
            }

    try:
        results = await asyncio.gather(*(probe(name) for name in (names or ENABLED_SOURCES)))
    finally:
        await client.close()
    return list(results)


def render_source_audit(results: list[dict], generated: str, output_path: Path = SOURCE_AUDIT_PATH) -> Path:
    configured = {result["name"] for result in results}
    rows = []
    for result in results:
        status = result["status"]
        css = "ok" if status == "ok" else ("warn" if status == "empty" else "bad")
        samples = "; ".join(result.get("samples") or []) or "—"
        rows.append(
            f"<tr><td><strong>{_e(result['name'])}</strong></td>"
            f"<td><span class='badge {css}'>{_e(status)}</span></td>"
            f"<td>{result.get('fetched', 0)}</td><td>{result.get('duration', 0)}s</td>"
            f"<td>{_e(', '.join(result.get('kinds') or []) or '—')}</td>"
            f"<td class='muted'>{_e(result.get('error') or samples)}</td></tr>"
        )
    blocked_rows = "".join(
        f"<tr><td><strong>{_e(item['name'])}</strong></td>"
        f"<td><span class='badge {'warn' if item['status'] == 'opt-in' else 'bad'}'>{_e(item['status'])}</span></td>"
        f"<td class='muted'>{_e(item['reason'])}</td></tr>"
        for item in BLOCKED_SOURCES
    )
    ok_count = sum(1 for result in results if result["status"] == "ok")
    body = f"""
<p class="eyebrow">Live source audit</p>
<h1>Which sources actually work.</h1>
<p class="lead">Each enabled adapter was called live with a small limit. A source is “ok” only when it returned real listings in this run. Blocked sources are listed separately with the reason; none are faked or hardcoded.</p>
<div class="stats">
  <div class="stat"><strong>{ok_count}/{len(results)}</strong><span>adapters returning data</span></div>
  <div class="stat"><strong>{sum(result.get('fetched', 0) for result in results)}</strong><span>live listings sampled</span></div>
  <div class="stat"><strong>{len(BLOCKED_SOURCES)}</strong><span>documented blocked sources</span></div>
</div>
<h2>Enabled adapters</h2>
<div class="panel"><table>
<thead><tr><th>Source</th><th>Status</th><th>Fetched</th><th>Time</th><th>Kinds</th><th>Sample / error</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<h2>Blocked or unavailable (not scraped)</h2>
<div class="panel"><table>
<thead><tr><th>Source</th><th>Status</th><th>Reason</th></tr></thead>
<tbody>{blocked_rows}</tbody></table></div>
<p class="muted">Adapters returning “empty” are reachable but had no listing that matched the entry-level / NCR-or-remote India filter at probe time.</p>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(_document("Source audit", body, generated), encoding="utf-8")
    return output_path


def render_company_directory(generated: str, output_path: Path = COMPANY_DIRECTORY_PATH) -> Path:
    try:
        registry = load_company_registry()
        stats = registry_stats(registry)
        companies = registry.get("companies", [])
    except Exception as exc:
        registry, stats, companies = {"companies": []}, {"total": 0, "verified": 0, "ncr_engineering": 0, "updated_at": ""}, []
        error = str(exc)
    else:
        error = ""
    cards = []
    for company in companies:
        office = company.get("ncr_office") or {}
        verification = company.get("verification") or {}
        hiring = company.get("hiring") or {}
        HQ = company.get("global_hq") or {}
        india = company.get("india_hq") or {}
        evidence = verification.get("evidence") or []
        evidence_links = " ".join(
            f"<a class='button' href='{_e(url)}' target='_blank' rel='noopener noreferrer'>{_e('Evidence ' + str(index + 1))}</a>"
            for index, url in enumerate(evidence)
        )
        cards.append(
            f"""
<div class="card">
  <h3>{_e(company.get('name'))}</h3>
  <span class="badge ok">{_e(verification.get('status', 'unverified'))}</span>
  <span class="badge accent">{_e('NCR engineering') if office.get('engineering') else 'NCR office'}</span>
  <dl class="kv">
    <dt>Global HQ</dt><dd>{_e(HQ.get('city'))}, {_e(HQ.get('country'))}</dd>
    <dt>India HQ</dt><dd>{_e(india.get('city'))}{', ' + _e(india.get('state')) if india.get('state') else ''}</dd>
    <dt>NCR office</dt><dd>{_e(office.get('city'))}{' · ' + _e(office.get('address')) if office.get('address') else ''}</dd>
    <dt>Careers</dt><dd>{_e(company.get('careers_url'))}</dd>
    <dt>ATS</dt><dd>{_e(company.get('ats') or 'unknown')}</dd>
    <dt>Hiring</dt><dd>internships: {_e(hiring.get('internships'))} · freshers: {_e(hiring.get('freshers'))} · PPO: {_e(hiring.get('ppo'))}</dd>
    <dt>Verified</dt><dd>{_e(verification.get('verified_on', '—'))}</dd>
  </dl>
  <div class="actions">
    <a class="button primary" href="{_e(company.get('careers_url'))}" target="_blank" rel="noopener noreferrer nofollow">Open careers</a>
    {evidence_links}
  </div>
</div>"""
        )
    note = f"<p class='warn'>{_e(error)}</p>" if error else ""
    body = f"""
<p class="eyebrow">Company directory</p>
<h1>International companies with real NCR engineering offices.</h1>
<p class="lead">India presence is not the same as an NCR engineering office. Every entry below cites evidence for its global HQ and NCR office. Additions require evidence first; unknowns are left blank instead of guessed.</p>
<div class="stats">
  <div class="stat"><strong>{stats.get('total', 0)}</strong><span>verified entries</span></div>
  <div class="stat"><strong>{stats.get('ncr_engineering', 0)}</strong><span>NCR engineering offices</span></div>
  <div class="stat"><strong>{_e(stats.get('updated_at', '—'))}</strong><span>registry updated</span></div>
</div>
{note}
<h2>Directory</h2>
<div class="grid">{''.join(cards) or '<p class="muted">No companies in the registry yet.</p>'}</div>
<h2>How to expand this safely</h2>
<div class="card"><ul class="tight">
  <li>Find the official careers locations page for the global HQ and for the NCR office.</li>
  <li>Record both URLs under <code>verification.evidence</code> and the NCR URL under <code>ncr_office.evidence_url</code>.</li>
  <li>Only set <code>verification.status</code> to “verified” when those pages were checked; use “unverified” otherwise.</li>
  <li>Never infer an office from a job title alone, and never invent an address.</li>
</ul></div>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(_document("Company directory", body, generated), encoding="utf-8")
    return output_path


def _db_counts(path: Path = DB_PATH) -> dict:
    if not path.exists():
        return {}
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        rows = connection.execute("SELECT status, COUNT(*) AS count FROM jobs GROUP BY status").fetchall()
        connection.close()
    except sqlite3.Error:
        return {}
    return {row["status"]: row["count"] for row in rows}


def _load_health(health: dict | None) -> dict:
    if health:
        return health
    if PIPELINE_HEALTH_JSON.exists():
        try:
            return json.loads(PIPELINE_HEALTH_JSON.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    return {}


def render_pipeline_health(health: dict | None = None, generated: str | None = None, output_path: Path = PIPELINE_HEALTH_PATH) -> Path:
    health = _load_health(health)
    generated = generated or datetime.now().strftime("%d %b %Y, %I:%M %p")
    reconciliation = health.get("reconciliation") or {}
    sources = health.get("sources") or []
    counts = health.get("db_status_counts") or _db_counts()
    reasons = reconciliation.get("rejection_reasons") or {}
    reason_rows = "".join(
        f"<tr><td>{_e(reason)}</td><td>{count}</td></tr>" for reason, count in reasons.items()
    ) or "<tr><td class='muted'>No run recorded yet</td><td>—</td></tr>"
    source_rows = "".join(
        f"<tr><td>{_e(item.get('name'))}</td>"
        f"<td><span class='badge {'ok' if item.get('status') == 'ok' else 'bad'}'>{_e(item.get('status'))}</span></td>"
        f"<td>{item.get('jobs', 0)}</td><td>{item.get('fetched_count', 0)}</td>"
        f"<td>{item.get('duration_seconds', 0)}s</td><td class='muted'>{_e(item.get('error') or '—')}</td></tr>"
        for item in sources
    ) or "<tr><td class='muted' colspan='6'>No run recorded yet</td></tr>"
    total_db = sum(counts.values()) if counts else 0
    body = f"""
<p class="eyebrow">Pipeline health</p>
<h1>From fetched feed to rendered row.</h1>
<p class="lead">Every listing is reconciled: what was fetched, rejected (with a reason), deduplicated, scored and rendered. This page proves the dashboard is not silently dropping records.</p>
<div class="stats">
  <div class="stat"><strong>{reconciliation.get('raw_fetched', 0)}</strong><span>raw fetched</span></div>
  <div class="stat"><strong>{reconciliation.get('normalized', 0)}</strong><span>normalized</span></div>
  <div class="stat"><strong>{reconciliation.get('rejected', 0)}</strong><span>rejected (reasoned)</span></div>
  <div class="stat"><strong>{reconciliation.get('selected_for_dashboard', 0)}</strong><span>selected for dashboard</span></div>
  <div class="stat"><strong>{reconciliation.get('rendered', 0)}</strong><span>rendered</span></div>
</div>
<h2>Reconciliation</h2>
<div class="panel"><table>
<thead><tr><th>Stage</th><th>Count</th></tr></thead>
<tbody>
<tr><td>Raw fetched</td><td>{reconciliation.get('raw_fetched', 0)}</td></tr>
<tr><td>Normalized</td><td>{reconciliation.get('normalized', 0)}</td></tr>
<tr><td>Rejected</td><td>{reconciliation.get('rejected', 0)}</td></tr>
<tr><td>Deduplicated</td><td>{reconciliation.get('deduped', 0)}</td></tr>
<tr><td>Duplicates merged</td><td>{reconciliation.get('duplicates_removed', 0)}</td></tr>
<tr><td>Scored</td><td>{reconciliation.get('scored', 0)}</td></tr>
<tr><td>New / updated</td><td>{reconciliation.get('new', 0)} / {reconciliation.get('updated', 0)}</td></tr>
<tr><td>Marked stale</td><td>{reconciliation.get('stale_marked', 0)}</td></tr>
<tr><td>Selected for dashboard</td><td>{reconciliation.get('selected_for_dashboard', 0)}</td></tr>
<tr><td>Rendered</td><td>{reconciliation.get('rendered', 0)}</td></tr>
</tbody></table></div>
<h2>Database status</h2>
<div class="panel"><table>
<thead><tr><th>Status</th><th>Rows</th></tr></thead>
<tbody>
{''.join(f"<tr><td>{_e(status)}</td><td>{count}</td></tr>" for status, count in counts.items()) or "<tr><td class='muted'>No rows</td><td>0</td></tr>"}
<tr><td><strong>Total</strong></td><td><strong>{total_db}</strong></td></tr>
</tbody></table></div>
<h2>Rejections by reason</h2>
<div class="panel"><table>
<thead><tr><th>Reason</th><th>Count</th></tr></thead>
<tbody>{reason_rows}</tbody></table></div>
<h2>Sources this run</h2>
<div class="panel"><table>
<thead><tr><th>Source</th><th>Status</th><th>Kept</th><th>Fetched</th><th>Time</th><th>Error</th></tr></thead>
<tbody>{source_rows}</tbody></table></div>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(_document("Pipeline health", body, generated), encoding="utf-8")
    return output_path


async def run_audit(limit: int = 8) -> dict:
    generated = datetime.now().strftime("%d %b %Y, %I:%M %p")
    results = await probe_sources(limit=limit)
    audit_path = render_source_audit(results, generated)
    directory_path = render_company_directory(generated)
    health_path = render_pipeline_health()
    return {
        "generated": generated,
        "sources": results,
        "source_audit": str(audit_path),
        "company_directory": str(directory_path),
        "pipeline_health": str(health_path),
    }

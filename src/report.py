from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import APP_VERSION, NCR_CITIES, PPO_LEVELS, REPORT_PATH
from .matching import match_tier
from .utils import days_since, truncate


SOURCE_LABELS = {
    "internshala": "Internshala",
    "interndoor": "Interndoor",
    "unstop": "Unstop",
    "hasjob": "Hasjob",
    "ats": "Official ATS",
    "community_sarthz": "Community feed · Sarthz",
    "community_fresherflow": "Community feed · FresherFlow",
    "community_tivrin": "Community feed · Tivrin",
    "remoteok": "RemoteOK",
    "weworkremotely": "We Work Remotely",
    "himalayas": "Himalayas",
    "hn_hiring": "HN Who's Hiring",
}


def render_report(
    jobs: list[dict],
    stats: dict,
    profile: dict,
    run_info: dict | None = None,
    output_path: Path = REPORT_PATH,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    generated = datetime.now().strftime("%d %b %Y, %I:%M %p")
    source_options = "".join(
        f'<option value="{_e(source)}">{_e(SOURCE_LABELS.get(source, source))} ({count})</option>'
        for source, count in stats.get("sources", {}).items()
    )
    cards = "\n".join(_card(job) for job in jobs)
    recon = _reconciliation(jobs)
    source_health = _source_health(run_info)
    status_options = (
        f'<option value="">All statuses ({recon["total"]})</option>'
        f'<option value="active">Active ({recon["active"]})</option>'
        f'<option value="stale">Closed / stale ({recon["stale"]})</option>'
    )
    latest_run_text = "No run recorded yet"
    if run_info:
        latest_run_text = (
            f"{run_info.get('new_jobs', 0)} new · {run_info.get('updated_jobs', 0)} refreshed · "
            f"{run_info.get('finished_at', run_info.get('started_at', ''))}"
        )

    document = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(profile.get('name', 'Candidate'))} · Job Matches</title>
<style>
:root {{
  color-scheme: light;
  --bg: #f4f6fb;
  --surface: #ffffff;
  --surface-soft: #f8faff;
  --text: #172033;
  --muted: #667085;
  --line: #e5e9f2;
  --accent: #4f46e5;
  --accent-soft: #eef2ff;
  --success: #087f5b;
  --success-soft: #e6f7ef;
  --warning: #b45309;
  --warning-soft: #fff7e6;
  --danger: #b42318;
  --shadow: 0 12px 35px rgba(23, 32, 51, .08);
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    color-scheme: dark;
    --bg: #0b1020;
    --surface: #141b31;
    --surface-soft: #10172a;
    --text: #eef2ff;
    --muted: #a8b3cf;
    --line: #26314f;
    --accent: #8b9cff;
    --accent-soft: #1d2750;
    --success: #6ee7b7;
    --success-soft: #103229;
    --warning: #fbbf24;
    --warning-soft: #3a2a08;
    --danger: #fca5a5;
    --shadow: 0 16px 40px rgba(0, 0, 0, .3);
  }}
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  background: radial-gradient(circle at top left, var(--accent-soft), transparent 32rem), var(--bg);
  color: var(--text);
  line-height: 1.5;
}}
a {{ color: inherit; }}
.hero {{
  max-width: 1240px; margin: 0 auto; padding: 44px 24px 24px;
  display: flex; justify-content: space-between; gap: 32px; align-items: flex-end;
}}
.eyebrow {{ margin: 0 0 8px; color: var(--accent); font-size: 12px; font-weight: 800; letter-spacing: .12em; text-transform: uppercase; }}
h1 {{ margin: 0; font-size: clamp(28px, 4vw, 46px); line-height: 1.08; letter-spacing: -.04em; }}
.hero p {{ margin: 10px 0 0; color: var(--muted); max-width: 720px; }}
.hero-stats {{ display: flex; gap: 12px; flex-wrap: wrap; justify-content: flex-end; }}
.stat {{ background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 14px 16px; min-width: 112px; box-shadow: var(--shadow); }}
.stat strong {{ display: block; font-size: 24px; letter-spacing: -.03em; }}
.stat span {{ color: var(--muted); font-size: 12px; }}
main {{ max-width: 1240px; margin: 0 auto; padding: 8px 24px 64px; }}
.toolbar {{
  position: sticky; top: 12px; z-index: 10; background: color-mix(in srgb, var(--surface) 92%, transparent);
  backdrop-filter: blur(14px); border: 1px solid var(--line); border-radius: 18px;
  padding: 12px; display: grid; grid-template-columns: minmax(220px, 1fr) repeat(5, minmax(110px, auto));
  gap: 10px; box-shadow: var(--shadow); margin: 8px 0 20px;
}}
.toolbar input, .toolbar select {{
  width: 100%; border: 1px solid var(--line); background: var(--surface-soft); color: var(--text);
  border-radius: 12px; padding: 11px 12px; font: inherit; outline: none;
}}
.toolbar input:focus, .toolbar select:focus {{ border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }}
.result-line {{ display: flex; justify-content: space-between; gap: 12px; align-items: center; margin: 0 2px 14px; color: var(--muted); font-size: 13px; }}
.grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 14px; }}
.job {{
  background: var(--surface); border: 1px solid var(--line); border-radius: 20px; padding: 18px;
  box-shadow: var(--shadow); display: flex; flex-direction: column; gap: 12px; min-height: 100%;
  transition: transform .15s ease, border-color .15s ease;
}}
.job:hover {{ transform: translateY(-2px); border-color: color-mix(in srgb, var(--accent) 40%, var(--line)); }}
.job-top {{ display: flex; gap: 12px; align-items: flex-start; }}
.score {{
  width: 58px; height: 58px; border-radius: 18px; display: grid; place-items: center; flex: 0 0 auto;
  background: var(--accent-soft); color: var(--accent); font-weight: 900; font-size: 20px;
}}
.score.high {{ background: var(--success-soft); color: var(--success); }}
.score.mid {{ background: var(--warning-soft); color: var(--warning); }}
.job h2 {{ margin: 0; font-size: 17px; line-height: 1.25; letter-spacing: -.015em; }}
.job h2 a {{ text-decoration: none; }}
.job h2 a:hover {{ color: var(--accent); }}
.company {{ margin: 4px 0 0; color: var(--muted); font-size: 13px; }}
.badges, .chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.badge, .chip {{ border: 1px solid var(--line); background: var(--surface-soft); border-radius: 999px; padding: 4px 8px; font-size: 11px; color: var(--muted); }}
.badge.good {{ color: var(--success); background: var(--success-soft); border-color: transparent; }}
.badge.warn {{ color: var(--warning); background: var(--warning-soft); border-color: transparent; }}
.badge.accent {{ color: var(--accent); background: var(--accent-soft); border-color: transparent; }}
.desc {{ margin: 0; color: var(--muted); font-size: 13px; }}
.reasons {{ margin: 0; padding: 0; list-style: none; display: grid; gap: 4px; }}
.reasons li {{ color: var(--muted); font-size: 12px; }}
.reasons li::before {{ content: "✓"; color: var(--success); font-weight: 900; margin-right: 6px; }}
.actions {{ margin-top: auto; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; padding-top: 4px; }}
.button {{ display: inline-flex; align-items: center; justify-content: center; border-radius: 11px; padding: 9px 13px; text-decoration: none; font-weight: 700; font-size: 12px; border: 1px solid var(--line); }}
.button.primary {{ background: var(--accent); color: white; border-color: var(--accent); }}
.button.secondary {{ background: var(--surface-soft); color: var(--text); }}
.posted {{ color: var(--muted); font-size: 11px; margin-left: auto; }}
.empty {{ padding: 60px 20px; text-align: center; color: var(--muted); border: 1px dashed var(--line); border-radius: 18px; }}
.notes {{ margin-top: 28px; display: grid; grid-template-columns: 1.2fr .8fr; gap: 14px; }}
.panel {{ background: var(--surface); border: 1px solid var(--line); border-radius: 18px; padding: 18px; box-shadow: var(--shadow); }}
.panel h3 {{ margin: 0 0 10px; font-size: 15px; }}
.panel p, .panel li {{ color: var(--muted); font-size: 12px; }}
.panel ul {{ margin: 8px 0 0; padding-left: 18px; }}
.health {{ display: grid; gap: 8px; }}
.health-row {{ display: flex; justify-content: space-between; gap: 12px; border-bottom: 1px solid var(--line); padding-bottom: 8px; font-size: 12px; }}
.health-row:last-child {{ border-bottom: 0; padding-bottom: 0; }}
.ok {{ color: var(--success); }} .failed {{ color: var(--danger); }}
footer {{ max-width: 1240px; margin: 0 auto; padding: 0 24px 36px; color: var(--muted); font-size: 11px; }}
@media (max-width: 900px) {{
  .hero {{ flex-direction: column; align-items: flex-start; }}
  .hero-stats {{ justify-content: flex-start; }}
  .toolbar {{ grid-template-columns: 1fr 1fr; position: static; }}
  .toolbar input {{ grid-column: 1 / -1; }}
  .notes {{ grid-template-columns: 1fr; }}
}}
@media (max-width: 560px) {{
  .hero, main, footer {{ padding-left: 14px; padding-right: 14px; }}
  .toolbar {{ grid-template-columns: 1fr; }}
  .grid {{ grid-template-columns: 1fr; }}
}}
</style>
</head>
<body>
<header class="hero">
  <div>
    <p class="eyebrow">Resume-targeted opportunity radar</p>
    <h1>Jobs & internships worth opening.</h1>
    <p>Matched to {_e(profile.get('name', 'your profile'))} · {_e(profile.get('location', ''))} · {_e(generated)}</p>
  </div>
  <div class="hero-stats">
    <div class="stat"><strong>{stats.get('total', 0)}</strong><span>recent matches</span></div>
    <div class="stat"><strong>{stats.get('max_score', 0)}</strong><span>top score</span></div>
    <div class="stat"><strong>{stats.get('avg_score', 0)}</strong><span>average score</span></div>
    <div class="stat"><strong>{recon['stale']}</strong><span>closed / stale</span></div>
  </div>
</header>
<main>
  <section class="toolbar" aria-label="Filters">
    <input id="search" type="search" placeholder="Search title, company, skill, city…" autocomplete="off">
    <select id="source"><option value="">All sources</option>{source_options}</select>
    <select id="mode"><option value="">All modes</option><option value="onsite">On-site</option><option value="hybrid">Hybrid</option><option value="remote">Remote</option></select>
    <select id="score"><option value="0">Any score</option><option value="50">50+</option><option value="60">60+</option><option value="70">70+</option><option value="80">80+</option></select>
    <select id="status">{status_options}</select>
    <select id="sort"><option value="score">Best match</option><option value="recent">Newest</option></select>
  </section>
  <div class="result-line"><span><strong id="visible-count">{len(jobs)}</strong> of {recon['total']} rendered · {recon['active']} active · {recon['stale']} closed/stale</span><span>{_e(latest_run_text)}</span></div>
  <section id="jobs" class="grid">
    {cards}
  </section>
  <div id="empty" class="empty" hidden>No results match these filters. Try clearing the search or lowering the score.</div>

  <section class="notes">
    <div class="panel">
      <h3>How this list was built</h3>
      <p>Listings are pulled from live public feeds and official company ATS boards. Each row is deduplicated, filtered for paid/entry-level relevance, then scored against the resume. Scores are a prioritisation aid, not a hiring prediction.</p>
      <ul>
        <li><strong>PPO:</strong> “confirmed” is an explicit guarantee; “conversion” is a full-time conversion/offer mention; “mentioned” is unverified. None are guarantees.</li>
        <li><strong>Status:</strong> “closed / stale” rows are retained for history and clearly labelled; use the status filter to hide them if you prefer.</li>
        <li><strong>Pay:</strong> “not disclosed” means the source did not provide a stipend/salary. It does not mean unpaid.</li>
        <li><strong>Deadlines and links:</strong> always confirm on the employer page; listings can close or change.</li>
        <li><strong>Verification:</strong> “source-live” means the listing appeared in the source feed during this run. It is not an individual employer confirmation.</li>
      </ul>
    </div>
    <div class="panel">
      <h3>Source health</h3>
      <div class="health">
        <div class="health-row"><span>Dashboard reconciliation</span><span class="ok">{recon['active']} active + {recon['stale']} stale = {recon['total']} rendered</span></div>
        {source_health}
      </div>
    </div>
  </section>
</main>
<footer>
  Generated by Resume Job Finder v{_e(APP_VERSION)} · {_e(generated)} · {len(jobs)} rows rendered ({recon['active']} active, {recon['stale']} closed/stale). Keep applications human-reviewed.
</footer>
<script>
const cards = Array.from(document.querySelectorAll('.job'));
const search = document.getElementById('search');
const source = document.getElementById('source');
const mode = document.getElementById('mode');
const score = document.getElementById('score');
const status = document.getElementById('status');
const sort = document.getElementById('sort');
const visibleCount = document.getElementById('visible-count');
const empty = document.getElementById('empty');
const jobsEl = document.getElementById('jobs');

function applyFilters() {{
  const q = search.value.trim().toLowerCase();
  const sourceValue = source.value;
  const modeValue = mode.value;
  const minScore = Number(score.value || 0);
  const statusValue = status.value;
  let visible = 0;
  cards.forEach(card => {{
    const matchesQuery = !q || card.dataset.search.includes(q);
    const matchesSource = !sourceValue || card.dataset.source === sourceValue;
    const matchesMode = !modeValue || card.dataset.mode === modeValue;
    const matchesScore = Number(card.dataset.score || 0) >= minScore;
    const matchesStatus = !statusValue || card.dataset.status === statusValue;
    const show = matchesQuery && matchesSource && matchesMode && matchesScore && matchesStatus;
    card.hidden = !show;
    if (show) visible += 1;
  }});
  visibleCount.textContent = visible;
  empty.hidden = visible !== 0;
}}
function sortCards() {{
  const byScore = sort.value === 'score';
  const sorted = [...cards].sort((a, b) => {{
    if (byScore) return Number(b.dataset.score) - Number(a.dataset.score);
    return (b.dataset.posted || '').localeCompare(a.dataset.posted || '');
  }});
  sorted.forEach(card => jobsEl.appendChild(card));
}}
[search, source, mode, score, status].forEach(el => el.addEventListener('input', applyFilters));
sort.addEventListener('change', sortCards);
applyFilters();
</script>
</body>
</html>
"""
    output_path.write_text(document, encoding="utf-8")
    return output_path


def _card(job: dict) -> str:
    score = int(job.get("match_score") or 0)
    score_class = "high" if score >= 75 else ("mid" if score >= 55 else "")
    title = _e(job.get("title") or "Untitled role")
    company = _e(job.get("company") or "Unknown company")
    location = _e(job.get("location") or job.get("city") or "Location not listed")
    url = job.get("url") or ""
    apply_url = job.get("apply_url") or url
    source = job.get("source") or ""
    sources = job.get("sources") or [source]
    source_label = " + ".join(SOURCE_LABELS.get(item, item) for item in sources if item)
    mode = (job.get("work_mode") or "unknown").title()
    employment = (job.get("employment_type") or "").replace("_", " ").title()
    stipend = job.get("stipend") or job.get("salary") or ""
    if not stipend and job.get("is_paid") is None:
        stipend = "Pay not disclosed"
    elif not stipend and job.get("is_paid") is True:
        stipend = "Paid · amount not listed"
    ppo = job.get("ppo") or ""
    ppo_label = PPO_LEVELS.get(ppo, "") if ppo else ""
    status = job.get("status") or "active"
    tier = match_tier(score)
    first_seen_days = days_since(job.get("first_seen_at") or "")
    is_new = first_seen_days is not None and first_seen_days <= 3
    posted = _format_posted(job)
    skills = job.get("skills") or []
    chips = "".join(f'<span class="chip">{_e(skill)}</span>' for skill in skills[:8])
    reasons = "".join(f"<li>{_e(reason)}</li>" for reason in (job.get("match_reasons") or [])[:6])
    description = truncate(job.get("description") or "", 260)
    if not description:
        description = "No description was supplied by the source. Open the listing for details."
    search_text = " ".join(
        str(part or "")
        for part in (
            job.get("title"),
            job.get("company"),
            job.get("location"),
            job.get("city"),
            " ".join(skills),
            description,
        )
    ).lower()

    badges = [
        f'<span class="badge accent">{_e(source_label or "Source")}</span>',
        f'<span class="badge">{_e(tier)}</span>',
        f'<span class="badge">{_e(mode)}</span>',
        f'<span class="badge">{_e(employment or "Role")}</span>',
    ]
    if is_new:
        badges.append('<span class="badge good">NEW</span>')
    if status != "active":
        badges.append(f'<span class="badge warn">{_e(status.title())}</span>')
    if ppo_label:
        ppo_class = "good" if ppo in {"confirmed", "conversion"} else ""
        badges.append(f'<span class="badge {ppo_class}">{_e(ppo_label)}</span>')
    if stipend:
        badges.append(f'<span class="badge">{_e(stipend)}</span>')
    if job.get("duration"):
        badges.append(f'<span class="badge">{_e(job.get("duration"))}</span>')

    apply_link = f'<a class="button primary" href="{_e(apply_url)}" target="_blank" rel="noopener noreferrer nofollow">Apply</a>' if apply_url else ""
    source_link = f'<a class="button secondary" href="{_e(url)}" target="_blank" rel="noopener noreferrer nofollow">View listing</a>' if url else ""

    return f"""
    <article class="job" data-score="{score}" data-source="{_e(source)}" data-mode="{_e((job.get('work_mode') or 'unknown'))}" data-status="{_e(status)}" data-posted="{_e(job.get('posted_at') or '')}" data-search="{_e(search_text)}">
      <div class="job-top">
        <div class="score {score_class}" title="{_e(tier)} · resume match score">{score}</div>
        <div>
          <h2><a href="{_e(url)}" target="_blank" rel="noopener noreferrer nofollow">{title}</a></h2>
          <p class="company">{company} · {location}</p>
        </div>
      </div>
      <div class="badges">{''.join(badges)}</div>
      <p class="desc">{_e(description)}</p>
      <ul class="reasons">{reasons}</ul>
      <div class="chips">{chips}</div>
      <div class="actions">{apply_link}{source_link}<span class="posted">{_e(posted)}</span></div>
    </article>
    """


def _reconciliation(jobs: list[dict]) -> dict:
    total = len(jobs)
    active = sum(1 for job in jobs if (job.get("status") or "active") == "active")
    return {"total": total, "active": active, "stale": total - active}


def _format_posted(job: dict) -> str:
    days = days_since(job.get("posted_at") or "")
    if days is None:
        return "Posted date not listed"
    if days == 0:
        return "Posted today"
    if days == 1:
        return "Posted 1 day ago"
    return f"Posted {days} days ago"


def _source_health(run_info: dict | None) -> str:
    if not run_info:
        return '<div class="health-row"><span>No source run yet</span><span class="failed">unknown</span></div>'
    rows = []
    for item in run_info.get("sources", []):
        name = SOURCE_LABELS.get(item.get("name", ""), item.get("name", "source"))
        status = item.get("status", "unknown")
        css = "ok" if status == "ok" else "failed"
        detail = item.get("error") or f"{item.get('jobs', 0)} fetched"
        rows.append(
            f'<div class="health-row"><span>{_e(name)}</span>'
            f'<span class="{css}" title="{_e(detail)}">{_e(status)} · {item.get("jobs", 0)} fetched</span></div>'
        )
    return "".join(rows) or '<div class="health-row"><span>No sources recorded</span><span class="failed">unknown</span></div>'


def _e(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)

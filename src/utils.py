from __future__ import annotations

import hashlib
import html
import re
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Iterable

from .config import NCR_TERMS, REMOTE_TERMS

_WS_RE = re.compile(r"\s+")
_TAG_RE = re.compile(r"<[^>]+>")
_NUM_RE = re.compile(r"(\d+(?:\.\d+)?)")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def now_iso() -> str:
    return utc_now().isoformat(timespec="seconds")


def today_iso() -> str:
    return utc_now().date().isoformat()


def clean_text(value: object) -> str:
    if value is None:
        return ""
    text = html.unescape(str(value))
    text = text.replace("\u00a0", " ").replace("\u200b", " ")
    return _WS_RE.sub(" ", text).strip()


def strip_html(value: object) -> str:
    if value is None:
        return ""
    text = html.unescape(str(value))
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", text)
    text = re.sub(r"(?i)<br\s*/?>", " ", text)
    text = re.sub(r"(?i)</(p|div|li|h[1-6]|tr)>", " ", text)
    text = _TAG_RE.sub(" ", text)
    return clean_text(text)


def normalize_token(value: str) -> str:
    text = clean_text(value).lower()
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z0-9+#./ -]+", " ", text)
    return _WS_RE.sub(" ", text).strip()


def has_term(text: str, term: str) -> bool:
    if not text or not term:
        return False
    haystack = normalize_token(text)
    needle = normalize_token(term)
    if not needle:
        return False
    if " " in needle or "/" in needle or "+" in needle:
        return needle in haystack
    return re.search(rf"(?<![a-z0-9]){re.escape(needle)}(?![a-z0-9])", haystack) is not None


def contains_any(text: str, terms: Iterable[str]) -> bool:
    return any(has_term(text, term) for term in terms)


def is_ncr(text: str) -> bool:
    return contains_any(text, NCR_TERMS)


def is_remote(text: str) -> bool:
    return contains_any(text, REMOTE_TERMS)


def detect_work_mode(text: str) -> str:
    lowered = normalize_token(text)
    if not lowered:
        return "unknown"
    if "hybrid" in lowered:
        return "hybrid"
    if any(term in lowered for term in ["work from home", "work-from-home", "wfh", "remote", "anywhere", "worldwide", "telecommute"]):
        return "remote"
    if any(term in lowered for term in ["on-site", "onsite", "in-office", "in office", "office based"]):
        return "onsite"
    return "unknown"


def extract_city(text: str) -> str:
    lowered = normalize_token(text)
    ordered = [
        ("greater noida", "Greater Noida"),
        ("gautam buddha nagar", "Greater Noida"),
        ("new delhi", "New Delhi"),
        ("gurugram", "Gurugram"),
        ("gurgaon", "Gurugram"),
        ("noida", "Noida"),
        ("ghaziabad", "Ghaziabad"),
        ("faridabad", "Faridabad"),
        ("delhi", "Delhi"),
        ("sonipat", "Sonipat"),
        ("rohtak", "Rohtak"),
        ("meerut", "Meerut"),
    ]
    for needle, label in ordered:
        if has_term(lowered, needle):
            return label
    if is_remote(lowered):
        return "Remote"
    return ""


def is_india_eligible(text: str) -> bool:
    lowered = normalize_token(text)
    if not lowered:
        return False
    return any(term in lowered for term in ["india", "indian", "worldwide", "anywhere", "asia", "global"])


def parse_date(value: object) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, (int, float)):
        number = float(value)
        if number > 10_000_000_000:
            number /= 1000.0
        try:
            return datetime.fromtimestamp(number, tz=timezone.utc).date().isoformat()
        except (OverflowError, OSError, ValueError):
            return ""

    text = clean_text(value)
    if not text:
        return ""

    lowered = text.lower()
    if lowered in {"today", "just posted", "just now", "now"}:
        return today_iso()
    if lowered == "yesterday":
        return (utc_now() - timedelta(days=1)).date().isoformat()

    relative = re.search(
        r"(\d+)\s*(minute|hour|day|week|month|year)s?\s*(?:ago|old)",
        lowered,
    )
    if relative:
        amount = int(relative.group(1))
        unit = relative.group(2)
        delta = {
            "minute": timedelta(minutes=amount),
            "hour": timedelta(hours=amount),
            "day": timedelta(days=amount),
            "week": timedelta(weeks=amount),
            "month": timedelta(days=30 * amount),
            "year": timedelta(days=365 * amount),
        }[unit]
        return (utc_now() - delta).date().isoformat()

    if "30+" in lowered and "day" in lowered:
        return (utc_now() - timedelta(days=30)).date().isoformat()

    try:
        newsletter_date = parsedate_to_datetime(text)
        if newsletter_date is not None:
            return newsletter_date.date().isoformat()
    except (TypeError, ValueError):
        pass

    iso_candidate = text.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(iso_candidate).date().isoformat()
    except ValueError:
        pass

    for fmt in ("%Y-%m-%d", "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y", "%b %d", "%B %d"):
        try:
            parsed = datetime.strptime(text, fmt)
            if fmt in ("%b %d", "%B %d"):
                parsed = parsed.replace(year=utc_now().year)
                if parsed.date() > utc_now().date() + timedelta(days=30):
                    parsed = parsed.replace(year=parsed.year - 1)
            return parsed.date().isoformat()
        except ValueError:
            continue
    return ""


def days_since(value: str) -> int | None:
    parsed = parse_date(value)
    if not parsed:
        return None
    try:
        delta = utc_now().date() - date.fromisoformat(parsed)
        return max(0, delta.days)
    except ValueError:
        return None


def is_expired(value: str) -> bool:
    parsed = parse_date(value)
    if not parsed:
        return False
    try:
        return date.fromisoformat(parsed) < utc_now().date()
    except ValueError:
        return False


def parse_experience_min_years(text: str) -> float | None:
    lowered = normalize_token(text)
    patterns = [
        r"(\d+(?:\.\d+)?)\s*(?:-|–|to)\s*\d+(?:\.\d+)?\s*(?:years?|yrs?)",
        r"(?:minimum|min|at least|requires?)\s*(\d+(?:\.\d+)?)\s*(?:years?|yrs?)",
        r"(\d+(?:\.\d+)?)\s*\+\s*(?:years?|yrs?)",
    ]
    for pattern in patterns:
        match = re.search(pattern, lowered)
        if match:
            try:
                return float(match.group(1))
            except ValueError:
                pass
    return None


def parse_stipend_inr_month(text: str) -> float | None:
    raw = clean_text(text).lower().replace(",", "")
    lowered = normalize_token(raw)
    if not lowered or "unpaid" in lowered:
        return None
    numbers = [float(x) for x in _NUM_RE.findall(lowered)]
    if not numbers:
        return None
    amount = max(numbers)
    if "lpa" in lowered or "per annum" in lowered or "annual" in lowered or "year" in lowered:
        amount = amount * 100000 / 12
    elif "week" in lowered:
        amount = amount * 4.33
    elif "day" in lowered:
        amount = amount * 22
    if amount <= 0:
        return None
    return round(amount, 2)


def is_unpaid(text: str) -> bool:
    lowered = normalize_token(text)
    return any(term in lowered for term in ["unpaid", "no stipend", "without stipend", "volunteer"])


def infer_paid(stipend: str, salary: str, employment_type: str, explicit: bool | None = None) -> bool | None:
    if explicit is not None:
        return explicit
    if is_unpaid(f"{stipend} {salary}"):
        return False
    if parse_stipend_inr_month(stipend) is not None or parse_stipend_inr_month(salary) is not None:
        return True
    if "paid" in normalize_token(f"{stipend} {salary}"):
        return True
    if employment_type in {"full_time", "apprenticeship", "trainee"}:
        return True
    return None


def detect_ppo(text: str) -> tuple[str, str]:
    """Classify a listing's pre-placement-offer signal.

    Returns (status, evidence) where status is one of:
      "confirmed"  - employer explicitly guarantees a PPO / job offer
      "conversion" - full-time conversion / post-internship offer mentioned
      "mentioned"  - PPO or offer referenced but not guaranteed
      ""           - no PPO evidence
    """
    lowered = normalize_token(text)
    if not lowered:
        return "", ""
    details = truncate(clean_text(text), 300)
    if any(
        term in lowered
        for term in [
            "confirmed ppo",
            "guaranteed ppo",
            "guaranteed job offer",
            "confirmed job offer",
            "assured ppo",
            "guaranteed full time offer",
            "guaranteed full-time offer",
            "guaranteed conversion",
            "guaranteed placement",
        ]
    ):
        return "confirmed", details
    if any(
        term in lowered
        for term in [
            "pre placement offer",
            "pre-placement offer",
            "ppo",
        ]
    ):
        if any(
            term in lowered
            for term in ["conversion", "full time", "full-time", "fulltime", "job offer", "permanent"]
        ):
            return "conversion", details
        return "mentioned", details
    if any(
        term in lowered
        for term in [
            "full time offer",
            "full-time offer",
            "fulltime offer",
            "full time conversion",
            "full-time conversion",
            "conversion to full time",
            "opportunity to convert",
            "convert to full time",
            "post internship",
            "post-internship",
            "return offer",
            "job offer after internship",
        ]
    ):
        return "conversion", details
    if "based on performance" in lowered and any(
        term in lowered for term in ["offer", "placement", "conversion", "permanent"]
    ):
        return "mentioned", details
    return "", ""


def dedupe_skills(skills: Iterable[str], limit: int = 40) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for skill in skills:
        cleaned = clean_text(skill)
        if not cleaned:
            continue
        key = normalize_token(cleaned)
        if len(key) < 2 or key in seen:
            continue
        seen.add(key)
        result.append(cleaned[:80])
        if len(result) >= limit:
            break
    return result


def company_key(company: str) -> str:
    text = normalize_token(company)
    text = re.sub(
        r"\b(private|pvt|limited|ltd|llp|inc|incorporated|corp|corporation|technologies|technology|solutions|systems|services|group|india)\b",
        " ",
        text,
    )
    return _WS_RE.sub(" ", text).strip()


def canonical_key(company: str, title: str, location: str) -> str:
    company_part = company_key(company)
    title_part = re.sub(r"\b(internship|intern|trainee|apprentice|job|opening|hiring)\b", " ", normalize_token(title))
    title_part = _WS_RE.sub(" ", title_part).strip()
    location_part = normalize_token(extract_city(location) or location)
    return f"{company_part}|{title_part}|{location_part}"


def stable_id(*parts: str) -> str:
    return sha1_text("::".join(parts))[:20]


def sha1_text(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8", errors="ignore")).hexdigest()


def clamp(value: float, low: float = 0, high: float = 100) -> int:
    return int(max(low, min(high, round(value))))


def truncate(value: str, length: int) -> str:
    text = clean_text(value)
    if len(text) <= length:
        return text
    return text[: max(0, length - 1)].rsplit(" ", 1)[0] + "…"


def safe_json_list(value: object) -> list:
    if isinstance(value, list):
        return value
    if value is None:
        return []
    return [value]


PPO_RANK = {"confirmed": 3, "conversion": 2, "mentioned": 1, "": 0}


def ppo_rank(value: str) -> int:
    return PPO_RANK.get(value or "", 0)


def years_mentioned(text: str) -> set[int]:
    """Return plausible 4-digit years (2000-2099) mentioned in text."""
    return {int(year) for year in re.findall(r"\b(20\d{2})\b", text or "")}


def candidate_graduation_year(profile: dict) -> int | None:
    education = profile.get("education") or []
    entries = education if isinstance(education, list) else [education]
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        value = entry.get("graduation_year")
        if isinstance(value, int):
            return value
        match = re.search(r"(20\d{2})", str(entry.get("end_date", "")))
        if match:
            return int(match.group(1))
    return None


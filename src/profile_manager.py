from __future__ import annotations

import json
from pathlib import Path

from .config import PROFILE_PATH, SKILL_ALIASES
from .utils import clean_text, dedupe_skills, normalize_token


class ProfileError(RuntimeError):
    pass


def load_profile(path: Path = PROFILE_PATH) -> dict:
    if not path.exists():
        raise ProfileError(f"Candidate profile not found: {path}")
    try:
        profile = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ProfileError(f"Could not read candidate profile: {exc}") from exc

    for field in ("name", "email", "skills", "preferences"):
        if not profile.get(field):
            raise ProfileError(f"Candidate profile is missing required field: {field}")

    flat_skills: list[str] = []
    for values in profile["skills"].values():
        if isinstance(values, list):
            flat_skills.extend(clean_text(item) for item in values if clean_text(item))
    profile["_skills_flat"] = dedupe_skills(flat_skills)

    skill_terms: list[tuple[str, list[str]]] = []
    for display, aliases in SKILL_ALIASES.items():
        skill_terms.append((display, [normalize_token(alias) for alias in aliases if normalize_token(alias)]))
    profile["_skill_terms"] = skill_terms

    prefs = profile["preferences"]
    profile["_target_roles"] = [clean_text(role) for role in prefs.get("target_roles", [])]
    profile["_exclude_keywords"] = [clean_text(word) for word in prefs.get("exclude_keywords", [])]
    profile["_locations"] = [clean_text(city) for city in prefs.get("locations", [])]
    return profile


def profile_summary(profile: dict) -> dict:
    return {
        "name": profile.get("name", ""),
        "email": profile.get("email", ""),
        "location": profile.get("location", ""),
        "skills": len(profile.get("_skills_flat", [])),
        "target_roles": profile.get("preferences", {}).get("target_roles", []),
        "locations": profile.get("preferences", {}).get("locations", []),
    }

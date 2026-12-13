from __future__ import annotations

import json
from pathlib import Path

from .config import COMPANY_REGISTRY_PATH


class CompanyRegistryError(RuntimeError):
    pass


REQUIRED_FIELDS = ("name", "domains", "global_hq", "ncr_office", "careers_url", "verification")


def load_company_registry(path: Path = COMPANY_REGISTRY_PATH) -> dict:
    if not path.exists():
        raise CompanyRegistryError(f"Company registry not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CompanyRegistryError(f"Could not read company registry: {exc}") from exc
    companies = data.get("companies")
    if not isinstance(companies, list) or not companies:
        raise CompanyRegistryError("Company registry has no companies")
    validate_company_registry(data)
    return data


def validate_company_registry(data: dict) -> None:
    seen: set[str] = set()
    for company in data.get("companies", []):
        missing = [field for field in REQUIRED_FIELDS if field not in company]
        if missing:
            raise CompanyRegistryError(
                f"Company entry {company.get('name', '?')} is missing: {', '.join(missing)}"
            )
        name = str(company["name"]).strip()
        if name.lower() in seen:
            raise CompanyRegistryError(f"Duplicate company in registry: {name}")
        seen.add(name.lower())
        verification = company.get("verification") or {}
        status = verification.get("status", "unverified")
        if status == "verified":
            evidence = verification.get("evidence") or []
            office = company.get("ncr_office") or {}
            if not evidence:
                raise CompanyRegistryError(f"Verified company {name} has no evidence URLs")
            if not office.get("evidence_url"):
                raise CompanyRegistryError(f"Verified company {name} has no NCR office evidence_url")


def registry_stats(data: dict) -> dict:
    companies = data.get("companies", [])
    verified = [c for c in companies if (c.get("verification") or {}).get("status") == "verified"]
    engineering = [c for c in verified if (c.get("ncr_office") or {}).get("engineering")]
    return {
        "total": len(companies),
        "verified": len(verified),
        "ncr_engineering": len(engineering),
        "updated_at": data.get("updated_at", ""),
    }

from __future__ import annotations

import copy

import pytest

from src.company_registry import (
    CompanyRegistryError,
    load_company_registry,
    registry_stats,
    validate_company_registry,
)


def test_registry_loads_and_is_verified():
    registry = load_company_registry()
    stats = registry_stats(registry)
    assert stats["total"] >= 1
    assert stats["verified"] == stats["total"]
    assert stats["ncr_engineering"] >= 1


def test_registry_rejects_duplicates():
    registry = load_company_registry()
    duplicated = copy.deepcopy(registry)
    duplicated["companies"].append(copy.deepcopy(duplicated["companies"][0]))
    with pytest.raises(CompanyRegistryError):
        validate_company_registry(duplicated)


def test_registry_rejects_verified_without_evidence():
    registry = load_company_registry()
    broken = copy.deepcopy(registry)
    broken["companies"][0]["verification"]["evidence"] = []
    with pytest.raises(CompanyRegistryError):
        validate_company_registry(broken)

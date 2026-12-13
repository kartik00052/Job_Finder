from __future__ import annotations

from .ats import AtsSource
from .base import BaseSource
from .community import CommunitySource
from .hasjob import HasjobSource
from .internshala import InternshalaSource
from .interndoor import InterndoorSource
from .unstop import UnstopSource

SOURCE_REGISTRY: dict[str, type[BaseSource]] = {
    "internshala": InternshalaSource,
    "interndoor": InterndoorSource,
    "unstop": UnstopSource,
    "hasjob": HasjobSource,
    "ats": AtsSource,
    "community": CommunitySource,
}


def create_source(name: str) -> BaseSource:
    try:
        return SOURCE_REGISTRY[name]()
    except KeyError as exc:
        raise ValueError(f"Unknown source: {name}") from exc


def available_sources() -> list[str]:
    return sorted(SOURCE_REGISTRY)

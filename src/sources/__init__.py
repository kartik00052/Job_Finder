from __future__ import annotations

from .ats import AtsSource
from .base import BaseSource
from .community import CommunitySource
from .hasjob import HasjobSource
from .himalayas import HimalayasSource
from .hn_hiring import HnHiringSource
from .internshala import InternshalaSource
from .interndoor import InterndoorSource
from .remoteok import RemoteOkSource
from .unstop import UnstopSource
from .weworkremotely import WeWorkRemotelySource

SOURCE_REGISTRY: dict[str, type[BaseSource]] = {
    "internshala": InternshalaSource,
    "interndoor": InterndoorSource,
    "unstop": UnstopSource,
    "hasjob": HasjobSource,
    "ats": AtsSource,
    "community": CommunitySource,
    "remoteok": RemoteOkSource,
    "weworkremotely": WeWorkRemotelySource,
    "himalayas": HimalayasSource,
    "hn_hiring": HnHiringSource,
}


def create_source(name: str) -> BaseSource:
    try:
        return SOURCE_REGISTRY[name]()
    except KeyError as exc:
        raise ValueError(f"Unknown source: {name}") from exc


def available_sources() -> list[str]:
    return sorted(SOURCE_REGISTRY)

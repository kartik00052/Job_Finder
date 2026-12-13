from __future__ import annotations

from abc import ABC, abstractmethod

from ..http_client import HttpClient
from ..models import RawJob


class BaseSource(ABC):
    name: str = "base"

    @abstractmethod
    async def fetch(self, client: HttpClient, profile: dict, limit: int) -> list[RawJob]:
        raise NotImplementedError

    @staticmethod
    def trim(jobs: list[RawJob], limit: int) -> list[RawJob]:
        if limit <= 0:
            return jobs
        return jobs[:limit]

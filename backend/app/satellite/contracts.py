from dataclasses import dataclass
from datetime import date
from typing import Protocol


@dataclass(frozen=True)
class ObservationQuery:
    site_id: str
    start_date: date
    end_date: date
    sensor: str


class ObservationProvider(Protocol):
    def query(self, request: ObservationQuery) -> list[dict]:
        """Return source catalog metadata; implementations must not fabricate records."""


class ProcessingProvider(Protocol):
    def submit(self, job_id: str, parameters: dict) -> str:
        """Submit a provider job and return its provider-side identifier."""

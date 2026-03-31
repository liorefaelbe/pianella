from __future__ import annotations

from typing import Protocol

from app.models.domain import IngestionResult


class AudioIngestor(Protocol):
    def preview(self, youtube_url: str) -> IngestionResult:
        ...

    def ingest(self, youtube_url: str) -> IngestionResult:
        ...

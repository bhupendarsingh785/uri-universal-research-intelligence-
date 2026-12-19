"""Application service for ingesting source evidence."""

from __future__ import annotations

from pathlib import Path

from .models import EvidenceRecord
from .store import SQLiteEvidenceStore


class EvidenceRegistry:
    """Validated ingestion boundary; does not crawl or download external sources."""

    def __init__(self, database: str | Path) -> None:
        self.store = SQLiteEvidenceStore(database)

    def ingest(self, record: EvidenceRecord) -> dict[str, int | bool]:
        record_id, inserted = self.store.add(record)
        return {"record_id": record_id, "inserted": inserted}

    def get(self, record_id: int):
        return self.store.get(record_id)

    def search(
        self, query: str = "", status: str | None = None, limit: int = 20, offset: int = 0
    ):
        return self.store.search(query=query, status=status, limit=limit, offset=offset)

    def count(self) -> int:
        return self.store.count()

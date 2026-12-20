"""Application service for evidence ingestion and research-result persistence."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from .models import EvidenceRecord, EvidenceStatus
from .store import SQLiteEvidenceStore


class EvidenceRegistry:
    """Validated evidence boundary with durable acquisition-attempt history."""

    def __init__(self, database: str | Path) -> None:
        self.store = SQLiteEvidenceStore(database)

    def ingest(self, record: EvidenceRecord) -> dict[str, int | bool]:
        record_id, inserted = self.store.add(record)
        return {"record_id": record_id, "inserted": inserted}

    def ingest_version(self, record: EvidenceRecord) -> dict[str, int | bool]:
        """Explicitly append a revision for an existing evidence URL."""
        return self.store.add_version(record)

    def versions(self, record_id: int):
        return self.store.get_versions(record_id)

    def ingest_research_results(self, results) -> dict:
        """Persist every topic/source outcome and successful fetched text.

        Failed/blocked attempts are retained in the attempt ledger but are not
        misrepresented as acquired evidence. Successful text is stored as
        FULL_TEXT; successful empty responses are metadata-only.
        """
        from .acquisition import AcquisitionResult

        saved = []
        for item in results:
            acquisition = getattr(item, "acquisition", None)
            topic = getattr(item, "topic", None)
            source_url = getattr(item, "source_url", None)
            if not isinstance(acquisition, AcquisitionResult):
                raise TypeError("each result must contain an AcquisitionResult")
            if not isinstance(topic, str) or not topic.strip():
                raise ValueError("each result must contain a non-empty topic")
            if not isinstance(source_url, str) or not source_url.strip():
                raise ValueError("each result must contain a non-empty source URL")
            if acquisition.url != source_url:
                raise ValueError("result source URL must match acquisition URL")

            retrieved_at = datetime.now(timezone.utc)
            evidence = None
            if acquisition.status.value == "success":
                raw_text = acquisition.text if isinstance(acquisition.text, str) else ""
                extracted = None
                if acquisition.content_type == "text/html" and raw_text:
                    from .metadata import extract_html_page
                    extracted = extract_html_page(raw_text, source_url)
                    usable_text = extracted.text
                else:
                    usable_text = raw_text.strip()
                has_text = bool(usable_text)
                title = extracted.title if extracted and extracted.title else source_url
                evidence_metadata = {
                    "title_origin": "html_metadata" if extracted and extracted.title else "source_url_fallback",
                    "topic": topic.strip(),
                    "acquisition_status": acquisition.status.value,
                    "http_status": acquisition.http_status,
                    "content_type": acquisition.content_type,
                    "bytes_received": acquisition.bytes_received,
                }
                if extracted:
                    evidence_metadata.update({
                        "canonical_url": extracted.canonical_url,
                        "metadata_origin": "html_meta_tags",
                    })
                evidence = EvidenceRecord(
                    source_url=source_url,
                    title=title,
                    retrieved_at=retrieved_at,
                    status=EvidenceStatus.FULL_TEXT if has_text else EvidenceStatus.METADATA_ONLY,
                    publisher=extracted.publisher if extracted else None,
                    author=extracted.author if extracted else None,
                    published_at=extracted.published_at if extracted else None,
                    license_name=extracted.license_name if extracted else None,
                    content=usable_text if has_text else None,
                    metadata=evidence_metadata,
                )
            saved.append(self.store.record_research_attempt(
                topic=topic,
                source_url=source_url,
                status=acquisition.status.value,
                http_status=acquisition.http_status,
                content_type=acquisition.content_type,
                bytes_received=acquisition.bytes_received,
                detail=acquisition.detail,
                retrieved_at=retrieved_at,
                evidence=evidence,
            ))
        return {
            "attempts_saved": len(saved),
            "evidence_inserted": sum(bool(item["evidence_inserted"]) for item in saved),
            "evidence_duplicates": sum(
                item["evidence_record_id"] is not None and not item["evidence_inserted"]
                for item in saved
            ),
            "attempt_ids": [item["attempt_id"] for item in saved],
            "evidence_record_ids": [item["evidence_record_id"] for item in saved],
        }

    def get(self, record_id: int):
        return self.store.get(record_id)

    def search(
        self, query: str = "", status: str | None = None, limit: int = 20, offset: int = 0
    ):
        return self.store.search(query=query, status=status, limit=limit, offset=offset)

    def search_attempts(self, **filters):
        return self.store.search_attempts(**filters)

    def count(self) -> int:
        return self.store.count()

    def attempt_count(self) -> int:
        return self.store.attempt_count()

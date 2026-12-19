"""Validated domain model for source-grounded research records."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
from urllib.parse import urlsplit


class EvidenceStatus(StrEnum):
    METADATA_ONLY = "metadata_only"
    FULL_TEXT = "full_text"
    STRUCTURED_DATA = "structured_data"


@dataclass(frozen=True, slots=True)
class EvidenceRecord:
    source_url: str
    title: str
    retrieved_at: datetime
    status: EvidenceStatus = EvidenceStatus.METADATA_ONLY
    publisher: str | None = None
    author: str | None = None
    published_at: datetime | None = None
    license_name: str | None = None
    content: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        parsed = urlsplit(self.source_url.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("source_url must be an absolute HTTP(S) URL")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("source_url must not contain embedded credentials")
        if not self.title.strip():
            raise ValueError("title must not be empty")
        if self.retrieved_at.tzinfo is None or self.retrieved_at.utcoffset() is None:
            raise ValueError("retrieved_at must be timezone-aware")
        if self.published_at is not None and (
            self.published_at.tzinfo is None or self.published_at.utcoffset() is None
        ):
            raise ValueError("published_at must be timezone-aware")
        if self.status == EvidenceStatus.FULL_TEXT and not (self.content or "").strip():
            raise ValueError("full_text records must contain non-empty content")
        if self.status != EvidenceStatus.FULL_TEXT and self.content is not None:
            raise ValueError("content is only allowed for full_text records")

    @property
    def normalized_url(self) -> str:
        """Normalize only safe URL components; preserve path and query semantics."""
        parsed = urlsplit(self.source_url.strip())
        scheme = parsed.scheme.lower()
        host = (parsed.hostname or "").lower()
        if not host:
            raise ValueError("source_url must include a hostname")
        port = parsed.port
        default_port = (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
        netloc = host if port is None or default_port else f"{host}:{port}"
        if parsed.username or parsed.password:
            raise ValueError("source_url must not contain embedded credentials")
        path = parsed.path or "/"
        return parsed._replace(scheme=scheme, netloc=netloc, path=path, fragment="").geturl()

    @staticmethod
    def utc_iso(value: datetime) -> str:
        return value.astimezone(timezone.utc).isoformat()

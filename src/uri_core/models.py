"""Validated domain model for source-grounded research records."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from types import MappingProxyType
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit


class EvidenceStatus(StrEnum):
    METADATA_ONLY = "metadata_only"
    FULL_TEXT = "full_text"
    STRUCTURED_DATA = "structured_data"


def _freeze_json(value: Any) -> Any:
    """Recursively freeze JSON containers so frozen records are deeply immutable."""
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze_json(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze_json(item) for item in value)
    return value


def json_compatible(value: Any) -> Any:
    """Return detached JSON-compatible containers from frozen metadata values."""
    if isinstance(value, Mapping):
        return {key: json_compatible(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [json_compatible(item) for item in value]
    return value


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
        if not isinstance(self.source_url, str) or not self.source_url.strip():
            raise ValueError("source_url must be a non-empty absolute HTTP(S) URL")
        if not isinstance(self.title, str) or not self.title.strip():
            raise ValueError("title must not be empty")
        if not isinstance(self.retrieved_at, datetime):
            raise TypeError("retrieved_at must be a datetime")
        if self.retrieved_at.tzinfo is None or self.retrieved_at.utcoffset() is None:
            raise ValueError("retrieved_at must be timezone-aware")
        if not isinstance(self.status, EvidenceStatus):
            raise TypeError("status must be an EvidenceStatus")
        for name in ("publisher", "author", "license_name", "content"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise TypeError(f"{name} must be a string or None")
        if self.published_at is not None:
            if not isinstance(self.published_at, datetime):
                raise TypeError("published_at must be a datetime or None")
            if self.published_at.tzinfo is None or self.published_at.utcoffset() is None:
                raise ValueError("published_at must be timezone-aware")
        if not isinstance(self.metadata, dict):
            raise TypeError("metadata must be a dictionary")
        try:
            json.dumps(self.metadata, sort_keys=True, separators=(",", ":"), allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise ValueError("metadata must contain finite JSON-serializable values") from exc
        object.__setattr__(self, "metadata", _freeze_json(self.metadata))

        parsed = self._parse_source_url()
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("source_url must not contain embedded credentials")
        if self.status == EvidenceStatus.FULL_TEXT and not (self.content or "").strip():
            raise ValueError("full_text records must contain non-empty content")
        if self.status != EvidenceStatus.FULL_TEXT and self.content is not None:
            raise ValueError("content is only allowed for full_text records")

    def _parse_source_url(self):
        try:
            parsed = urlsplit(self.source_url.strip())
            # Accessing .port validates malformed and out-of-range port syntax.
            _ = parsed.port
        except ValueError as exc:
            raise ValueError("source_url is malformed") from exc
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            raise ValueError("source_url must be an absolute HTTP(S) URL")
        return parsed

    @property
    def normalized_url(self) -> str:
        """Normalize host/scheme/default port and fragment, preserving query semantics."""
        parsed = self._parse_source_url()
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("source_url must not contain embedded credentials")
        try:
            host = (parsed.hostname or "").encode("idna").decode("ascii").lower()
            port = parsed.port
        except (UnicodeError, ValueError) as exc:
            raise ValueError("source_url contains an invalid hostname or port") from exc
        if ":" in host:  # IPv6 literals must remain bracketed in an authority component.
            host = f"[{host}]"
        scheme = parsed.scheme.lower()
        default_port = (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
        netloc = host if port is None or default_port else f"{host}:{port}"
        path = parsed.path or "/"
        return parsed._replace(scheme=scheme, netloc=netloc, path=path, fragment="").geturl()

    @staticmethod
    def utc_iso(value: datetime) -> str:
        if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be a timezone-aware datetime")
        return value.astimezone(timezone.utc).isoformat()

"""Transparent metadata completeness checks (not source-truth scoring)."""

from __future__ import annotations

from dataclasses import dataclass

from .models import EvidenceRecord


@dataclass(frozen=True, slots=True)
class EvidenceCompleteness:
    score: int
    present_fields: tuple[str, ...]
    missing_fields: tuple[str, ...]
    interpretation: str = "metadata completeness only; not scientific validity or source credibility"


def assess_completeness(record: EvidenceRecord) -> EvidenceCompleteness:
    """Score five provenance fields equally and expose every missing field."""
    checks = {
        "publisher": bool(record.publisher and record.publisher.strip()),
        "author": bool(record.author and record.author.strip()),
        "published_at": record.published_at is not None,
        "license_name": bool(record.license_name and record.license_name.strip()),
        "content": bool(record.content and record.content.strip())
        if record.status.value == "full_text"
        else True,
    }
    present = tuple(name for name, ok in checks.items() if ok)
    missing = tuple(name for name, ok in checks.items() if not ok)
    score = round(100 * len(present) / len(checks))
    return EvidenceCompleteness(
        score=score,
        present_fields=present,
        missing_fields=missing,
    )

"""URI core: source-grounded research evidence primitives."""

from .models import EvidenceRecord, EvidenceStatus
from .service import EvidenceRegistry

__all__ = ["EvidenceRecord", "EvidenceStatus", "EvidenceRegistry"]

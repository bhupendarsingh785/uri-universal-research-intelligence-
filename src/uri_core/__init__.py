"""URI core: source-grounded research evidence primitives."""

from .models import EvidenceRecord, EvidenceStatus
from .service import EvidenceRegistry
from .quality import EvidenceCompleteness, assess_completeness
from .acquisition import AcquisitionResult, AcquisitionStatus, SourcePolicy, TextSourceFetcher

__all__ = [
    "EvidenceRecord",
    "EvidenceStatus",
    "EvidenceRegistry",
    "EvidenceCompleteness",
    "assess_completeness",
    "AcquisitionResult",
    "AcquisitionStatus",
    "SourcePolicy",
    "TextSourceFetcher",
]

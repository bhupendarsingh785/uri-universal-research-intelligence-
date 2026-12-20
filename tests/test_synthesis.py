from __future__ import annotations

import pytest

from uri_core import EvidenceRecord, EvidenceStatus
from uri_core.service import EvidenceRegistry
from uri_core.synthesis import (
    ClaimRegistry, ClaimType, EvidenceRelation, VerificationStatus,
)


def make_full_text():
    text = "The experiment measured a 12 percent improvement under controlled conditions."
    return EvidenceRecord(
        source_url="https://research.example/paper-1",
        title="Controlled experiment",
        retrieved_at=__import__("datetime").datetime(2026, 12, 20, tzinfo=__import__("datetime").timezone.utc),
        status=EvidenceStatus.FULL_TEXT,
        content=text,
        metadata={"dataset": "trial-a"},
    )


def test_claim_citation_links_exact_immutable_evidence_version(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    saved = registry.ingest(make_full_text())
    version = registry.versions(saved["record_id"])[0]
    claims = ClaimRegistry(registry.store)
    claim_id = claims.create_claim(
        "The experiment reported a 12 percent improvement.",
        claim_type=ClaimType.FACT, confidence=0.8,
    )
    quote = "12 percent improvement"
    start = version["content"].index(quote)
    link_id = claims.link_evidence(
        claim_id, saved["record_id"], version["version"],
        relation=EvidenceRelation.SUPPORTS, quote=quote,
        start_offset=start, end_offset=start + len(quote),
    )
    assert link_id > 0
    item = claims.get(claim_id)
    assert item["evidence"][0]["quote"] == quote
    assert item["evidence"][0]["content_hash"] == version["content_hash"]


def test_claim_verification_requires_support_and_no_unresolved_contradictions(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    saved = registry.ingest(make_full_text())
    version = registry.versions(saved["record_id"])[0]
    claims = ClaimRegistry(registry.store)
    claim_id = claims.create_claim("The experiment reported a 12 percent improvement.")
    with pytest.raises(ValueError, match="supporting evidence"):
        claims.record_verification(
            claim_id, verifier="reviewer", status=VerificationStatus.VERIFIED,
            rationale="No citation yet",
        )
    claims.link_evidence(claim_id, saved["record_id"], version["version"])
    claims.record_verification(
        claim_id, verifier="independent_reviewer", status=VerificationStatus.VERIFIED,
        rationale="The cited source explicitly reports the result.",
    )
    assert claims.get(claim_id)["status"] == "verified"

    claims.link_evidence(
        claim_id, saved["record_id"], version["version"],
        relation=EvidenceRelation.CONTRADICTS,
    )
    assert claims.get(claim_id)["status"] == "conflicted"
    with pytest.raises(ValueError, match="unresolved contradictions"):
        claims.record_verification(
            claim_id, verifier="reviewer", status=VerificationStatus.VERIFIED,
            rationale="Contradictory evidence remains",
        )


def test_claim_conflicts_mark_both_claims_conflicted(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    claims = ClaimRegistry(registry.store)
    first = claims.create_claim("The material is superconducting.")
    second = claims.create_claim("The material is not superconducting.")
    conflict_id = claims.add_conflict(
        first, second, rationale="Claims assert incompatible outcomes."
    )
    assert conflict_id > 0
    assert claims.get(first)["status"] == "conflicted"
    assert claims.get(second)["status"] == "conflicted"


def test_claim_citations_reject_wrong_spans_and_unknown_versions(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    saved = registry.ingest(make_full_text())
    claims = ClaimRegistry(registry.store)
    claim_id = claims.create_claim("A claim.")
    with pytest.raises(ValueError, match="exact evidence-version span"):
        claims.link_evidence(
            claim_id, saved["record_id"], 1, quote="wrong",
            start_offset=0, end_offset=5,
        )
    with pytest.raises(KeyError, match="unknown evidence version"):
        claims.link_evidence(claim_id, saved["record_id"], 99)


def test_claim_registry_validates_confidence_and_search_wildcards(tmp_path):
    registry = EvidenceRegistry(tmp_path / "uri.sqlite3")
    claims = ClaimRegistry(registry.store)
    with pytest.raises(ValueError, match="confidence"):
        claims.create_claim("Bad confidence", confidence=float("nan"))
    claims.create_claim("A 100% verified-looking claim")
    claims.create_claim("A 100x claim")
    assert len(claims.search("100%")) == 1

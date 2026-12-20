from __future__ import annotations
import pytest
from uri_core import EvidenceRecord,EvidenceStatus
from uri_core.service import EvidenceRegistry
from uri_core.synthesis import ClaimRegistry,VerificationStatus
from uri_core.semantic_verifier import SemanticClaimVerifier

def add(registry,url,title,text):
    from datetime import datetime,timezone
    saved=registry.ingest(EvidenceRecord(source_url=url,title=title,
        retrieved_at=datetime(2026,12,20,tzinfo=timezone.utc),
        status=EvidenceStatus.FULL_TEXT,content=text,metadata={}))
    version=registry.versions(saved["record_id"])[0]
    return saved,version

def test_semantic_verdict_is_persisted_but_never_auto_verified(tmp_path):
    registry=EvidenceRegistry(tmp_path/"semantic.sqlite")
    claims=ClaimRegistry(registry.store)
    claim=claims.create_claim("The compound shows a measurable effect.")
    a,va=add(registry,"https://alpha.example/paper","Alpha","The compound shows a measurable effect.")
    b,vb=add(registry,"https://beta.example/study","Beta","A measurable effect was observed.")
    for saved,version in ((a,va),(b,vb)):
        quote=version["content"]
        claims.link_evidence(claim,saved["record_id"],version["version"],
            quote=quote,start_offset=0,end_offset=len(quote))
    verifier=SemanticClaimVerifier(claims,lambda payload:{
        "verdict":"supports","rationale":"Both quoted spans support the claim.",
        "used_link_ids":[x["link_id"] for x in claims.get(claim)["evidence"]]})
    result=verifier.assess(claim)
    assert result.verdict=="supports"
    assert result.verification_status is VerificationStatus.NEEDS_REVIEW
    assert claims.get(claim)["status"]=="needs_review"
    assert "human_review_required=true" in claims.get(claim)["verifications"][-1]["rationale"]

def test_semantic_assessment_requires_multiple_hosts_and_exact_quotes(tmp_path):
    registry=EvidenceRegistry(tmp_path/"insufficient.sqlite")
    claims=ClaimRegistry(registry.store); claim=claims.create_claim("A claim")
    a,va=add(registry,"https://same.example/a","A","Exact support quote.")
    b,vb=add(registry,"https://www.same.example/b","B","Another exact support quote.")
    for saved,version in ((a,va),(b,vb)):
        quote=version["content"]
        claims.link_evidence(claim,saved["record_id"],version["version"],
            quote=quote,start_offset=0,end_offset=len(quote))
    def must_not_call(payload): raise AssertionError("judge should not run without host diversity")
    result=SemanticClaimVerifier(claims,must_not_call).assess(claim)
    assert result.verdict=="insufficient"
    assert result.verification_status is VerificationStatus.NEEDS_REVIEW

def test_semantic_judge_cannot_inject_unknown_evidence_ids(tmp_path):
    registry=EvidenceRegistry(tmp_path/"invalid.sqlite")
    claims=ClaimRegistry(registry.store); claim=claims.create_claim("A claim")
    for url in ("https://one.example/a","https://two.example/b"):
        saved,version=add(registry,url,"Source","Exact support quote.")
        claims.link_evidence(claim,saved["record_id"],version["version"],
            quote=version["content"],start_offset=0,end_offset=len(version["content"]))
    verifier=SemanticClaimVerifier(claims,lambda payload:{
        "verdict":"supports","rationale":"Looks right.","used_link_ids":[999999]})
    with pytest.raises(ValueError,match="unknown or duplicate"):
        verifier.assess(claim)

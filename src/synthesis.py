"""Claim-level citations, verification decisions and contradiction tracking."""
from __future__ import annotations

import math
from enum import StrEnum
from typing import Any

from .store import SQLiteEvidenceStore


class ClaimType(StrEnum):
    FACT = "fact"
    INFERENCE = "inference"
    CALCULATION = "calculation"
    HYPOTHESIS = "hypothesis"
    RECOMMENDATION = "recommendation"


class EvidenceRelation(StrEnum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    CONTEXT = "context"


class VerificationStatus(StrEnum):
    VERIFIED = "verified"
    REJECTED = "rejected"
    NEEDS_REVIEW = "needs_review"


class ClaimRegistry:
    """Stores claims against immutable evidence versions; never invents verification."""

    def __init__(self, store: SQLiteEvidenceStore) -> None:
        if not isinstance(store, SQLiteEvidenceStore):
            raise TypeError("store must be a SQLiteEvidenceStore")
        self.store = store

    def create_claim(
        self, text: str, *, claim_type: ClaimType = ClaimType.FACT,
        confidence: float | None = None, uncertainty_note: str | None = None,
    ) -> int:
        if not isinstance(text, str) or not text.strip() or len(text) > 10000:
            raise ValueError("claim text must be non-empty and at most 10000 characters")
        if not isinstance(claim_type, ClaimType):
            raise TypeError("claim_type must be a ClaimType")
        if confidence is not None and (
            isinstance(confidence, bool) or not isinstance(confidence, (int, float))
            or not math.isfinite(confidence) or not 0 <= confidence <= 1
        ):
            raise ValueError("confidence must be finite and between 0 and 1")
        if uncertainty_note is not None and not isinstance(uncertainty_note, str):
            raise TypeError("uncertainty_note must be a string or None")
        with self.store._connect() as db:
            cursor = db.execute("""
                INSERT INTO research_claims(text,claim_type,confidence,uncertainty_note)
                VALUES(?,?,?,?)
            """, (text.strip(), claim_type.value, confidence, uncertainty_note))
            return int(cursor.lastrowid)

    def link_evidence(
        self, claim_id: int, evidence_record_id: int, evidence_version: int, *,
        relation: EvidenceRelation = EvidenceRelation.SUPPORTS,
        quote: str | None = None, start_offset: int | None = None,
        end_offset: int | None = None,
    ) -> int:
        for name, value in (("claim_id", claim_id), ("evidence_record_id", evidence_record_id),
                            ("evidence_version", evidence_version)):
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        if not isinstance(relation, EvidenceRelation):
            raise TypeError("relation must be an EvidenceRelation")
        if quote is None:
            if start_offset is not None or end_offset is not None:
                raise ValueError("quote offsets require a quote")
        else:
            if not isinstance(quote, str) or not quote:
                raise ValueError("quote must be a non-empty string or None")
            if (isinstance(start_offset, bool) or not isinstance(start_offset, int)
                or isinstance(end_offset, bool) or not isinstance(end_offset, int)
                or start_offset < 0 or end_offset <= start_offset):
                raise ValueError("quote requires valid non-negative start and end offsets")
        with self.store._connect() as db:
            if db.execute("SELECT 1 FROM research_claims WHERE claim_id=?", (claim_id,)).fetchone() is None:
                raise KeyError(f"unknown claim: {claim_id}")
            version = db.execute("""
                SELECT content FROM evidence_versions
                WHERE evidence_record_id=? AND version=?
            """, (evidence_record_id, evidence_version)).fetchone()
            if version is None:
                raise KeyError("unknown evidence version")
            if quote is not None:
                content = version["content"]
                if content is None or content[start_offset:end_offset] != quote:
                    raise ValueError("citation quote does not match the exact evidence-version span")
            existing = db.execute("""
                SELECT link_id FROM claim_evidence_links
                WHERE claim_id=? AND evidence_record_id=? AND evidence_version=?
                  AND relation=? AND quote IS ?
            """, (claim_id, evidence_record_id, evidence_version, relation.value, quote)).fetchone()
            if existing is not None:
                return int(existing["link_id"])
            cursor = db.execute("""
                INSERT INTO claim_evidence_links(
                    claim_id,evidence_record_id,evidence_version,relation,quote,start_offset,end_offset
                ) VALUES(?,?,?,?,?,?,?)
            """, (claim_id, evidence_record_id, evidence_version, relation.value,
                  quote, start_offset, end_offset))
            if relation is EvidenceRelation.CONTRADICTS:
                db.execute(
                    "UPDATE research_claims SET status='conflicted',updated_at=CURRENT_TIMESTAMP WHERE claim_id=?",
                    (claim_id,),
                )
            return int(cursor.lastrowid)

    def add_conflict(
        self, claim_id: int, other_claim_id: int, *, rationale: str,
        relationship: str = "contradicts",
    ) -> int:
        if any(isinstance(value, bool) or not isinstance(value, int) or value < 1
               for value in (claim_id, other_claim_id)):
            raise ValueError("claim IDs must be positive integers")
        if claim_id == other_claim_id:
            raise ValueError("a claim cannot conflict with itself")
        if relationship not in {"contradicts", "related"}:
            raise ValueError("relationship must be contradicts or related")
        if not isinstance(rationale, str) or not rationale.strip():
            raise ValueError("rationale must be a non-empty string")
        with self.store._connect() as db:
            for identifier in (claim_id, other_claim_id):
                if db.execute("SELECT 1 FROM research_claims WHERE claim_id=?", (identifier,)).fetchone() is None:
                    raise KeyError(f"unknown claim: {identifier}")
            cursor = db.execute("""
                INSERT OR IGNORE INTO claim_conflicts(claim_id,other_claim_id,relationship,rationale)
                VALUES(?,?,?,?)
            """, (claim_id, other_claim_id, relationship, rationale.strip()))
            row = db.execute("""
                SELECT conflict_id FROM claim_conflicts
                WHERE claim_id=? AND other_claim_id=? AND relationship=?
            """, (claim_id, other_claim_id, relationship)).fetchone()
            if relationship == "contradicts":
                db.execute("""
                    UPDATE research_claims SET status='conflicted',updated_at=CURRENT_TIMESTAMP
                    WHERE claim_id IN (?,?)
                """, (claim_id, other_claim_id))
            return int(row["conflict_id"])

    def record_verification(
        self, claim_id: int, *, verifier: str, status: VerificationStatus,
        rationale: str,
    ) -> int:
        if isinstance(claim_id, bool) or not isinstance(claim_id, int) or claim_id < 1:
            raise ValueError("claim_id must be a positive integer")
        if not isinstance(verifier, str) or not verifier.strip():
            raise ValueError("verifier must be a non-empty string")
        if not isinstance(status, VerificationStatus):
            raise TypeError("status must be a VerificationStatus")
        if not isinstance(rationale, str) or not rationale.strip():
            raise ValueError("rationale must be a non-empty string")
        with self.store._connect() as db:
            if db.execute("SELECT 1 FROM research_claims WHERE claim_id=?", (claim_id,)).fetchone() is None:
                raise KeyError(f"unknown claim: {claim_id}")
            if status is VerificationStatus.VERIFIED:
                supports = db.execute("""
                    SELECT COUNT(*) AS count FROM claim_evidence_links
                    WHERE claim_id=? AND relation='supports'
                """, (claim_id,)).fetchone()["count"]
                contradictions = db.execute("""
                    SELECT COUNT(*) AS count FROM claim_evidence_links
                    WHERE claim_id=? AND relation='contradicts'
                """, (claim_id,)).fetchone()["count"]
                conflicts = db.execute("""
                    SELECT COUNT(*) AS count FROM claim_conflicts
                    WHERE relationship='contradicts' AND (claim_id=? OR other_claim_id=?)
                """, (claim_id, claim_id)).fetchone()["count"]
                if supports < 1:
                    raise ValueError("a claim needs at least one supporting evidence citation before verification")
                if contradictions or conflicts:
                    raise ValueError("a claim with unresolved contradictions cannot be marked verified")
            cursor = db.execute("""
                INSERT INTO claim_verifications(claim_id,verifier,status,rationale)
                VALUES(?,?,?,?)
            """, (claim_id, verifier.strip(), status.value, rationale.strip()))
            db.execute("""
                UPDATE research_claims SET status=?,updated_at=CURRENT_TIMESTAMP WHERE claim_id=?
            """, (status.value, claim_id))
            return int(cursor.lastrowid)

    def get(self, claim_id: int) -> dict[str, Any]:
        if isinstance(claim_id, bool) or not isinstance(claim_id, int) or claim_id < 1:
            raise ValueError("claim_id must be a positive integer")
        with self.store._connect() as db:
            claim = db.execute("SELECT * FROM research_claims WHERE claim_id=?", (claim_id,)).fetchone()
            if claim is None:
                raise KeyError(f"unknown claim: {claim_id}")
            links = db.execute("""
                SELECT l.*,v.content_hash,v.source_url,v.title
                FROM claim_evidence_links l
                JOIN evidence_versions v
                  ON v.evidence_record_id=l.evidence_record_id AND v.version=l.evidence_version
                WHERE l.claim_id=? ORDER BY l.link_id
            """, (claim_id,)).fetchall()
            verifications = db.execute(
                "SELECT * FROM claim_verifications WHERE claim_id=? ORDER BY verification_id",
                (claim_id,),
            ).fetchall()
            conflicts = db.execute("""
                SELECT * FROM claim_conflicts WHERE claim_id=? OR other_claim_id=?
                ORDER BY conflict_id
            """, (claim_id, claim_id)).fetchall()
        return {
            "claim_id": claim["claim_id"], "text": claim["text"],
            "claim_type": claim["claim_type"], "confidence": claim["confidence"],
            "uncertainty_note": claim["uncertainty_note"], "status": claim["status"],
            "created_at": claim["created_at"], "updated_at": claim["updated_at"],
            "evidence": [dict(row) for row in links],
            "verifications": [dict(row) for row in verifications],
            "conflicts": [dict(row) for row in conflicts],
        }

    def search(self, query: str, *, limit: int = 50) -> tuple[dict[str, Any], ...]:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be a non-empty string")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be an integer between 1 and 100")
        escaped = query.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        with self.store._connect() as db:
            rows = db.execute("""
                SELECT claim_id,text,claim_type,confidence,uncertainty_note,status
                FROM research_claims WHERE text LIKE ? ESCAPE '\\'
                ORDER BY updated_at DESC,claim_id DESC LIMIT ?
            """, (f"%{escaped}%", limit)).fetchall()
        return tuple(dict(row) for row in rows)

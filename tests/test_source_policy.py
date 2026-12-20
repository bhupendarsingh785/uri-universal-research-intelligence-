from datetime import datetime, timedelta, timezone

import pytest

from uri_core.source_policy import (
    ReviewDecision, SourceAction, SourcePolicyRecord, SourcePolicyRegistry,
)

NOW = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)


def record(**changes):
    values = dict(
        provider="Example Research", host="research.example",
        terms_url="https://research.example/terms",
        reviewed_at=NOW - timedelta(days=1), expires_at=NOW + timedelta(days=30),
        reviewed_by="operator", decision=ReviewDecision.APPROVED,
        allowed_actions=frozenset({SourceAction.METADATA}),
        permission_basis="Reviewed provider terms; metadata discovery only.",
        provider_license_claim="CC-BY (provider-reported)",
        attribution_required=True,
    )
    values.update(changes)
    return SourcePolicyRecord(**values)


def test_registry_allows_only_explicit_scoped_review(tmp_path):
    registry = SourcePolicyRegistry(tmp_path / "policy.sqlite")
    policy_id = registry.add(record())
    assert registry.evaluate(
        url="https://research.example/article/1", action=SourceAction.METADATA, now=NOW
    )["allowed"] is True
    assert registry.evaluate(
        url="https://research.example/article/1", action=SourceAction.FULL_TEXT, now=NOW
    )["allowed"] is False
    assert registry.evaluate(
        url="https://research.example.evil.test/article", action=SourceAction.METADATA, now=NOW
    )["allowed"] is False
    assert registry.history(policy_id)[0]["event_type"] == "created"


def test_provider_license_claim_alone_does_not_authorize_anything(tmp_path):
    registry = SourcePolicyRegistry(tmp_path / "policy.sqlite")
    registry.add(record(decision=ReviewDecision.DENIED))
    result = registry.evaluate(
        url="https://research.example/a", action=SourceAction.METADATA, now=NOW
    )
    assert result["allowed"] is False


def test_expired_policy_fails_closed(tmp_path):
    registry = SourcePolicyRegistry(tmp_path / "policy.sqlite")
    registry.add(record(expires_at=NOW))
    assert registry.evaluate(
        url="https://research.example/a", action=SourceAction.METADATA, now=NOW
    )["allowed"] is False


def test_policy_revocation_is_immediate_and_audited(tmp_path):
    registry = SourcePolicyRegistry(tmp_path / "policy.sqlite")
    policy_id = registry.add(record())
    registry.revoke(policy_id, reason="Terms changed", revoked_at=NOW)
    assert registry.evaluate(
        url="https://research.example/a", action=SourceAction.METADATA, now=NOW
    )["allowed"] is False
    assert [event["event_type"] for event in registry.history(policy_id)] == [
        "created", "revoked"
    ]


@pytest.mark.parametrize("url", [
    "http://research.example/a",
    "https://user:pass@research.example/a",
    "https://research.example.evil.test/a",
])
def test_invalid_url_or_host_does_not_authorize(tmp_path, url):
    registry = SourcePolicyRegistry(tmp_path / "policy.sqlite")
    registry.add(record())
    assert registry.evaluate(
        url=url, action=SourceAction.METADATA, now=NOW
    )["allowed"] is False


def test_policy_rejects_naive_timestamps_and_bad_action_types():
    with pytest.raises(ValueError, match="timezone-aware"):
        record(reviewed_at=datetime(2026, 12, 19))
    with pytest.raises(TypeError, match="SourceAction"):
        record(allowed_actions={"metadata"})


def test_registry_rejects_nonstandard_ports_and_ambiguous_urls(tmp_path):
    registry = SourcePolicyRegistry(tmp_path / "policy.sqlite")
    registry.add(record())
    for url in (
        "https://research.example:8443/a",
        "https://research.example\\@evil.example/a",
        "https://research.example/a with spaces",
    ):
        assert registry.evaluate(
            url=url, action=SourceAction.METADATA, now=NOW
        )["allowed"] is False


def test_registry_survives_repeated_short_lived_connections(tmp_path):
    registry = SourcePolicyRegistry(tmp_path / "policy.sqlite")
    policy_id = registry.add(record())
    for _ in range(100):
        assert registry.evaluate(
            url="https://research.example/a", action=SourceAction.METADATA, now=NOW
        )["allowed"] is True
    assert len(registry.history(policy_id)) == 1


def test_new_host_decision_supersedes_prior_approval_even_when_denied(tmp_path):
    registry = SourcePolicyRegistry(tmp_path / "policy.sqlite")
    approved_id = registry.add(record())
    denied_id = registry.add(record(
        decision=ReviewDecision.DENIED,
        reviewed_at=NOW,
        expires_at=NOW + timedelta(days=10),
        permission_basis="Operator denied after terms review.",
    ))
    assert registry.evaluate(
        url="https://research.example/a", action=SourceAction.METADATA, now=NOW
    )["allowed"] is False
    assert [event["event_type"] for event in registry.history(approved_id)] == [
        "created", "superseded"
    ]
    assert registry.history(approved_id)[-1]["payload"]["superseded_by"] == denied_id


def test_policy_event_history_rejects_update_and_delete(tmp_path):
    import sqlite3
    registry = SourcePolicyRegistry(tmp_path / "policy.sqlite")
    policy_id = registry.add(record())
    with sqlite3.connect(registry.database) as db:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            db.execute(
                "UPDATE source_policy_events SET event_type='tampered' WHERE policy_id=?",
                (policy_id,),
            )
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            db.execute("DELETE FROM source_policy_events WHERE policy_id=?", (policy_id,))

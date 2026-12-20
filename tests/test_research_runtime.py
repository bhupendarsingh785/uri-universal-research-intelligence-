from datetime import datetime, timedelta, timezone

import pytest

from uri_core.acquisition import AcquisitionStatus, SourcePolicy
from uri_core.research_runtime import create_research_runtime
from uri_core.source_policy import (
    ReviewDecision, SourceAction, SourcePolicyRecord, SourcePolicyRegistry,
)


def _approved_registry(path):
    now = datetime.now(timezone.utc)
    registry = SourcePolicyRegistry(path)
    registry.add(SourcePolicyRecord(
        provider="Example", host="research.example",
        terms_url="https://research.example/terms",
        reviewed_at=now - timedelta(minutes=1),
        expires_at=now + timedelta(days=1),
        reviewed_by="operator", decision=ReviewDecision.APPROVED,
        allowed_actions=frozenset({SourceAction.METADATA}),
        permission_basis="Explicit operator approval for metadata discovery only.",
    ))
    return registry


def _policy():
    return SourcePolicy(
        allowed_hosts=frozenset({"research.example"}),
        terms_reviewed_hosts=frozenset({"research.example"}),
    )


def test_runtime_requires_a_real_policy_registry(tmp_path):
    with pytest.raises(TypeError, match="SourcePolicyRegistry"):
        create_research_runtime(
            acquisition_policy=_policy(),
            source_policy_registry=None,
        )


def test_runtime_denies_unapproved_action_before_dns_or_network(tmp_path):
    registry = _approved_registry(tmp_path / "policy.sqlite")

    def forbidden_resolver(*args, **kwargs):
        pytest.fail("DNS must not run when source policy denies the action")

    runtime = create_research_runtime(
        acquisition_policy=_policy(),
        source_policy_registry=registry,
        source_action=SourceAction.FULL_TEXT,
        resolver=forbidden_resolver,
    )
    result = runtime.fetcher.fetch("https://research.example/paper")
    assert result.status is AcquisitionStatus.BLOCKED
    assert "source policy denied" in result.detail


def test_runtime_allows_only_explicitly_approved_action(tmp_path):
    registry = _approved_registry(tmp_path / "policy.sqlite")
    runtime = create_research_runtime(
        acquisition_policy=_policy(),
        source_policy_registry=registry,
        source_action=SourceAction.METADATA,
        resolver=lambda *args, **kwargs: pytest.fail(
            "this test must not reach DNS; use the low-level opener seam in transport tests"
        ),
    )
    result = runtime.fetcher.fetch("https://research.example/paper")
    assert result.status is AcquisitionStatus.BLOCKED
    assert "network" in (result.detail or "").lower() or "failed" in (result.detail or "").lower()

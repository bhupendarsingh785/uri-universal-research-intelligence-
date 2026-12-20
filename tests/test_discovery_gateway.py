from datetime import datetime, timedelta, timezone
import socket
from urllib.request import Request

import pytest

from uri_core.discovery_gateway import DiscoveryGateway, DEFAULT_DISCOVERY_HOSTS, create_policy_enforced_discovery
from uri_core.source_policy import ReviewDecision, SourceAction, SourcePolicyRecord, SourcePolicyRegistry


def _registry(path, hosts):
    now = datetime.now(timezone.utc)
    registry = SourcePolicyRegistry(path)
    for host in hosts:
        registry.add(SourcePolicyRecord(
            provider=host, host=host, terms_url=f"https://{host}/terms",
            reviewed_at=now - timedelta(minutes=1), expires_at=now + timedelta(days=1),
            reviewed_by="operator", decision=ReviewDecision.APPROVED,
            allowed_actions=frozenset({SourceAction.METADATA}),
            permission_basis="Explicit metadata-only operator approval.",
        ))
    return registry


def test_gateway_requires_registry_and_exact_allowlist(tmp_path):
    with pytest.raises(TypeError, match="SourcePolicyRegistry"):
        DiscoveryGateway(source_policy_registry=None)
    registry = _registry(tmp_path / "policy.sqlite", ["api.crossref.org"])
    gateway = DiscoveryGateway(source_policy_registry=registry, allowed_hosts=frozenset({"api.crossref.org"}))
    with pytest.raises(OSError, match="rejected"):
        gateway(Request("https://api.crossref.org.evil.test/works"))


def test_gateway_denies_missing_policy_before_dns(tmp_path):
    registry = SourcePolicyRegistry(tmp_path / "policy.sqlite")
    def forbidden_resolver(*args, **kwargs):
        pytest.fail("DNS must not run before policy approval")
    gateway = DiscoveryGateway(source_policy_registry=registry, resolver=forbidden_resolver)
    with pytest.raises(OSError, match="blocked"):
        gateway(Request("https://api.crossref.org/works"))


def test_gateway_approved_request_uses_pinned_resolver(tmp_path):
    registry = _registry(tmp_path / "policy.sqlite", ["api.crossref.org"])
    calls = []
    def controlled_resolver(host, port, type):
        calls.append((host, port, type))
        raise OSError("controlled resolver failure")
    gateway = DiscoveryGateway(source_policy_registry=registry, resolver=controlled_resolver)
    with pytest.raises(OSError, match="network_error"):
        gateway(Request("https://api.crossref.org/works"))
    assert calls == [("api.crossref.org", 443, socket.SOCK_STREAM)]


def test_provider_factory_routes_every_provider_through_one_gateway(tmp_path):
    registry = _registry(tmp_path / "policy.sqlite", DEFAULT_DISCOVERY_HOSTS)
    discovery = create_policy_enforced_discovery(
        source_policy_registry=registry, mailto="uri@example.org", email="uri@example.org"
    )
    openers = {id(provider._opener) for provider in discovery.providers}
    assert len(openers) == 1
    assert len(discovery.providers) == 5
    assert all(provider._opener.__class__ is DiscoveryGateway for provider in discovery.providers)

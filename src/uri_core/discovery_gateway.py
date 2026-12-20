"""Policy-enforced, DNS-pinned HTTPS gateway for scholarly discovery.

Provider adapters receive this callable as their opener. It routes all requests
through TextSourceFetcher, so source review, exact-host allowlisting, DNS/IP
validation, TLS hostname verification, redirect refusal and response limits
share the acquisition transport instead of provider-specific urllib defaults.
"""
from __future__ import annotations

from email.message import Message
from typing import Callable
from urllib.request import Request

from .acquisition import SourcePolicy, TextSourceFetcher
from .source_policy import SourceAction, SourcePolicyRegistry


DEFAULT_DISCOVERY_HOSTS = frozenset({
    "api.crossref.org",
    "export.arxiv.org",
    "www.ebi.ac.uk",
    "api.openalex.org",
    "eutils.ncbi.nlm.nih.gov",
})


class _GatewayResponse:
    """Small urllib-compatible response wrapper over a verified acquisition."""

    def __init__(self, status: int, content_type: str, payload: bytes) -> None:
        self.status = status
        self.headers = Message()
        self.headers["Content-Type"] = content_type or "application/octet-stream"
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, size: int = -1) -> bytes:
        if size is None or size < 0:
            size = len(self._payload)
        return self._payload[:size]


class DiscoveryGateway:
    """Callable opener for discovery providers, backed by the shared secure fetcher.

    Each exact host must be allow-listed and have an active, unexpired METADATA
    approval in source_policy_registry. Production uses the pinned transport.
    """

    def __init__(
        self, *, source_policy_registry: SourcePolicyRegistry,
        allowed_hosts: frozenset[str] = DEFAULT_DISCOVERY_HOSTS,
        max_bytes: int = 2_000_000, timeout_seconds: float = 15.0,
        resolver: Callable | None = None,
    ) -> None:
        if not isinstance(source_policy_registry, SourcePolicyRegistry):
            raise TypeError("source_policy_registry must be a SourcePolicyRegistry")
        if not isinstance(allowed_hosts, (set, frozenset)) or not allowed_hosts:
            raise ValueError("allowed_hosts must be a non-empty set of exact host names")
        normalized = frozenset(
            host.strip().lower().rstrip(".") for host in allowed_hosts
            if isinstance(host, str) and host.strip()
        )
        if len(normalized) != len(allowed_hosts):
            raise ValueError("allowed_hosts must contain only non-empty host names")
        self.allowed_hosts = normalized
        policy = SourcePolicy(
            allowed_hosts=normalized, terms_reviewed_hosts=normalized,
            max_bytes=max_bytes, timeout_seconds=timeout_seconds,
        )
        kwargs = {
            "policy": policy,
            "source_policy_registry": source_policy_registry,
            "source_action": SourceAction.METADATA,
        }
        if resolver is not None:
            kwargs["resolver"] = resolver
        self._fetcher = TextSourceFetcher(**kwargs)

    def __call__(self, request: Request, timeout: float | None = None) -> _GatewayResponse:
        if not isinstance(request, Request):
            raise TypeError("discovery gateway accepts urllib Request objects only")
        if request.get_method() != "GET":
            raise ValueError("discovery gateway permits GET requests only")
        result = self._fetcher.fetch(request.full_url)
        if result.status.value != "success":
            raise OSError(
                f"discovery gateway rejected request: {result.status.value}"
                + (f" (HTTP {result.http_status})" if result.http_status else "")
            )
        payload = (result.text or "").encode("utf-8")
        return _GatewayResponse(200, result.content_type or "application/octet-stream", payload)


def create_policy_enforced_discovery(
    *, source_policy_registry: SourcePolicyRegistry, mailto: str, email: str,
    openalex_api_key: str | None = None, pubmed_api_key: str | None = None,
    rate_limiter=None,
    allowed_hosts: frozenset[str] = DEFAULT_DISCOVERY_HOSTS,
    max_bytes: int = 2_000_000, timeout_seconds: float = 15.0,
    resolver: Callable | None = None,
):
    """Build all bundled scholarly providers on one mandatory secure gateway."""
    from .discovery import (
        ArxivProvider, CrossrefProvider, EuropePMCProvider, OpenAlexProvider,
        PubMedProvider, SourceDiscovery,
    )
    gateway = DiscoveryGateway(
        source_policy_registry=source_policy_registry, allowed_hosts=allowed_hosts,
        max_bytes=max_bytes, timeout_seconds=timeout_seconds, resolver=resolver,
    )
    providers = (
        CrossrefProvider(mailto=mailto, timeout=timeout_seconds, opener=gateway, rate_limiter=rate_limiter),
        ArxivProvider(timeout=timeout_seconds, opener=gateway, rate_limiter=rate_limiter),
        EuropePMCProvider(timeout=timeout_seconds, opener=gateway, rate_limiter=rate_limiter),
        OpenAlexProvider(mailto=mailto, api_key=openalex_api_key, timeout=timeout_seconds, opener=gateway, rate_limiter=rate_limiter),
        PubMedProvider(email=email, api_key=pubmed_api_key, timeout=timeout_seconds, opener=gateway, rate_limiter=rate_limiter),
    )
    return SourceDiscovery(providers)

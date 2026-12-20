"""Safe production composition for URI research execution.

This module is the supported production entry point: callers must provide an
operator-reviewed SourcePolicyRegistry. Low-level primitives remain available
for deterministic tests and specialized integrations, but should not be wired
directly into production request handlers.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .acquisition import SourcePolicy, TextSourceFetcher
from .plan_runner import ResearchPlanRunner
from .source_policy import SourceAction, SourcePolicyRegistry
from .discovery_gateway import DEFAULT_DISCOVERY_HOSTS, create_policy_enforced_discovery


@dataclass(frozen=True, slots=True)
class ResearchRuntime:
    """A research runner and its policy-enforcing acquisition gateway."""

    fetcher: TextSourceFetcher
    runner: ResearchPlanRunner
    discovery: object | None = None


def create_research_runtime(
    *,
    acquisition_policy: SourcePolicy,
    source_policy_registry: SourcePolicyRegistry,
    source_action: SourceAction = SourceAction.FULL_TEXT,
    resolver: Callable | None = None,
    discovery_email: str | None = None,
    openalex_api_key: str | None = None,
    pubmed_api_key: str | None = None,
    rate_limiter=None,
    discovery_hosts: frozenset[str] = DEFAULT_DISCOVERY_HOSTS,
) -> ResearchRuntime:
    """Build the supported production runtime with fail-closed source review.

    No network request is made during construction. Every fetch evaluates the
    registry for the requested URL and action before DNS resolution or opening
    a transport. The registry must contain an explicit, current approval.
    """
    if not isinstance(acquisition_policy, SourcePolicy):
        raise TypeError("acquisition_policy must be a SourcePolicy")
    if not isinstance(source_policy_registry, SourcePolicyRegistry):
        raise TypeError("source_policy_registry must be a SourcePolicyRegistry")
    if not isinstance(source_action, SourceAction):
        raise TypeError("source_action must be a SourceAction")

    kwargs = {
        "policy": acquisition_policy,
        "source_policy_registry": source_policy_registry,
        "source_action": source_action,
    }
    if resolver is not None:
        if not callable(resolver):
            raise TypeError("resolver must be callable or None")
        kwargs["resolver"] = resolver

    fetcher = TextSourceFetcher(**kwargs)
    discovery = None
    if discovery_email is not None:
        if not isinstance(discovery_email, str) or "@" not in discovery_email:
            raise ValueError("discovery_email must be a valid contact email")
        discovery = create_policy_enforced_discovery(
            source_policy_registry=source_policy_registry,
            mailto=discovery_email, email=discovery_email,
            openalex_api_key=openalex_api_key, pubmed_api_key=pubmed_api_key,
            rate_limiter=rate_limiter, allowed_hosts=discovery_hosts,
            timeout_seconds=acquisition_policy.timeout_seconds, resolver=resolver,
        )
    elif openalex_api_key is not None or pubmed_api_key is not None or rate_limiter is not None:
        raise ValueError("discovery credentials and rate_limiter require discovery_email")
    return ResearchRuntime(fetcher=fetcher, runner=ResearchPlanRunner(fetcher), discovery=discovery)

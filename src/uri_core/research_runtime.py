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


@dataclass(frozen=True, slots=True)
class ResearchRuntime:
    """A research runner and its policy-enforcing acquisition gateway."""

    fetcher: TextSourceFetcher
    runner: ResearchPlanRunner


def create_research_runtime(
    *,
    acquisition_policy: SourcePolicy,
    source_policy_registry: SourcePolicyRegistry,
    source_action: SourceAction = SourceAction.FULL_TEXT,
    resolver: Callable | None = None,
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
    return ResearchRuntime(fetcher=fetcher, runner=ResearchPlanRunner(fetcher))

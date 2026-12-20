"""End-to-end execution bridge from a validated plan to the safe research runner.

The bridge accepts an injected fetcher; it never constructs an unrestricted
network client or changes the source policy. Candidate URLs are still checked
by the fetcher's SourcePolicy at execution time.
"""
from __future__ import annotations

from .research import MultiTopicResearchRunner, TopicSourceResult
from .research_plan import ResearchPlan


class ResearchPlanRunner:
    """Execute a ResearchPlan using its worker bound and an injected fetcher."""

    def __init__(self, fetcher) -> None:
        if not callable(getattr(fetcher, "fetch", None)):
            raise TypeError("fetcher must provide a callable fetch(url) method")
        self._fetcher = fetcher

    def run(self, plan: ResearchPlan) -> tuple[TopicSourceResult, ...]:
        """Run every candidate source in a validated plan.

        The plan is descriptive, not an authorization grant. The injected
        fetcher remains responsible for allow-list, terms-review, HTTPS,
        timeout, redirect, content-type, and byte-limit enforcement.
        """
        if not isinstance(plan, ResearchPlan):
            raise TypeError("plan must be a ResearchPlan")
        runner = MultiTopicResearchRunner(
            self._fetcher,
            max_workers=plan.max_workers,
        )
        return runner.run(plan.sources_by_topic())

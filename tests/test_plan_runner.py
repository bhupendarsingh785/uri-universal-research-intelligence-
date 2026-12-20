from __future__ import annotations

import pytest

from uri_core.acquisition import AcquisitionResult, AcquisitionStatus
from uri_core.research_plan import ResearchPlan, ResearchTopic
from uri_core.plan_runner import ResearchPlanRunner


class RecordingFetcher:
    def __init__(self, blocked=()):
        self.calls = []
        self.blocked = set(blocked)

    def fetch(self, url):
        self.calls.append(url)
        status = AcquisitionStatus.BLOCKED if url in self.blocked else AcquisitionStatus.SUCCESS
        return AcquisitionResult(url=url, status=status, text=None if status is AcquisitionStatus.BLOCKED else "ok")


def make_plan(workers=2):
    return ResearchPlan(
        goal="Evaluate evidence across AI and materials",
        topics=(
            ResearchTopic("AI", ("What works?",), ("https://ai.example/paper",)),
            ResearchTopic("Materials", ("What is measured?",), ("https://materials.example/data",)),
        ),
        max_workers=workers,
    )


def test_plan_runner_executes_all_plan_sources_and_preserves_topics():
    fetcher = RecordingFetcher()
    results = ResearchPlanRunner(fetcher).run(make_plan())

    assert [(r.topic, r.source_url) for r in results] == [
        ("AI", "https://ai.example/paper"),
        ("Materials", "https://materials.example/data"),
    ]
    assert set(fetcher.calls) == {
        "https://ai.example/paper",
        "https://materials.example/data",
    }
    assert all(r.acquisition.status is AcquisitionStatus.SUCCESS for r in results)


def test_plan_runner_preserves_fetcher_policy_outcomes():
    blocked_url = "https://materials.example/data"
    results = ResearchPlanRunner(RecordingFetcher(blocked=(blocked_url,))).run(make_plan())

    assert results[0].acquisition.status is AcquisitionStatus.SUCCESS
    assert results[1].acquisition.status is AcquisitionStatus.BLOCKED


def test_plan_runner_rejects_non_plan_input():
    with pytest.raises(TypeError, match="ResearchPlan"):
        ResearchPlanRunner(RecordingFetcher()).run({"AI": ("https://ai.example",)})


def test_plan_runner_requires_fetcher_contract():
    with pytest.raises(TypeError, match="fetch"):
        ResearchPlanRunner(object())

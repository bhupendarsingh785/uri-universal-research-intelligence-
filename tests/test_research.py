from __future__ import annotations

from collections import Counter

import pytest

from uri_core.acquisition import AcquisitionResult, AcquisitionStatus
from uri_core.research import MultiTopicResearchRunner


class FakeFetcher:
    def __init__(self, failures=()):
        self.calls = []
        self.failures = set(failures)

    def fetch(self, url):
        self.calls.append(url)
        if url in self.failures:
            raise OSError("private transport detail")
        return AcquisitionResult(
            url=url, status=AcquisitionStatus.SUCCESS, text=f"content:{url}"
        )


def test_runs_multiple_topics_and_sources_with_stable_output_order():
    fetcher = FakeFetcher()
    runner = MultiTopicResearchRunner(fetcher, max_workers=3)

    results = runner.run({
        "Semiconductors": ["https://a.example/paper", "https://b.example/dataset"],
        "Robotics": ["https://c.example/paper"],
    })

    assert [(item.topic, item.source_url) for item in results] == [
        ("Semiconductors", "https://a.example/paper"),
        ("Semiconductors", "https://b.example/dataset"),
        ("Robotics", "https://c.example/paper"),
    ]
    assert all(item.acquisition.status is AcquisitionStatus.SUCCESS for item in results)
    assert Counter(fetcher.calls) == Counter({
        "https://a.example/paper": 1,
        "https://b.example/dataset": 1,
        "https://c.example/paper": 1,
    })


def test_shared_source_is_fetched_once_and_linked_to_each_topic():
    fetcher = FakeFetcher()
    runner = MultiTopicResearchRunner(fetcher)

    results = runner.run({
        "AI": ["https://shared.example/review"],
        "Materials": ["https://shared.example/review"],
    })

    assert len(fetcher.calls) == 1
    assert [item.topic for item in results] == ["AI", "Materials"]
    assert results[0].acquisition is results[1].acquisition


def test_one_source_failure_does_not_abort_other_topics():
    failed_url = "https://unavailable.example/paper"
    fetcher = FakeFetcher(failures=[failed_url])
    runner = MultiTopicResearchRunner(fetcher, max_workers=2)

    results = runner.run({
        "AI": [failed_url],
        "Electronics": ["https://ok.example/spec"],
    })

    assert results[0].acquisition.status is AcquisitionStatus.NETWORK_ERROR
    assert results[0].acquisition.detail == "source fetch failed; see protected operational logs"
    assert results[1].acquisition.status is AcquisitionStatus.SUCCESS


@pytest.mark.parametrize("plan", [{}, {"": ["https://a.example"]}, {"AI": []},
                                  {"AI": "https://a.example"}, {"AI": [""]}])
def test_rejects_invalid_research_plans(plan):
    with pytest.raises(ValueError):
        MultiTopicResearchRunner(FakeFetcher()).run(plan)


def test_rejects_duplicate_topics_and_duplicate_urls():
    runner = MultiTopicResearchRunner(FakeFetcher())
    with pytest.raises(ValueError, match="duplicate topic"):
        runner.run({"AI": ["https://a.example"], " ai ": ["https://b.example"]})
    with pytest.raises(ValueError, match="duplicate source URL"):
        runner.run({"AI": ["https://a.example", "https://a.example"]})


@pytest.mark.parametrize("workers", [0, 17])
def test_rejects_unbounded_worker_counts(workers):
    with pytest.raises(ValueError):
        MultiTopicResearchRunner(FakeFetcher(), max_workers=workers)

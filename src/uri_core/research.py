"""Multi-topic research execution with bounded concurrency and failure isolation.

This layer coordinates an injected, policy-enforcing fetcher. It does not bypass
source allow-lists, terms review, rate limits, or acquisition safeguards.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Mapping, Sequence

from .acquisition import AcquisitionResult, AcquisitionStatus


@dataclass(frozen=True, slots=True)
class TopicSourceResult:
    """One topic/source outcome, preserving the original source URL."""

    topic: str
    source_url: str
    acquisition: AcquisitionResult


class MultiTopicResearchRunner:
    """Fetch configured sources concurrently while isolating individual failures.

    A URL shared by multiple topics is fetched once per batch, then its outcome
    is associated with each relevant topic. Output order is stable and follows
    the caller's topic/source order, independent of completion order.
    """

    def __init__(self, fetcher, max_workers: int = 4) -> None:
        if not 1 <= max_workers <= 16:
            raise ValueError("max_workers must be between 1 and 16")
        if not callable(getattr(fetcher, "fetch", None)):
            raise TypeError("fetcher must provide a callable fetch(url) method")
        self._fetcher = fetcher
        self._max_workers = max_workers

    @staticmethod
    def _validate_plan(
        sources_by_topic: Mapping[str, Sequence[str]],
    ) -> tuple[tuple[str, tuple[str, ...]], ...]:
        if not isinstance(sources_by_topic, Mapping) or not sources_by_topic:
            raise ValueError("sources_by_topic must be a non-empty mapping")

        plan: list[tuple[str, tuple[str, ...]]] = []
        seen_topics: set[str] = set()
        for topic, urls in sources_by_topic.items():
            if not isinstance(topic, str) or not topic.strip():
                raise ValueError("topic names must be non-empty strings")
            normalized_topic = topic.strip().casefold()
            if normalized_topic in seen_topics:
                raise ValueError("duplicate topic names are not allowed")
            seen_topics.add(normalized_topic)

            if isinstance(urls, (str, bytes)) or not isinstance(urls, Sequence) or not urls:
                raise ValueError(f"topic {topic!r} must have a non-empty sequence of source URLs")
            clean_urls: list[str] = []
            seen_urls: set[str] = set()
            for url in urls:
                if not isinstance(url, str) or not url.strip():
                    raise ValueError("source URLs must be non-empty strings")
                clean_url = url.strip()
                if clean_url in seen_urls:
                    raise ValueError(f"duplicate source URL for topic {topic!r}")
                seen_urls.add(clean_url)
                clean_urls.append(clean_url)
            plan.append((topic.strip(), tuple(clean_urls)))
        return tuple(plan)

    def run(
        self, sources_by_topic: Mapping[str, Sequence[str]]
    ) -> tuple[TopicSourceResult, ...]:
        """Execute a batch and return every topic/source outcome.

        A failed fetch is represented as NETWORK_ERROR so one source cannot
        abort the remaining research tasks. The fetcher remains responsible
        for enforcing its configured source policy.
        """
        plan = self._validate_plan(sources_by_topic)
        unique_urls = tuple(dict.fromkeys(url for _, urls in plan for url in urls))
        outcomes: dict[str, AcquisitionResult] = {}

        with ThreadPoolExecutor(max_workers=min(self._max_workers, len(unique_urls))) as pool:
            futures = {pool.submit(self._fetcher.fetch, url): url for url in unique_urls}
            for future in as_completed(futures):
                url = futures[future]
                try:
                    result = future.result()
                    if not isinstance(result, AcquisitionResult):
                        raise TypeError("fetcher returned an invalid result")
                    outcomes[url] = result
                except Exception:
                    outcomes[url] = AcquisitionResult(
                        url=url,
                        status=AcquisitionStatus.NETWORK_ERROR,
                        detail="source fetch failed; see protected operational logs",
                    )

        return tuple(
            TopicSourceResult(topic=topic, source_url=url, acquisition=outcomes[url])
            for topic, urls in plan
            for url in urls
        )

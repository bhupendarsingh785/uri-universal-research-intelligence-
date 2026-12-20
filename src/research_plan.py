"""Validated, reviewable research-plan contracts.

Plans describe intended work only. They do not fetch sources, grant permissions,
or imply that a source has been approved by the acquisition policy.
"""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True, slots=True)
class ResearchTopic:
    """One research topic with explicit sub-questions and candidate sources."""

    name: str
    subquestions: tuple[str, ...]
    source_urls: tuple[str, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("topic name must be a non-empty string")
        questions = _clean_unique_text(self.subquestions, "subquestions")
        sources = _clean_unique_sources(self.source_urls)
        if not questions:
            raise ValueError("each topic must contain at least one sub-question")
        if not sources:
            raise ValueError("each topic must contain at least one candidate source URL")
        object.__setattr__(self, "name", self.name.strip())
        object.__setattr__(self, "subquestions", questions)
        object.__setattr__(self, "source_urls", sources)


@dataclass(frozen=True, slots=True)
class ResearchPlan:
    """A bounded research request suitable for review before execution."""

    goal: str
    topics: tuple[ResearchTopic, ...]
    max_workers: int = 4

    def __post_init__(self) -> None:
        if not isinstance(self.goal, str) or not self.goal.strip():
            raise ValueError("research goal must be a non-empty string")
        if not isinstance(self.topics, tuple) or not self.topics:
            raise ValueError("topics must be a non-empty tuple of ResearchTopic values")
        if any(not isinstance(topic, ResearchTopic) for topic in self.topics):
            raise TypeError("topics must contain only ResearchTopic values")
        names = [topic.name.casefold() for topic in self.topics]
        if len(names) != len(set(names)):
            raise ValueError("topic names must be unique, ignoring case")
        if isinstance(self.max_workers, bool) or not isinstance(self.max_workers, int):
            raise TypeError("max_workers must be an integer")
        if not 1 <= self.max_workers <= 16:
            raise ValueError("max_workers must be between 1 and 16")
        object.__setattr__(self, "goal", self.goal.strip())

    def sources_by_topic(self) -> dict[str, tuple[str, ...]]:
        """Return a fresh mapping accepted by MultiTopicResearchRunner."""
        return {topic.name: topic.source_urls for topic in self.topics}


def _clean_unique_text(values: tuple[str, ...], field: str) -> tuple[str, ...]:
    if not isinstance(values, tuple):
        raise TypeError(f"{field} must be a tuple of strings")
    cleaned: list[str] = []
    seen: set[str] = set()
    for value in values:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field} must contain only non-empty strings")
        item = value.strip()
        key = item.casefold()
        if key in seen:
            raise ValueError(f"{field} must not contain duplicates")
        seen.add(key)
        cleaned.append(item)
    return tuple(cleaned)


def _clean_unique_sources(values: tuple[str, ...]) -> tuple[str, ...]:
    if not isinstance(values, tuple):
        raise TypeError("source_urls must be a tuple of strings")
    cleaned: list[str] = []
    seen: set[str] = set()
    for value in values:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("source URLs must be non-empty strings")
        url = value.strip()
        parsed = urlsplit(url)
        if parsed.scheme.lower() != "https" or not parsed.hostname:
            raise ValueError("candidate source URLs must be absolute HTTPS URLs")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("candidate source URLs must not contain credentials")
        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError("candidate source URL has an invalid port") from exc
        if port not in (None, 443):
            raise ValueError("candidate source URLs must not use non-standard ports")
        if url in seen:
            raise ValueError("source URLs must not contain duplicates")
        seen.add(url)
        cleaned.append(url)
    return tuple(cleaned)

"""Provider-neutral discovery of scholarly source metadata.

Discovery returns candidate records only. It does not fetch full text, grant
license permissions, or treat metadata as verified scientific evidence.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Protocol


@dataclass(frozen=True, slots=True)
class DiscoveredSource:
    provider: str
    source_id: str
    title: str
    source_url: str
    publisher: str | None = None
    authors: tuple[str, ...] = ()
    published_at: datetime | None = None
    abstract: str | None = None
    license_url: str | None = None
    metadata: dict | None = None


class DiscoveryProvider(Protocol):
    name: str

    def search(self, query: str, limit: int = 10) -> tuple[DiscoveredSource, ...]:
        ...


def _validate_query(query: str, limit: int) -> str:
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50:
        raise ValueError("limit must be an integer between 1 and 50")
    return query.strip()


def _parse_crossref_date(value: dict | None) -> datetime | None:
    if not isinstance(value, dict):
        return None
    parts = value.get("date-parts")
    if not isinstance(parts, list) or not parts or not isinstance(parts[0], list):
        return None
    try:
        values = parts[0]
        year = int(values[0])
        month = int(values[1]) if len(values) > 1 else 1
        day = int(values[2]) if len(values) > 2 else 1
        return datetime(year, month, day, tzinfo=timezone.utc)
    except (ValueError, TypeError, IndexError):
        return None


def _request_json(url: str, timeout: float, opener: Callable) -> dict:
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "URI-Research/0.1"},
    )
    with opener(request, timeout=timeout) as response:
        if int(response.status) != 200:
            raise RuntimeError(f"discovery provider returned HTTP {response.status}")
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("discovery response exceeded 2 MB")
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("discovery provider returned an invalid JSON object")
    return data


class CrossrefProvider:
    """Search Crossref works API; requires a caller-supplied contactable User-Agent."""

    name = "crossref"

    def __init__(
        self,
        mailto: str,
        timeout: float = 10.0,
        opener: Callable = urllib.request.urlopen,
    ) -> None:
        if not isinstance(mailto, str) or "@" not in mailto or any(c.isspace() for c in mailto):
            raise ValueError("mailto must be a valid contact email")
        if not 0 < timeout <= 60:
            raise ValueError("timeout must be greater than 0 and at most 60")
        self.mailto = mailto
        self.timeout = timeout
        self._opener = opener

    def search(self, query: str, limit: int = 10) -> tuple[DiscoveredSource, ...]:
        query = _validate_query(query, limit)
        params = urllib.parse.urlencode({
            "query.bibliographic": query,
            "rows": limit,
            "select": "DOI,title,author,publisher,published,created,URL,license,type",
            "mailto": self.mailto,
        })
        payload = _request_json(
            "https://api.crossref.org/works?" + params, self.timeout, self._opener
        )
        items = payload.get("message", {}).get("items", [])
        if not isinstance(items, list):
            raise ValueError("Crossref response items must be a list")
        results = []
        for item in items[:limit]:
            if not isinstance(item, dict):
                continue
            doi = item.get("DOI")
            title_values = item.get("title")
            title = title_values[0].strip() if isinstance(title_values, list) and title_values and isinstance(title_values[0], str) else ""
            if not doi or not title:
                continue
            authors = tuple(
                " ".join(part for part in (author.get("given"), author.get("family")) if part)
                for author in item.get("author", [])
                if isinstance(author, dict) and (author.get("given") or author.get("family"))
            )
            licenses = item.get("license") or []
            license_url = next(
                (entry.get("URL") for entry in licenses if isinstance(entry, dict) and entry.get("URL")),
                None,
            )
            results.append(DiscoveredSource(
                provider=self.name,
                source_id=str(doi),
                title=title,
                source_url="https://doi.org/" + urllib.parse.quote(str(doi), safe="/"),
                publisher=item.get("publisher"),
                authors=authors,
                published_at=_parse_crossref_date(item.get("published") or item.get("created")),
                license_url=license_url,
                metadata={"type": item.get("type")},
            ))
        return tuple(results)


class ArxivProvider:
    """Search arXiv Atom API using bounded XML parsing (no full-text download)."""

    name = "arxiv"
    _NS = {"atom": "http://www.w3.org/2005/Atom"}

    def __init__(
        self,
        timeout: float = 10.0,
        opener: Callable = urllib.request.urlopen,
    ) -> None:
        if not 0 < timeout <= 60:
            raise ValueError("timeout must be greater than 0 and at most 60")
        self.timeout = timeout
        self._opener = opener

    def search(self, query: str, limit: int = 10) -> tuple[DiscoveredSource, ...]:
        query = _validate_query(query, limit)
        params = urllib.parse.urlencode({
            "search_query": "all:" + query,
            "start": 0,
            "max_results": limit,
            "sortBy": "relevance",
            "sortOrder": "descending",
        })
        request = urllib.request.Request(
            "https://export.arxiv.org/api/query?" + params,
            headers={"Accept": "application/atom+xml", "User-Agent": "URI-Research/0.1"},
        )
        with self._opener(request, timeout=self.timeout) as response:
            if int(response.status) != 200:
                raise RuntimeError(f"arXiv returned HTTP {response.status}")
            raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("arXiv response exceeded 2 MB")
        root = ET.fromstring(raw)
        results = []
        for entry in root.findall("atom:entry", self._NS)[:limit]:
            identifier = (entry.findtext("atom:id", default="", namespaces=self._NS)).strip()
            title = " ".join((entry.findtext("atom:title", default="", namespaces=self._NS)).split())
            if not identifier or not title:
                continue
            authors = tuple(
                name.text.strip() for name in entry.findall("atom:author/atom:name", self._NS)
                if name.text and name.text.strip()
            )
            published = entry.findtext("atom:published", default="", namespaces=self._NS)
            try:
                published_at = datetime.fromisoformat(published.replace("Z", "+00:00"))
            except ValueError:
                published_at = None
            abstract = " ".join(
                (entry.findtext("atom:summary", default="", namespaces=self._NS)).split()
            ) or None
            results.append(DiscoveredSource(
                provider=self.name,
                source_id=identifier,
                title=title,
                source_url=identifier,
                authors=authors,
                published_at=published_at,
                abstract=abstract,
                metadata={"categories": tuple(
                    item.attrib.get("term", "") for item in entry.findall("atom:category", self._NS)
                )},
            ))
        return tuple(results)


class SourceDiscovery:
    """Run explicitly selected providers with per-provider failure isolation."""

    def __init__(self, providers: tuple[DiscoveryProvider, ...]) -> None:
        if not providers:
            raise ValueError("at least one discovery provider is required")
        names = [provider.name for provider in providers]
        if len(names) != len(set(names)):
            raise ValueError("provider names must be unique")
        self.providers = tuple(providers)

    def search(self, query: str, limit_per_provider: int = 10) -> dict[str, tuple[DiscoveredSource, ...]]:
        query = _validate_query(query, limit_per_provider)
        results = {}
        for provider in self.providers:
            try:
                results[provider.name] = provider.search(query, limit_per_provider)
            except Exception as exc:
                # Keep provider failures isolated and visible without exposing response bodies.
                results[provider.name] = ()
                results[provider.name + "_error"] = (str(type(exc).__name__),)
        return results

"""Provider-neutral discovery of scholarly source metadata.

Discovery returns candidate records only. It does not fetch full text, grant
license permissions, or treat metadata as verified scientific evidence.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Protocol


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Refuse implicit provider redirects; destinations need separate review."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _open_no_redirects(request, timeout: float):
    """Open a fixed provider request without following HTTP redirects."""
    opener = urllib.request.build_opener(_NoRedirectHandler())
    return opener.open(request, timeout=timeout)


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


def _wait_for_rate_slot(rate_limiter, provider: str) -> None:
    if rate_limiter is not None:
        wait = getattr(rate_limiter, "wait", None)
        if not callable(wait):
            raise TypeError("rate_limiter must provide wait(provider)")
        wait(provider)


def _validate_query(query: str, limit: int) -> str:
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    if len(query) > 500:
        raise ValueError("query must not exceed 500 characters")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50:
        raise ValueError("limit must be an integer between 1 and 50")
    return query.strip()


def _validate_timeout(timeout: float) -> None:
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 0 < timeout <= 60:
        raise ValueError("timeout must be greater than 0 and at most 60 seconds")


def _read_bounded(response, provider: str) -> bytes:
    if int(response.status) != 200:
        raise RuntimeError(f"{provider} returned HTTP {response.status}")
    raw = response.read(2_000_001)
    if not isinstance(raw, bytes):
        raise ValueError(f"{provider} returned a non-byte response")
    if len(raw) > 2_000_000:
        raise ValueError(f"{provider} response exceeded 2 MB")
    return raw


def _request_json(url: str, timeout: float, opener: Callable) -> dict:
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "URI-Research/0.2"},
    )
    with opener(request, timeout=timeout) as response:
        raw = _read_bounded(response, "discovery provider")
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("discovery provider returned an invalid JSON object")
    return data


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
    except (ValueError, TypeError, IndexError, OverflowError):
        return None


class CrossrefProvider:
    """Search Crossref Works API; requires a caller-supplied contactable User-Agent."""

    name = "crossref"

    def __init__(
        self,
        mailto: str,
        timeout: float = 10.0,
        opener: Callable = _open_no_redirects,
        rate_limiter=None,
    ) -> None:
        if not isinstance(mailto, str) or "@" not in mailto or any(c.isspace() for c in mailto):
            raise ValueError("mailto must be a valid contact email")
        _validate_timeout(timeout)
        self.mailto = mailto
        self.timeout = timeout
        self._opener = opener
        self._rate_limiter = rate_limiter

    def search(self, query: str, limit: int = 10) -> tuple[DiscoveredSource, ...]:
        query = _validate_query(query, limit)
        params = urllib.parse.urlencode({
            "query.bibliographic": query,
            "rows": limit,
            "select": "DOI,title,author,publisher,published,created,URL,license,type",
            "mailto": self.mailto,
        })
        _wait_for_rate_slot(self._rate_limiter, self.name)
        payload = _request_json(
            "https://api.crossref.org/works?" + params, self.timeout, self._opener
        )
        message = payload.get("message")
        items = message.get("items", []) if isinstance(message, dict) else []
        if not isinstance(items, list):
            raise ValueError("Crossref response items must be a list")
        results = []
        for item in items[:limit]:
            if not isinstance(item, dict):
                continue
            doi = item.get("DOI")
            title_values = item.get("title")
            title = title_values[0].strip() if (
                isinstance(title_values, list) and title_values and isinstance(title_values[0], str)
            ) else ""
            if not isinstance(doi, str) or not doi.strip() or not title:
                continue
            raw_authors = item.get("author")
            authors = tuple(
                " ".join(
                    part for part in (author.get("given"), author.get("family"))
                    if isinstance(part, str) and part.strip()
                )
                for author in raw_authors
                if isinstance(author, dict) and (author.get("given") or author.get("family"))
            ) if isinstance(raw_authors, list) else ()
            licenses = item.get("license")
            license_url = next(
                (entry.get("URL") for entry in licenses
                 if isinstance(entry, dict) and isinstance(entry.get("URL"), str)),
                None,
            ) if isinstance(licenses, list) else None
            publisher = item.get("publisher")
            results.append(DiscoveredSource(
                provider=self.name,
                source_id=doi.strip(),
                title=title,
                source_url="https://doi.org/" + urllib.parse.quote(doi.strip(), safe="/"),
                publisher=publisher if isinstance(publisher, str) else None,
                authors=tuple(author for author in authors if author),
                published_at=_parse_crossref_date(item.get("published") or item.get("created")),
                license_url=license_url,
                metadata={"type": item.get("type")},
            ))
        return tuple(results)


class ArxivProvider:
    """Search arXiv Atom API; does not retrieve paper PDFs."""

    name = "arxiv"
    _NS = {"atom": "http://www.w3.org/2005/Atom"}

    def __init__(
        self,
        timeout: float = 10.0,
        opener: Callable = _open_no_redirects,
        rate_limiter=None,
    ) -> None:
        _validate_timeout(timeout)
        self.timeout = timeout
        self._opener = opener
        self._rate_limiter = rate_limiter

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
            headers={"Accept": "application/atom+xml", "User-Agent": "URI-Research/0.2"},
        )
        _wait_for_rate_slot(self._rate_limiter, self.name)
        with self._opener(request, timeout=self.timeout) as response:
            raw = _read_bounded(response, "arXiv")
        root = ET.fromstring(raw)
        results = []
        for entry in root.findall("atom:entry", self._NS)[:limit]:
            identifier = entry.findtext("atom:id", default="", namespaces=self._NS).strip()
            title = " ".join(entry.findtext(
                "atom:title", default="", namespaces=self._NS
            ).split())
            if not identifier.startswith("https://arxiv.org/abs/") or not title:
                continue
            authors = tuple(
                name.text.strip() for name in entry.findall("atom:author/atom:name", self._NS)
                if name.text and name.text.strip()
            )
            published = entry.findtext("atom:published", default="", namespaces=self._NS)
            try:
                published_at = datetime.fromisoformat(published.replace("Z", "+00:00"))
                if published_at.tzinfo is None:
                    published_at = None
            except (ValueError, TypeError):
                published_at = None
            abstract = " ".join(
                entry.findtext("atom:summary", default="", namespaces=self._NS).split()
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
                    item.attrib.get("term", "")
                    for item in entry.findall("atom:category", self._NS)
                    if item.attrib.get("term")
                )},
            ))
        return tuple(results)


class EuropePMCProvider:
    """Search Europe PMC metadata/abstracts; never downloads full text or XML."""

    name = "europe_pmc"

    def __init__(
        self,
        timeout: float = 10.0,
        opener: Callable = _open_no_redirects,
        rate_limiter=None,
    ) -> None:
        _validate_timeout(timeout)
        self.timeout = timeout
        self._opener = opener
        self._rate_limiter = rate_limiter

    def search(self, query: str, limit: int = 10) -> tuple[DiscoveredSource, ...]:
        query = _validate_query(query, limit)
        params = urllib.parse.urlencode({
            "query": query,
            "format": "json",
            "pageSize": limit,
            "resultType": "core",
        })
        _wait_for_rate_slot(self._rate_limiter, self.name)
        payload = _request_json(
            "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + params,
            self.timeout,
            self._opener,
        )
        results_data = payload.get("resultList")
        items = results_data.get("result", []) if isinstance(results_data, dict) else []
        if not isinstance(items, list):
            raise ValueError("Europe PMC response result list must be a list")
        results = []
        for item in items[:limit]:
            if not isinstance(item, dict):
                continue
            title = item.get("title")
            if not isinstance(title, str) or not title.strip():
                continue
            pmid = item.get("pmid")
            pmcid = item.get("pmcid")
            doi = item.get("doi")
            if isinstance(doi, str) and doi.strip():
                source_id = "doi:" + doi.strip()
                source_url = "https://doi.org/" + urllib.parse.quote(doi.strip(), safe="/")
            elif isinstance(pmcid, str) and pmcid.strip():
                source_id = "pmcid:" + pmcid.strip()
                source_url = "https://europepmc.org/article/PMC/" + urllib.parse.quote(pmcid.strip())
            elif isinstance(pmid, str) and pmid.strip():
                source_id = "pmid:" + pmid.strip()
                source_url = "https://europepmc.org/article/MED/" + urllib.parse.quote(pmid.strip())
            else:
                continue
            raw_authors = item.get("authorList")
            author_items = raw_authors.get("author", []) if isinstance(raw_authors, dict) else []
            authors = tuple(
                author["fullName"].strip()
                for author in author_items
                if isinstance(author, dict) and isinstance(author.get("fullName"), str)
                and author["fullName"].strip()
            ) if isinstance(author_items, list) else ()
            date_value = item.get("firstPublicationDate")
            try:
                published_at = datetime.fromisoformat(date_value).replace(tzinfo=timezone.utc) if isinstance(date_value, str) else None
            except ValueError:
                published_at = None
            abstract = item.get("abstractText")
            journal = item.get("journalTitle")
            results.append(DiscoveredSource(
                provider=self.name,
                source_id=source_id,
                title=title.strip(),
                source_url=source_url,
                publisher=journal if isinstance(journal, str) else None,
                authors=authors,
                published_at=published_at,
                abstract=abstract.strip() if isinstance(abstract, str) and abstract.strip() else None,
                metadata={
                    "pmid": pmid,
                    "pmcid": pmcid,
                    "doi": doi,
                    "is_open_access": item.get("isOpenAccess"),
                    "license": item.get("license"),
                },
            ))
        return tuple(results)


class OpenAlexProvider:
    """Search OpenAlex Works metadata; no full-text or dataset downloads."""

    name = "openalex"

    def __init__(
        self,
        mailto: str | None = None,
        api_key: str | None = None,
        timeout: float = 10.0,
        opener: Callable = _open_no_redirects,
        rate_limiter=None,
    ) -> None:
        _validate_timeout(timeout)
        if mailto is not None and (
            not isinstance(mailto, str) or "@" not in mailto
            or any(character.isspace() for character in mailto)
        ):
            raise ValueError("mailto must be a valid contact email or None")
        if api_key is not None and (
            not isinstance(api_key, str) or not api_key.strip()
            or any(character.isspace() for character in api_key)
        ):
            raise ValueError("api_key must be a non-empty token or None")
        self.mailto = mailto
        self.api_key = api_key
        self.timeout = timeout
        self._opener = opener
        self._rate_limiter = rate_limiter

    def search(self, query: str, limit: int = 10) -> tuple[DiscoveredSource, ...]:
        query = _validate_query(query, limit)
        params = {"search": query, "per-page": limit}
        if self.mailto:
            params["mailto"] = self.mailto
        url = "https://api.openalex.org/works?" + urllib.parse.urlencode(params)
        headers = {"Accept": "application/json", "User-Agent": (
            "URI-Research/0.3" + (f" (mailto:{self.mailto})" if self.mailto else "")
        )}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        request = urllib.request.Request(url, headers=headers)
        _wait_for_rate_slot(self._rate_limiter, self.name)
        with self._opener(request, timeout=self.timeout) as response:
            raw = _read_bounded(response, "OpenAlex")
            rate_headers = {
                name: response.headers.get(name)
                for name in ("X-RateLimit-Limit", "X-RateLimit-Remaining",
                             "X-RateLimit-Credits-Used", "X-RateLimit-Reset",
                             "Retry-After")
                if getattr(response, "headers", None) is not None
                and response.headers.get(name) is not None
            }
        payload = json.loads(raw.decode("utf-8"))
        items = payload.get("results") if isinstance(payload, dict) else None
        if not isinstance(items, list):
            raise ValueError("OpenAlex response results must be a list")
        results = []
        for item in items[:limit]:
            if not isinstance(item, dict):
                continue
            openalex_id = item.get("id")
            title = item.get("title")
            if not isinstance(openalex_id, str) or not openalex_id.startswith(
                "https://openalex.org/W"
            ) or not isinstance(title, str) or not title.strip():
                continue
            doi = item.get("doi")
            if isinstance(doi, str) and doi.startswith("https://doi.org/"):
                source_url = doi
            else:
                source_url = openalex_id
            authorships = item.get("authorships")
            authors = tuple(
                author["author"]["display_name"].strip()
                for author in authorships
                if isinstance(author, dict) and isinstance(author.get("author"), dict)
                and isinstance(author["author"].get("display_name"), str)
                and author["author"]["display_name"].strip()
            ) if isinstance(authorships, list) else ()
            primary = item.get("primary_location")
            source = primary.get("source") if isinstance(primary, dict) else None
            publisher = source.get("display_name") if isinstance(source, dict) else None
            oa = item.get("open_access")
            license_claim = oa.get("license") if isinstance(oa, dict) else None
            publication_year = item.get("publication_year")
            try:
                published_at = datetime(int(publication_year), 1, 1, tzinfo=timezone.utc)
            except (TypeError, ValueError, OverflowError):
                published_at = None
            results.append(DiscoveredSource(
                provider=self.name,
                source_id=openalex_id.rsplit("/", 1)[-1],
                title=title.strip(),
                source_url=source_url,
                publisher=publisher if isinstance(publisher, str) else None,
                authors=authors,
                published_at=published_at,
                abstract=None,
                license_url=None,
                metadata={
                    "doi": doi,
                    "openalex_id": openalex_id,
                    "is_oa": oa.get("is_oa") if isinstance(oa, dict) else None,
                    "provider_license_claim": license_claim,
                    "rate_limit_headers": rate_headers,
                },
            ))
        return tuple(results)



class PubMedProvider:
    """Search PubMed through NCBI E-utilities; returns citation metadata only.

    Requests are deliberately sequential. Inject a shared rate_limiter for
    cross-worker request pacing in multi-worker deployments.
    """

    name = "pubmed"

    def __init__(
        self,
        *,
        email: str,
        tool: str = "URIResearch",
        api_key: str | None = None,
        timeout: float = 10.0,
        opener: Callable = _open_no_redirects,
        rate_limiter=None,
    ) -> None:
        _validate_timeout(timeout)
        if not isinstance(email, str) or "@" not in email or any(c.isspace() for c in email):
            raise ValueError("email must be a valid contact email")
        if not isinstance(tool, str) or not tool.strip() or any(c.isspace() for c in tool):
            raise ValueError("tool must be a non-empty identifier without spaces")
        if api_key is not None and (
            not isinstance(api_key, str) or not api_key.strip()
            or any(c.isspace() for c in api_key)
        ):
            raise ValueError("api_key must be a non-empty token or None")
        self.email = email
        self.tool = tool
        self.api_key = api_key
        self.timeout = timeout
        self._opener = opener
        self._rate_limiter = rate_limiter

    def _request(self, endpoint: str, params: dict[str, str], accept: str) -> bytes:
        values = dict(params)
        values.update({"email": self.email, "tool": self.tool})
        if self.api_key:
            values["api_key"] = self.api_key
        url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/" + endpoint
        request = urllib.request.Request(
            url + "?" + urllib.parse.urlencode(values),
            headers={"Accept": accept, "User-Agent": "URI-Research/0.4"},
        )
        _wait_for_rate_slot(self._rate_limiter, self.name)
        with self._opener(request, timeout=self.timeout) as response:
            return _read_bounded(response, "PubMed E-utilities")

    def search(self, query: str, limit: int = 10) -> tuple[DiscoveredSource, ...]:
        query = _validate_query(query, limit)
        search_payload = json.loads(self._request(
            "esearch.fcgi",
            {"db": "pubmed", "term": query, "retmax": str(limit), "retmode": "json"},
            "application/json",
        ).decode("utf-8"))
        esearch = search_payload.get("esearchresult") if isinstance(search_payload, dict) else None
        id_list = esearch.get("idlist") if isinstance(esearch, dict) else None
        if not isinstance(id_list, list):
            raise ValueError("PubMed ESearch response idlist must be a list")
        pmids = [item for item in id_list[:limit] if isinstance(item, str) and item.isdigit()]
        if not pmids:
            return ()
        summary_payload = json.loads(self._request(
            "esummary.fcgi",
            {"db": "pubmed", "id": ",".join(pmids), "retmode": "json"},
            "application/json",
        ).decode("utf-8"))
        summary = summary_payload.get("result") if isinstance(summary_payload, dict) else None
        if not isinstance(summary, dict):
            raise ValueError("PubMed ESummary response result must be an object")
        records = []
        for pmid in pmids:
            item = summary.get(pmid)
            if not isinstance(item, dict):
                continue
            title = item.get("title")
            if not isinstance(title, str) or not title.strip():
                continue
            authors_raw = item.get("authors")
            authors = tuple(
                author["name"].strip()
                for author in authors_raw
                if isinstance(author, dict) and isinstance(author.get("name"), str)
                and author["name"].strip()
            ) if isinstance(authors_raw, list) else ()
            article_ids = item.get("articleids")
            doi = next((
                entry.get("value") for entry in article_ids
                if isinstance(entry, dict) and entry.get("idtype") == "doi"
                and isinstance(entry.get("value"), str) and entry.get("value").strip()
            ), None) if isinstance(article_ids, list) else None
            pubdate = item.get("pubdate")
            published_at = None
            if isinstance(pubdate, str):
                import re
                match = re.search(r"(?<!\d)(\d{4})(?:\s+([A-Za-z]{3}))?(?:\s+(\d{1,2}))?", pubdate)
                if match:
                    month_names = {name: number for number, name in enumerate(
                        ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
                         "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1)}
                    try:
                        month = month_names.get(match.group(2), 1)
                        day = int(match.group(3) or 1)
                        published_at = datetime(int(match.group(1)), month, day, tzinfo=timezone.utc)
                    except (ValueError, TypeError):
                        published_at = None
            journal = item.get("fulljournalname") or item.get("source")
            records.append(DiscoveredSource(
                provider=self.name,
                source_id=pmid,
                title=title.strip(),
                source_url="https://pubmed.ncbi.nlm.nih.gov/" + pmid + "/",
                publisher=journal if isinstance(journal, str) else None,
                authors=authors,
                published_at=published_at,
                metadata={
                    "pmid": pmid,
                    "doi": doi,
                    "pubtype": tuple(item.get("pubtype", ())) if isinstance(item.get("pubtype"), list) else (),
                    "provider": "NCBI E-utilities",
                },
            ))
        return tuple(records)


class SourceDiscovery:
    """Run explicitly selected providers with per-provider failure isolation."""

    def __init__(self, providers: tuple[DiscoveryProvider, ...]) -> None:
        if not providers:
            raise ValueError("at least one discovery provider is required")
        names = [provider.name for provider in providers]
        if len(names) != len(set(names)):
            raise ValueError("provider names must be unique")
        self.providers = tuple(providers)

    def search(
        self, query: str, limit_per_provider: int = 10
    ) -> dict[str, tuple[DiscoveredSource, ...] | str]:
        query = _validate_query(query, limit_per_provider)
        results: dict[str, tuple[DiscoveredSource, ...] | str] = {}
        for provider in self.providers:
            try:
                results[provider.name] = provider.search(query, limit_per_provider)
            except Exception as exc:
                # Keep provider failures isolated; never expose response bodies or secrets.
                results[provider.name] = ()
                results[provider.name + "_error"] = type(exc).__name__
        return results

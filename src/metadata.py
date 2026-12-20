"""Conservative metadata and readable-text extraction for fetched HTML.

This parser performs no network access and executes no scripts. Extracted values
are untrusted source claims; callers must preserve their provenance.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin


@dataclass(frozen=True, slots=True)
class ExtractedPage:
    title: str | None
    author: str | None
    publisher: str | None
    published_at: datetime | None
    license_name: str | None
    canonical_url: str | None
    text: str


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = " ".join(value.split())
    return value or None


def _date(value: str | None) -> datetime | None:
    value = _clean(value)
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self.in_title = False
        self.skip_depth = 0
        self.canonical: str | None = None
        self.license_href: str | None = None

    def handle_starttag(self, tag: str, attrs) -> None:
        values = {str(k).lower(): (v or "") for k, v in attrs}
        tag = tag.lower()
        if tag in {"script", "style", "noscript", "template", "svg"}:
            self.skip_depth += 1
            return
        if self.skip_depth:
            return
        if tag == "title":
            self.in_title = True
        if tag == "meta":
            key = (values.get("property") or values.get("name") or values.get("itemprop") or "").lower()
            value = _clean(values.get("content"))
            if key and value and key not in self.meta:
                self.meta[key] = value
        if tag == "link":
            rel = values.get("rel", "").lower().split()
            href = _clean(values.get("href"))
            if href and "canonical" in rel:
                self.canonical = href
            if href and "license" in rel:
                self.license_href = href
        if tag in {"p", "div", "section", "article", "li", "h1", "h2", "h3", "br"}:
            self.text_parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title":
            self.in_title = False
        if tag in {"script", "style", "noscript", "template", "svg"} and self.skip_depth:
            self.skip_depth -= 1
        if not self.skip_depth and tag in {"p", "div", "section", "article", "li"}:
            self.text_parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self.skip_depth:
            return
        clean = _clean(data)
        if clean:
            if self.in_title:
                self.title_parts.append(clean)
            else:
                self.text_parts.append(clean)


def extract_html_page(html: str, source_url: str) -> ExtractedPage:
    """Extract conservative HTML metadata and visible text without executing content."""
    if not isinstance(html, str):
        raise TypeError("html must be a string")
    if not isinstance(source_url, str) or not source_url.strip():
        raise ValueError("source_url must be a non-empty string")
    parser = _PageParser()
    parser.feed(html)
    parser.close()
    meta = parser.meta
    title = (
        meta.get("og:title")
        or meta.get("twitter:title")
        or " ".join(parser.title_parts)
        or None
    )
    author = meta.get("author") or meta.get("article:author") or meta.get("dc.creator")
    publisher = meta.get("og:site_name") or meta.get("publisher") or meta.get("application-name")
    published = (
        meta.get("article:published_time")
        or meta.get("datepublished")
        or meta.get("dc.date")
        or meta.get("date")
    )
    license_name = meta.get("license") or meta.get("dcterms.license")
    canonical = urljoin(source_url, parser.canonical) if parser.canonical else None
    text = _clean(" ".join(parser.text_parts)) or ""
    return ExtractedPage(
        title=_clean(title),
        author=_clean(author),
        publisher=_clean(publisher),
        published_at=_date(published),
        license_name=_clean(license_name) or (
            urljoin(source_url, parser.license_href) if parser.license_href else None
        ),
        canonical_url=canonical,
        text=text,
    )

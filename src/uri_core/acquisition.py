"""Bounded, allow-listed HTTP text acquisition for configured research sources.

Fetched material is untrusted input. This module does not crawl, parse, execute,
or determine legal permissions; operators must review source terms before allow-listing.
"""
from __future__ import annotations

import socket
import urllib.error
import urllib.request
from dataclasses import dataclass
from enum import StrEnum
from typing import Callable
from urllib.parse import urlsplit


class AcquisitionStatus(StrEnum):
    SUCCESS = "success"
    BLOCKED = "blocked"
    RATE_LIMITED = "rate_limited"
    HTTP_ERROR = "http_error"
    TOO_LARGE = "too_large"
    UNSUPPORTED_CONTENT_TYPE = "unsupported_content_type"
    TIMEOUT = "timeout"
    NETWORK_ERROR = "network_error"
    DECODE_ERROR = "decode_error"


@dataclass(frozen=True, slots=True)
class SourcePolicy:
    """Explicit operator-reviewed source allow-list and resource limits."""

    allowed_hosts: frozenset[str]
    terms_reviewed_hosts: frozenset[str]
    max_bytes: int = 1_000_000
    timeout_seconds: float = 10.0
    user_agent: str = "URI-Research/0.1 (+source-respectful; contact: operator)"

    def __post_init__(self) -> None:
        allowed = frozenset(
            host.strip().lower().rstrip(".") for host in self.allowed_hosts if host.strip()
        )
        reviewed = frozenset(
            host.strip().lower().rstrip(".")
            for host in self.terms_reviewed_hosts if host.strip()
        )
        if not allowed:
            raise ValueError("allowed_hosts must not be empty")
        if not reviewed.issubset(allowed):
            raise ValueError("terms_reviewed_hosts must be a subset of allowed_hosts")
        if self.max_bytes < 1:
            raise ValueError("max_bytes must be positive")
        if not 0 < self.timeout_seconds <= 60:
            raise ValueError("timeout_seconds must be greater than 0 and at most 60")
        if not self.user_agent.strip():
            raise ValueError("user_agent must not be empty")
        object.__setattr__(self, "allowed_hosts", allowed)
        object.__setattr__(self, "terms_reviewed_hosts", reviewed)


@dataclass(frozen=True, slots=True)
class AcquisitionResult:
    url: str
    status: AcquisitionStatus
    http_status: int | None = None
    content_type: str | None = None
    text: str | None = None
    bytes_received: int = 0
    detail: str | None = None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Redirect destinations need a separate policy decision; never follow implicitly.
        return None


class TextSourceFetcher:
    """Fetch bounded text from exact, HTTPS, operator-approved host names."""

    def __init__(
        self,
        policy: SourcePolicy,
        opener_factory: Callable = urllib.request.build_opener,
    ) -> None:
        self.policy = policy
        self._opener_factory = opener_factory

    def _allowed_url(self, url: str) -> tuple[bool, str]:
        try:
            parsed = urlsplit(url)
            host = (parsed.hostname or "").lower().rstrip(".")
            port = parsed.port
        except ValueError:
            return False, "malformed URL"
        if parsed.scheme.lower() != "https" or not host:
            return False, "only absolute HTTPS URLs are accepted"
        if parsed.username is not None or parsed.password is not None:
            return False, "embedded URL credentials are forbidden"
        if port not in (None, 443):
            return False, "non-standard ports are forbidden"
        if host not in self.policy.allowed_hosts:
            return False, "host is not allow-listed"
        if host not in self.policy.terms_reviewed_hosts:
            return False, "source terms have not been reviewed"
        return True, ""

    def fetch(self, url: str) -> AcquisitionResult:
        allowed, reason = self._allowed_url(url)
        if not allowed:
            return AcquisitionResult(url=url, status=AcquisitionStatus.BLOCKED, detail=reason)

        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": self.policy.user_agent,
                "Accept": "text/plain, text/html, application/json, application/xml",
            },
            method="GET",
        )
        opener = self._opener_factory(_NoRedirect())
        try:
            with opener.open(request, timeout=self.policy.timeout_seconds) as response:
                http_status = int(response.status)
                headers = response.headers
                content_type = headers.get_content_type().lower()
                if http_status == 429:
                    return AcquisitionResult(
                        url, AcquisitionStatus.RATE_LIMITED, http_status, content_type,
                        detail="source rate limit; retry only under its published policy",
                    )
                if not 200 <= http_status < 300:
                    return AcquisitionResult(
                        url, AcquisitionStatus.HTTP_ERROR, http_status, content_type,
                        detail="source returned a non-success HTTP status",
                    )
                allowed_types = {
                    "text/plain", "text/html", "application/json",
                    "application/xml", "text/xml",
                }
                if content_type not in allowed_types:
                    return AcquisitionResult(
                        url, AcquisitionStatus.UNSUPPORTED_CONTENT_TYPE,
                        http_status, content_type,
                    )
                payload = response.read(self.policy.max_bytes + 1)
                if len(payload) > self.policy.max_bytes:
                    return AcquisitionResult(
                        url, AcquisitionStatus.TOO_LARGE, http_status, content_type,
                        bytes_received=len(payload),
                        detail="response exceeded configured byte limit",
                    )
                charset = headers.get_content_charset() or "utf-8"
                try:
                    text = payload.decode(charset, errors="strict")
                except (LookupError, UnicodeDecodeError):
                    return AcquisitionResult(
                        url, AcquisitionStatus.DECODE_ERROR, http_status, content_type,
                        bytes_received=len(payload), detail="response could not be decoded",
                    )
                return AcquisitionResult(
                    url, AcquisitionStatus.SUCCESS, http_status, content_type,
                    text=text, bytes_received=len(payload),
                )
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                status = AcquisitionStatus.RATE_LIMITED
                detail = "source rate limit; retry only under its published policy"
            elif 300 <= exc.code < 400:
                status = AcquisitionStatus.BLOCKED
                detail = "redirect refused; review and allow the destination explicitly"
            else:
                status = AcquisitionStatus.HTTP_ERROR
                detail = "source returned an HTTP error"
            return AcquisitionResult(url, status, exc.code, detail=detail)
        except (socket.timeout, TimeoutError):
            return AcquisitionResult(url, AcquisitionStatus.TIMEOUT, detail="request timed out")
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (socket.timeout, TimeoutError)):
                return AcquisitionResult(url, AcquisitionStatus.TIMEOUT, detail="request timed out")
            return AcquisitionResult(url, AcquisitionStatus.NETWORK_ERROR, detail="network request failed")
        except OSError:
            return AcquisitionResult(url, AcquisitionStatus.NETWORK_ERROR, detail="network request failed")

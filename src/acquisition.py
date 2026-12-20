"""Bounded, allow-listed HTTP text acquisition for configured research sources.

Fetched material is untrusted input. This module does not crawl, parse, execute,
or determine legal permissions; operators must review source terms before allow-listing.
"""
from __future__ import annotations

import http.client
import ipaddress
import socket
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass
from enum import StrEnum
from typing import Callable
from urllib.parse import urlsplit

from .source_policy import SourceAction, SourcePolicyRegistry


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
        if not isinstance(self.allowed_hosts, (set, frozenset)) or not isinstance(
            self.terms_reviewed_hosts, (set, frozenset)
        ):
            raise TypeError("host policies must be sets of host names")
        if any(not isinstance(host, str) or not host.strip() for host in self.allowed_hosts):
            raise ValueError("allowed_hosts must contain non-empty host names")
        if any(
            not isinstance(host, str) or not host.strip()
            for host in self.terms_reviewed_hosts
        ):
            raise ValueError("terms_reviewed_hosts must contain non-empty host names")
        allowed = frozenset(host.strip().lower().rstrip(".") for host in self.allowed_hosts)
        reviewed = frozenset(
            host.strip().lower().rstrip(".") for host in self.terms_reviewed_hosts
        )
        if not allowed:
            raise ValueError("allowed_hosts must not be empty")
        if not reviewed.issubset(allowed):
            raise ValueError("terms_reviewed_hosts must be a subset of allowed_hosts")
        if isinstance(self.max_bytes, bool) or not isinstance(self.max_bytes, int) or self.max_bytes < 1:
            raise ValueError("max_bytes must be a positive integer")
        if (
            isinstance(self.timeout_seconds, bool)
            or not isinstance(self.timeout_seconds, (int, float))
            or not 0 < self.timeout_seconds <= 60
        ):
            raise ValueError("timeout_seconds must be greater than 0 and at most 60")
        if not isinstance(self.user_agent, str) or not self.user_agent.strip():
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


class _UnsafeDestination(OSError):
    """Raised when any DNS answer is not a globally routable unicast address."""


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """HTTPS connection pinned to a validated DNS answer; TLS still verifies hostname."""

    def __init__(self, host, port, timeout, resolver=socket.getaddrinfo):
        super().__init__(host, port=port, timeout=timeout, context=ssl.create_default_context())
        self._resolver = resolver
        self.validated_addresses: tuple[str, ...] = ()

    def connect(self) -> None:
        answers = self._resolver(self.host, self.port, type=socket.SOCK_STREAM)
        if not answers:
            raise _UnsafeDestination("DNS returned no usable addresses")
        unique: dict[tuple, tuple] = {}
        for family, socktype, proto, _canonname, sockaddr in answers:
            try:
                address = ipaddress.ip_address(sockaddr[0].split("%", 1)[0])
            except ValueError as exc:
                raise _UnsafeDestination("DNS returned an invalid IP address") from exc
            # is_global excludes private, loopback, link-local, reserved, multicast,
            # unspecified and documentation/special-purpose ranges.
            nat64_prefixes = (
                ipaddress.ip_network("64:ff9b::/96"),
                ipaddress.ip_network("64:ff9b:1::/48"),
            )
            if (
                not address.is_global
                or address.is_multicast
                or (
                    isinstance(address, ipaddress.IPv6Address)
                    and (
                        address.ipv4_mapped is not None
                        or any(address in prefix for prefix in nat64_prefixes)
                    )
                )
            ):
                raise _UnsafeDestination("DNS resolved to a non-public or special-use address")
            unique[(family, socktype, proto, sockaddr)] = (
                family, socktype, proto, sockaddr, str(address)
            )
        self.validated_addresses = tuple(item[4] for item in unique.values())

        last_error = None
        for family, socktype, proto, sockaddr, _address in unique.values():
            sock = socket.socket(family, socktype, proto)
            try:
                sock.settimeout(self.timeout)
                # Connect to the exact sockaddr returned and validated above. No second DNS lookup.
                sock.connect(sockaddr)
                try:
                    self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
                except BaseException:
                    sock.close()
                    raise
                return
            except OSError as exc:
                last_error = exc
                sock.close()
        if last_error:
            raise last_error
        raise _UnsafeDestination("DNS returned no usable addresses")


class TextSourceFetcher:
    """Fetch bounded text from exact HTTPS allow-listed hosts with DNS/IP pinning.

    Supplying opener_factory is a test seam for deterministic transport tests.
    Production callers should leave it unset to use the pinned HTTPS transport.
    """

    def __init__(
        self,
        policy: SourcePolicy,
        opener_factory: Callable | None = None,
        resolver: Callable = socket.getaddrinfo,
        source_policy_registry: SourcePolicyRegistry | None = None,
        source_action: SourceAction = SourceAction.FULL_TEXT,
    ) -> None:
        if source_policy_registry is not None and not isinstance(
            source_policy_registry, SourcePolicyRegistry
        ):
            raise TypeError("source_policy_registry must be a SourcePolicyRegistry or None")
        if not isinstance(source_action, SourceAction):
            raise TypeError("source_action must be a SourceAction")
        self.policy = policy
        self._opener_factory = opener_factory
        self._resolver = resolver
        self._source_policy_registry = source_policy_registry
        self._source_action = source_action

    def _allowed_url(self, url: str) -> tuple[bool, str]:
        if not isinstance(url, str) or not url:
            return False, "URL must be a non-empty string"
        try:
            parsed = urlsplit(url)
            host = (parsed.hostname or "").encode("idna").decode("ascii").lower().rstrip(".")
            port = parsed.port
        except (ValueError, UnicodeError):
            return False, "malformed URL"
        if (
            parsed.scheme.lower() != "https"
            or not host
            or any(character.isspace() or ord(character) < 0x20 for character in url)
            or "\\" in url
        ):
            return False, "only unambiguous absolute HTTPS URLs are accepted"
        if parsed.username is not None or parsed.password is not None:
            return False, "embedded URL credentials are forbidden"
        if port not in (None, 443):
            return False, "non-standard ports are forbidden"
        if host not in self.policy.allowed_hosts:
            return False, "host is not allow-listed"
        if host not in self.policy.terms_reviewed_hosts:
            return False, "source terms have not been reviewed"
        if parsed.fragment:
            return False, "URL fragments are not valid acquisition targets"
        return True, ""

    def _read_response(self, url: str, response) -> AcquisitionResult:
        http_status = int(response.status)
        headers = response.headers
        content_type = headers.get_content_type().lower()
        if 300 <= http_status < 400:
            return AcquisitionResult(
                url, AcquisitionStatus.BLOCKED, http_status, content_type,
                detail="redirect refused; review and allow the destination explicitly",
            )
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
            "text/plain", "text/html", "application/json", "application/xml",
            "text/xml", "application/atom+xml", "application/rdf+xml",
            "application/ld+json",
        }
        # RFC 6839 structured suffixes include vendor JSON/XML media types.
        structured_json = content_type.startswith("application/") and content_type.endswith("+json")
        structured_xml = content_type.startswith("application/") and content_type.endswith("+xml")
        if content_type not in allowed_types and not structured_json and not structured_xml:
            return AcquisitionResult(
                url, AcquisitionStatus.UNSUPPORTED_CONTENT_TYPE, http_status, content_type,
            )
        payload = response.read(self.policy.max_bytes + 1)
        if len(payload) > self.policy.max_bytes:
            return AcquisitionResult(
                url, AcquisitionStatus.TOO_LARGE, http_status, content_type,
                bytes_received=len(payload), detail="response exceeded configured byte limit",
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

    def fetch(self, url: str) -> AcquisitionResult:
        if self._source_policy_registry is not None:
            decision = self._source_policy_registry.evaluate(
                url=url, action=self._source_action
            )
            if not decision["allowed"]:
                return AcquisitionResult(
                    url=url if isinstance(url, str) else "",
                    status=AcquisitionStatus.BLOCKED,
                    detail=f"source policy denied acquisition: {decision['reason']}",
                )
        allowed, reason = self._allowed_url(url)
        if not allowed:
            return AcquisitionResult(url=url, status=AcquisitionStatus.BLOCKED, detail=reason)

        parsed = urlsplit(url)
        host = parsed.hostname.encode("idna").decode("ascii").lower()
        target = parsed.path or "/"
        if parsed.query:
            target += "?" + parsed.query
        headers = {
            "User-Agent": self.policy.user_agent,
            "Accept": "text/plain, text/html, application/json, application/xml",
            "Host": host,
            "Connection": "close",
        }
        if self._opener_factory is not None:
            request = urllib.request.Request(url, headers=headers, method="GET")
            opener = self._opener_factory(_NoRedirect())
            try:
                with opener.open(request, timeout=self.policy.timeout_seconds) as response:
                    return self._read_response(url, response)
            except urllib.error.HTTPError as exc:
                return self._http_error(url, exc)
            except (socket.timeout, TimeoutError):
                return AcquisitionResult(url, AcquisitionStatus.TIMEOUT, detail="request timed out")
            except urllib.error.URLError as exc:
                if isinstance(exc.reason, (socket.timeout, TimeoutError)):
                    return AcquisitionResult(url, AcquisitionStatus.TIMEOUT, detail="request timed out")
                return AcquisitionResult(url, AcquisitionStatus.NETWORK_ERROR, detail="network request failed")
            except OSError:
                return AcquisitionResult(url, AcquisitionStatus.NETWORK_ERROR, detail="network request failed")

        connection = _PinnedHTTPSConnection(
            host, 443, self.policy.timeout_seconds, resolver=self._resolver
        )
        try:
            connection.request("GET", target, headers=headers)
            response = connection.getresponse()
            return self._read_response(url, response)
        except _UnsafeDestination as exc:
            return AcquisitionResult(url, AcquisitionStatus.BLOCKED, detail=str(exc))
        except (socket.timeout, TimeoutError):
            return AcquisitionResult(url, AcquisitionStatus.TIMEOUT, detail="request timed out")
        except ssl.SSLError:
            return AcquisitionResult(url, AcquisitionStatus.NETWORK_ERROR, detail="TLS verification failed")
        except (OSError, http.client.HTTPException):
            return AcquisitionResult(url, AcquisitionStatus.NETWORK_ERROR, detail="network request failed")
        finally:
            connection.close()

    @staticmethod
    def _http_error(url: str, exc: urllib.error.HTTPError) -> AcquisitionResult:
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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

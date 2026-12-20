from email.message import Message
from io import BytesIO
import socket
import urllib.error

import pytest

from uri_core.acquisition import (
    AcquisitionStatus,
    SourcePolicy,
    TextSourceFetcher,
)
from uri_core.source_policy import (
    ReviewDecision, SourceAction, SourcePolicyRecord, SourcePolicyRegistry,
)
from datetime import datetime, timedelta, timezone


class FakeResponse:
    status = 200

    def __init__(self, body=b"research text", content_type="text/plain; charset=utf-8"):
        self._body = body
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self._body[:size]


class FakeOpener:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.request = None
        self.timeout = None

    def open(self, request, timeout):
        self.request = request
        self.timeout = timeout
        if self.error:
            raise self.error
        return self.response


def policy(**overrides):
    values = {
        "allowed_hosts": frozenset({"research.example"}),
        "terms_reviewed_hosts": frozenset({"research.example"}),
        "max_bytes": 100,
        "timeout_seconds": 4,
    }
    values.update(overrides)
    return SourcePolicy(**values)


def test_fetches_allow_listed_text_with_explicit_limits():
    opener = FakeOpener(FakeResponse("नया ज्ञान".encode()))
    fetcher = TextSourceFetcher(policy(), opener_factory=lambda *_: opener)
    result = fetcher.fetch("https://research.example/paper")

    assert result.status is AcquisitionStatus.SUCCESS
    assert result.text == "नया ज्ञान"
    assert result.bytes_received == len("नया ज्ञान".encode())
    assert opener.timeout == 4
    assert opener.request.get_header("User-agent").startswith("URI-Research/")


@pytest.mark.parametrize(
    "url",
    [
        "http://research.example/paper",
        "https://unknown.example/paper",
        "https://user:secret@research.example/paper",
        "https://research.example:8443/paper",
        "https://research.example.evil.test/paper",
    ],
)
def test_blocks_urls_outside_exact_https_policy(url):
    fetcher = TextSourceFetcher(policy(), opener_factory=lambda *_: pytest.fail("network called"))
    assert fetcher.fetch(url).status is AcquisitionStatus.BLOCKED


def test_blocks_source_until_terms_are_reviewed():
    fetcher = TextSourceFetcher(
        policy(terms_reviewed_hosts=frozenset()),
        opener_factory=lambda *_: pytest.fail("network called"),
    )
    result = fetcher.fetch("https://research.example/paper")
    assert result.status is AcquisitionStatus.BLOCKED
    assert "terms" in result.detail


def test_rejects_response_over_byte_limit():
    opener = FakeOpener(FakeResponse(b"x" * 101))
    result = TextSourceFetcher(policy(), opener_factory=lambda *_: opener).fetch(
        "https://research.example/paper"
    )
    assert result.status is AcquisitionStatus.TOO_LARGE
    assert result.bytes_received == 101


def test_rejects_non_text_content_types():
    opener = FakeOpener(FakeResponse(b"%PDF", "application/pdf"))
    result = TextSourceFetcher(policy(), opener_factory=lambda *_: opener).fetch(
        "https://research.example/paper"
    )
    assert result.status is AcquisitionStatus.UNSUPPORTED_CONTENT_TYPE
    assert result.text is None


def test_rate_limit_is_reported_without_automatic_retry():
    opener = FakeOpener(error=urllib.error.HTTPError(
        "https://research.example/paper", 429, "Too Many Requests", {}, BytesIO()
    ))
    result = TextSourceFetcher(policy(), opener_factory=lambda *_: opener).fetch(
        "https://research.example/paper"
    )
    assert result.status is AcquisitionStatus.RATE_LIMITED
    assert result.http_status == 429


def test_redirect_is_not_followed_implicitly():
    opener = FakeOpener(error=urllib.error.HTTPError(
        "https://research.example/paper", 302, "Found", {}, BytesIO()
    ))
    result = TextSourceFetcher(policy(), opener_factory=lambda *_: opener).fetch(
        "https://research.example/paper"
    )
    assert result.status is AcquisitionStatus.BLOCKED
    assert "redirect" in result.detail


def test_timeout_is_a_structured_result():
    opener = FakeOpener(error=socket.timeout())
    result = TextSourceFetcher(policy(), opener_factory=lambda *_: opener).fetch(
        "https://research.example/paper"
    )
    assert result.status is AcquisitionStatus.TIMEOUT


def test_policy_rejects_unreviewed_hosts_not_in_allow_list():
    with pytest.raises(ValueError, match="subset"):
        policy(terms_reviewed_hosts=frozenset({"other.example"}))


def test_policy_rejects_unbounded_limits():
    with pytest.raises(ValueError, match="max_bytes"):
        policy(max_bytes=0)

from uri_core.acquisition import _PinnedHTTPSConnection


@pytest.mark.parametrize("address", [
    "127.0.0.1", "10.0.0.1", "169.254.169.254", "::1",
    "fc00::1", "fe80::1", "224.0.0.1", "ff02::1", "0.0.0.0",
])
def test_pinned_transport_rejects_non_global_ipv4_and_ipv6(address, monkeypatch):
    family = socket.AF_INET6 if ":" in address else socket.AF_INET
    sockaddr = (address, 443, 0, 0) if family == socket.AF_INET6 else (address, 443)
    resolver_calls = []
    def resolver(host, port, type):
        resolver_calls.append((host, port, type))
        return [(family, socket.SOCK_STREAM, 6, "", sockaddr)]

    def forbidden_socket(*args, **kwargs):
        pytest.fail("socket must not be created for a non-global destination")

    monkeypatch.setattr(socket, "socket", forbidden_socket)
    connection = _PinnedHTTPSConnection("research.example", 443, 1, resolver=resolver)
    with pytest.raises(OSError, match="non-public"):
        connection.connect()
    assert resolver_calls == [("research.example", 443, socket.SOCK_STREAM)]


def test_pinned_transport_rejects_mixed_public_and_private_dns_answers(monkeypatch):
    answers = [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443)),
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443)),
    ]
    def forbidden_socket(*args, **kwargs):
        pytest.fail("must reject the entire DNS answer set before connecting")

    monkeypatch.setattr(socket, "socket", forbidden_socket)
    connection = _PinnedHTTPSConnection(
        "research.example", 443, 1, resolver=lambda *a, **k: answers
    )
    with pytest.raises(OSError, match="non-public"):
        connection.connect()


def test_pinned_transport_connects_to_validated_sockaddr_and_keeps_tls_hostname(monkeypatch):
    captured = {}
    class FakeSocket:
        def __init__(self, *args):
            captured["family"] = args[0]
        def settimeout(self, value):
            captured["timeout"] = value
        def connect(self, sockaddr):
            captured["sockaddr"] = sockaddr
        def close(self):
            captured["closed"] = True

    class FakeContext:
        def wrap_socket(self, sock, server_hostname):
            captured["server_hostname"] = server_hostname
            return "tls-socket"

    monkeypatch.setattr(socket, "socket", FakeSocket)
    connection = _PinnedHTTPSConnection(
        "research.example", 443, 3,
        resolver=lambda *a, **k: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))
        ],
    )
    connection._context = FakeContext()
    connection.connect()
    assert captured["sockaddr"] == ("8.8.8.8", 443)
    assert captured["server_hostname"] == "research.example"
    assert connection.sock == "tls-socket"
    assert connection.validated_addresses == ("8.8.8.8",)


def test_fetch_blocks_dns_rebinding_answers_without_opening_socket(monkeypatch):
    answers = [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443)),
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.1.1", 443)),
    ]
    def forbidden_socket(*args, **kwargs):
        pytest.fail("unsafe DNS answer must be blocked before socket creation")

    monkeypatch.setattr(socket, "socket", forbidden_socket)
    fetcher = TextSourceFetcher(policy(), resolver=lambda *a, **k: answers)
    result = fetcher.fetch("https://research.example/paper")
    assert result.status is AcquisitionStatus.BLOCKED
    assert "non-public" in result.detail


@pytest.mark.parametrize("url", [None, "", 42, "https://research.example:bad/path"])
def test_fetch_rejects_non_string_or_malformed_urls_without_network(url):
    fetcher = TextSourceFetcher(
        policy(), resolver=lambda *a, **k: pytest.fail("DNS must not be queried")
    )
    assert fetcher.fetch(url).status is AcquisitionStatus.BLOCKED


def test_policy_rejects_invalid_limit_types():
    with pytest.raises(ValueError, match="max_bytes"):
        policy(max_bytes=True)
    with pytest.raises(ValueError, match="timeout_seconds"):
        policy(timeout_seconds=float("nan"))
    with pytest.raises(TypeError, match="host policies"):
        policy(allowed_hosts=["research.example"])


@pytest.mark.parametrize("address", [
    "::ffff:127.0.0.1",
    "64:ff9b::a9fe:a9fe",
    "64:ff9b:1::a9fe:a9fe",
])
def test_pinned_transport_rejects_ipv4_mapped_and_nat64_special_destinations(address, monkeypatch):
    family = socket.AF_INET6
    sockaddr = (address, 443, 0, 0)
    monkeypatch.setattr(
        socket, "socket",
        lambda *a, **k: pytest.fail("special-use translated address must be blocked"),
    )
    connection = _PinnedHTTPSConnection(
        "research.example", 443, 1,
        resolver=lambda *a, **k: [(family, socket.SOCK_STREAM, 6, "", sockaddr)],
    )
    with pytest.raises(OSError, match="non-public"):
        connection.connect()


def test_production_transport_resolves_only_once(monkeypatch):
    calls = []
    class FakeSocket:
        def __init__(self, *args): pass
        def settimeout(self, value): pass
        def connect(self, sockaddr): calls.append(("connect", sockaddr))
        def close(self): pass
    class FakeContext:
        def wrap_socket(self, sock, server_hostname):
            calls.append(("tls", server_hostname))
            return object()
    def resolver(host, port, type):
        calls.append(("resolve", host, port, type))
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.1.1.1", 443)),
        ]
    monkeypatch.setattr(socket, "socket", FakeSocket)
    connection = _PinnedHTTPSConnection("research.example", 443, 1, resolver=resolver)
    connection._context = FakeContext()
    connection.connect()
    assert sum(1 for call in calls if call[0] == "resolve") == 1
    assert calls[1] == ("connect", ("8.8.8.8", 443))


def test_tls_wrap_failure_closes_connected_socket(monkeypatch):
    captured = {}
    class FakeSocket:
        def __init__(self, *args): pass
        def settimeout(self, value): pass
        def connect(self, sockaddr): pass
        def close(self): captured["closed"] = True
    class BrokenContext:
        def wrap_socket(self, sock, server_hostname):
            raise ssl.SSLError("handshake failed")
    import ssl
    monkeypatch.setattr(socket, "socket", FakeSocket)
    connection = _PinnedHTTPSConnection(
        "research.example", 443, 1,
        resolver=lambda *a, **k: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))
        ],
    )
    connection._context = BrokenContext()
    with pytest.raises(ssl.SSLError):
        connection.connect()
    assert captured["closed"] is True


def test_production_response_redirect_is_blocked():
    response = FakeResponse(b"", "text/plain")
    response.status = 302
    result = TextSourceFetcher(policy())._read_response(
        "https://research.example/paper", response
    )
    assert result.status is AcquisitionStatus.BLOCKED
    assert result.http_status == 302
    assert "redirect" in result.detail


@pytest.mark.parametrize("url", [
    "https://research.example\\@evil.example/path",
    "https://research.example\\evil.example/path",
    "https://research.example/path with spaces",
])
def test_blocks_ambiguous_or_whitespace_urls_before_dns(url):
    fetcher = TextSourceFetcher(
        policy(), resolver=lambda *a, **k: pytest.fail("DNS must not be queried")
    )
    assert fetcher.fetch(url).status is AcquisitionStatus.BLOCKED


def test_fetcher_enforces_injected_source_policy_before_network(tmp_path):
    now = datetime.now(timezone.utc)
    registry = SourcePolicyRegistry(tmp_path / "source-policy.sqlite")
    registry.add(SourcePolicyRecord(
        provider="Example", host="research.example",
        terms_url="https://research.example/terms",
        reviewed_at=now - timedelta(minutes=1),
        expires_at=now + timedelta(days=1),
        reviewed_by="operator", decision=ReviewDecision.APPROVED,
        allowed_actions=frozenset({SourceAction.METADATA}),
        permission_basis="Metadata-only operator review.",
    ))
    fetcher = TextSourceFetcher(
        policy(),
        opener_factory=lambda *_: pytest.fail("network must not run for denied full text"),
        source_policy_registry=registry,
        source_action=SourceAction.FULL_TEXT,
    )
    result = fetcher.fetch("https://research.example/paper")
    assert result.status is AcquisitionStatus.BLOCKED
    assert "source policy denied" in result.detail


def test_fetcher_allows_only_the_action_approved_by_registry(tmp_path):
    now = datetime.now(timezone.utc)
    registry = SourcePolicyRegistry(tmp_path / "source-policy.sqlite")
    registry.add(SourcePolicyRecord(
        provider="Example", host="research.example",
        terms_url="https://research.example/terms",
        reviewed_at=now - timedelta(minutes=1),
        expires_at=now + timedelta(days=1),
        reviewed_by="operator", decision=ReviewDecision.APPROVED,
        allowed_actions=frozenset({SourceAction.METADATA}),
        permission_basis="Metadata-only operator review.",
    ))
    opener = FakeOpener(FakeResponse(b"metadata"))
    fetcher = TextSourceFetcher(
        policy(), opener_factory=lambda *_: opener,
        source_policy_registry=registry, source_action=SourceAction.METADATA,
    )
    assert fetcher.fetch("https://research.example/paper").status is AcquisitionStatus.SUCCESS

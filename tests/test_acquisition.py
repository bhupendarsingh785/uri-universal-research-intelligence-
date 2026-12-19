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

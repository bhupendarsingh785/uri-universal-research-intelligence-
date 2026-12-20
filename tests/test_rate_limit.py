from __future__ import annotations

import math

import pytest

from uri_core.rate_limit import SQLiteRateLimiter


def test_rate_limiter_reserves_sequential_slots_across_instances(tmp_path):
    database = tmp_path / "shared.sqlite"
    now = [100.0]
    sleeps = []

    def sleep(delay):
        sleeps.append(delay)
        now[0] += delay

    first = SQLiteRateLimiter(
        database, {"pubmed": 0.34}, clock=lambda: now[0], sleeper=sleep
    )
    second = SQLiteRateLimiter(
        database, {"pubmed": 0.34}, clock=lambda: now[0], sleeper=sleep
    )

    first.wait("pubmed")
    second.wait("pubmed")
    first.wait("pubmed")

    assert sleeps == pytest.approx([0.34, 0.34])
    assert now[0] == pytest.approx(100.68)


def test_rate_limiter_keeps_provider_budgets_independent(tmp_path):
    now = [50.0]
    sleeps = []
    limiter = SQLiteRateLimiter(
        tmp_path / "shared.sqlite",
        {"provider_a": 2.0, "provider_b": 5.0},
        clock=lambda: now[0],
        sleeper=lambda delay: (sleeps.append(delay), now.__setitem__(0, now[0] + delay)),
    )

    limiter.wait("provider_a")
    limiter.wait("provider_b")
    limiter.wait("provider_a")

    assert sleeps == [2.0]


@pytest.mark.parametrize(
    "intervals",
    [{}, {"": 1}, {"provider": -1}, {"provider": True},
     {"provider": math.inf}, {"provider": math.nan}, None],
)
def test_rate_limiter_rejects_invalid_interval_configuration(tmp_path, intervals):
    with pytest.raises(ValueError):
        SQLiteRateLimiter(tmp_path / "rate.sqlite", intervals)


def test_rate_limiter_requires_file_backed_database(tmp_path):
    with pytest.raises(ValueError, match="file-backed"):
        SQLiteRateLimiter(":memory:", {"provider": 1})


def test_rate_limiter_rejects_unconfigured_provider(tmp_path):
    limiter = SQLiteRateLimiter(tmp_path / "rate.sqlite", {"known": 0})
    with pytest.raises(ValueError, match="configured"):
        limiter.wait("unknown")


def test_rate_limiter_zero_interval_does_not_sleep(tmp_path):
    sleeps = []
    limiter = SQLiteRateLimiter(
        tmp_path / "rate.sqlite", {"local-test": 0}, sleeper=sleeps.append
    )
    limiter.wait("local-test")
    assert sleeps == []

@pytest.mark.parametrize("busy_timeout", [0, -1, True, math.inf, math.nan, "10"])
def test_rate_limiter_rejects_invalid_busy_timeout(tmp_path, busy_timeout):
    with pytest.raises(ValueError, match="busy_timeout"):
        SQLiteRateLimiter(
            tmp_path / "rate.sqlite", {"provider": 1}, busy_timeout=busy_timeout
        )

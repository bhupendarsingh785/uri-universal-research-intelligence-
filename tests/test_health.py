from __future__ import annotations

import pytest

from uri_core.health import HealthMonitor, HealthObservation, HealthStatus


def test_health_monitor_reports_healthy_degraded_and_failed_components():
    monitor = HealthMonitor()
    monitor.register("evidence_db", lambda: True)
    monitor.register("agent_memory", lambda: HealthObservation(
        False, "backup is overdue", {"last_backup": "unknown"}
    ))
    def broken():
        raise OSError("secret-bearing low-level error")
    monitor.register("source_gateway", broken)
    report = monitor.run()
    assert report.status is HealthStatus.FAILED
    assert [item.status for item in report.results] == [
        HealthStatus.HEALTHY, HealthStatus.DEGRADED, HealthStatus.FAILED
    ]
    assert "secret-bearing" not in report.results[2].summary


def test_health_monitor_rejects_duplicate_and_invalid_checks():
    monitor = HealthMonitor()
    monitor.register("database", lambda: True)
    with pytest.raises(ValueError, match="already registered"):
        monitor.register("database", lambda: True)
    with pytest.raises(TypeError):
        monitor.register("not_callable", None)


def test_health_observation_bounds_json_details():
    with pytest.raises(ValueError, match="finite JSON"):
        HealthObservation(True, "ok", {"bad": float("nan")})
    with pytest.raises(ValueError, match="16 KiB"):
        HealthObservation(True, "ok", {"large": "x" * 20000})


def test_empty_health_monitor_is_unknown_not_healthy():
    assert HealthMonitor().run().status is HealthStatus.DEGRADED

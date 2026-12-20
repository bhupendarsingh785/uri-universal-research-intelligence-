"""Pluggable health checks for URI subsystem stewardship."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from threading import RLock
from typing import Any, Callable


class HealthStatus(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class HealthObservation:
    healthy: bool
    summary: str
    details: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.healthy, bool):
            raise TypeError("healthy must be a boolean")
        if not isinstance(self.summary, str) or not self.summary.strip() or len(self.summary) > 2000:
            raise ValueError("summary must be a non-empty string of at most 2000 characters")
        payload = {} if self.details is None else self.details
        if not isinstance(payload, dict):
            raise TypeError("details must be a dictionary or None")
        try:
            encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False, sort_keys=True)
        except (TypeError, ValueError) as exc:
            raise ValueError("health details must be finite JSON data") from exc
        if len(encoded.encode("utf-8")) > 16384:
            raise ValueError("health details exceed 16 KiB")
        object.__setattr__(self, "details", payload)


@dataclass(frozen=True, slots=True)
class HealthResult:
    component: str
    status: HealthStatus
    summary: str
    details: dict[str, Any]


@dataclass(frozen=True, slots=True)
class HealthReport:
    generated_at: datetime
    results: tuple[HealthResult, ...]

    @property
    def status(self) -> HealthStatus:
        if not self.results:
            return HealthStatus.DEGRADED
        if any(item.status is HealthStatus.FAILED for item in self.results):
            return HealthStatus.FAILED
        if any(item.status is HealthStatus.DEGRADED for item in self.results):
            return HealthStatus.DEGRADED
        return HealthStatus.HEALTHY


class HealthMonitor:
    """Runs explicitly registered, bounded, side-effect-free subsystem probes."""

    def __init__(self) -> None:
        self._checks: dict[str, Callable[[], bool | HealthObservation]] = {}
        self._lock = RLock()

    def register(self, component: str, probe: Callable[[], bool | HealthObservation]) -> None:
        if not isinstance(component, str) or not component.strip():
            raise ValueError("component must be a non-empty string")
        if not callable(probe):
            raise TypeError("probe must be callable")
        key = component.strip()
        with self._lock:
            if key in self._checks:
                raise ValueError(f"health check already registered: {key}")
            self._checks[key] = probe

    def unregister(self, component: str) -> None:
        with self._lock:
            if component not in self._checks:
                raise KeyError(f"unknown health check: {component}")
            del self._checks[component]

    def run(self) -> HealthReport:
        with self._lock:
            checks = tuple(self._checks.items())
        results = []
        for name, probe in checks:
            try:
                observation = probe()
                if isinstance(observation, bool):
                    observation = HealthObservation(observation, "probe returned boolean")
                if not isinstance(observation, HealthObservation):
                    raise TypeError("health probe must return bool or HealthObservation")
                status = HealthStatus.HEALTHY if observation.healthy else HealthStatus.DEGRADED
                results.append(HealthResult(name, status, observation.summary, observation.details or {}))
            except Exception as exc:
                results.append(HealthResult(
                    name, HealthStatus.FAILED,
                    f"health probe failed: {type(exc).__name__}", {},
                ))
        return HealthReport(datetime.now(timezone.utc), tuple(results))

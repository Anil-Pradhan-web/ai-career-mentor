"""
Shared thread-safe provider health & cooldown state across REST and WebSocket LLM callers.
"""
from __future__ import annotations

import random
import threading
import time
from typing import Optional

_LOCK = threading.Lock()
_CIRCUIT_BREAKERS: dict[str, dict] = {}


def normalize_provider(provider: Optional[str]) -> str:
    cleaned = (provider or "groq").strip().lower()
    if cleaned == "gemini":
        return "google"
    return cleaned


def get_circuit_breaker(provider: str) -> dict:
    """Return the shared state entry for a provider (thread-safe creation)."""
    key = normalize_provider(provider)
    with _LOCK:
        if key not in _CIRCUIT_BREAKERS:
            _CIRCUIT_BREAKERS[key] = {"fails": 0, "disabled_until": 0.0}
        return _CIRCUIT_BREAKERS[key]


def is_provider_disabled(provider: str) -> bool:
    """True when provider is currently within an open cooldown/breaker window."""
    key = normalize_provider(provider)
    with _LOCK:
        entry = _CIRCUIT_BREAKERS.get(key)
        if not entry:
            return False
        return time.time() < float(entry.get("disabled_until", 0.0))


def record_provider_success(provider: Optional[str] = None) -> None:
    """Reset failure counter and cooldown after a successful provider response."""
    if not provider:
        return
    key = normalize_provider(provider)
    with _LOCK:
        if key not in _CIRCUIT_BREAKERS:
            _CIRCUIT_BREAKERS[key] = {"fails": 0, "disabled_until": 0.0}
        else:
            _CIRCUIT_BREAKERS[key]["fails"] = 0
            _CIRCUIT_BREAKERS[key]["disabled_until"] = 0.0


def record_provider_failure(
    provider: str,
    base_disable_secs: float = 20.0,
    max_disable_secs: float = 60.0,
) -> tuple[int, float]:
    """Increment consecutive failure count and open exponential cooldown window."""
    key = normalize_provider(provider)
    with _LOCK:
        if key not in _CIRCUIT_BREAKERS:
            _CIRCUIT_BREAKERS[key] = {"fails": 0, "disabled_until": 0.0}
        cb = _CIRCUIT_BREAKERS[key]
        cb["fails"] = int(cb.get("fails", 0)) + 1
        trips = cb["fails"]
        disable_secs = min(base_disable_secs * (2 ** (trips - 1)), max_disable_secs)
        cb["disabled_until"] = time.time() + disable_secs
        return trips, disable_secs


def set_permanent_provider_disable(provider: str, disable_secs: float = 3600.0) -> None:
    """Long cooldown for auth/billing failures (401/402/403)."""
    key = normalize_provider(provider)
    with _LOCK:
        if key not in _CIRCUIT_BREAKERS:
            _CIRCUIT_BREAKERS[key] = {"fails": 1, "disabled_until": time.time() + disable_secs}
        else:
            _CIRCUIT_BREAKERS[key]["fails"] = max(1, int(_CIRCUIT_BREAKERS[key].get("fails", 0)))
            _CIRCUIT_BREAKERS[key]["disabled_until"] = time.time() + disable_secs


def apply_provider_cooldown(provider: str, seconds: float = 25.0) -> None:
    """Place provider on shared cooldown (e.g. after 429 rate-limit exhaustion)."""
    key = normalize_provider(provider)
    wait = max(1.0, float(seconds))
    with _LOCK:
        if key not in _CIRCUIT_BREAKERS:
            _CIRCUIT_BREAKERS[key] = {"fails": 1, "disabled_until": time.time() + wait}
        else:
            _CIRCUIT_BREAKERS[key]["disabled_until"] = max(
                float(_CIRCUIT_BREAKERS[key].get("disabled_until", 0.0)),
                time.time() + wait,
            )


def reset_provider_health(provider: Optional[str] = None) -> None:
    """Reset one or all shared provider breakers in-place so existing references stay synchronized."""
    with _LOCK:
        if provider:
            key = normalize_provider(provider)
            if key in _CIRCUIT_BREAKERS:
                _CIRCUIT_BREAKERS[key]["fails"] = 0
                _CIRCUIT_BREAKERS[key]["disabled_until"] = 0.0
            else:
                _CIRCUIT_BREAKERS[key] = {"fails": 0, "disabled_until": 0.0}
        else:
            for cb in _CIRCUIT_BREAKERS.values():
                cb["fails"] = 0
                cb["disabled_until"] = 0.0
            _CIRCUIT_BREAKERS.clear()


def sleep_backoff_with_jitter(base_seconds: float) -> None:
    """Sleep with +/-15% jitter via time.sleep so monkeypatched tests remain instant."""
    delay = max(0.0, float(base_seconds)) * random.uniform(0.85, 1.15)
    time.sleep(delay)

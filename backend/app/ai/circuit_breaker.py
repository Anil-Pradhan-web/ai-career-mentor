import asyncio
import inspect
import time
from enum import Enum
from typing import Any, Callable, Optional
from loguru import logger


class CircuitState(str, Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreakerError(Exception):
    """Base exception for circuit breaker events."""
    pass


class CircuitBreakerOpenError(CircuitBreakerError):
    """Raised when an operation is attempted while the circuit breaker is OPEN."""
    def __init__(self, message: str = "Circuit breaker is OPEN", retry_after: float = 0.0):
        super().__init__(message)
        self.retry_after = retry_after


class CircuitBreaker:
    """
    Stateful circuit breaker for external service resilience.

    States:
      - CLOSED: Normal operation. Successes reset failure counts.
      - OPEN: Tripped after failure_threshold consecutive failures. Fast-rejects requests.
      - HALF_OPEN: Entered after recovery_timeout elapses. Allows trial probe request.
    """

    def __init__(
        self,
        name: str = "default",
        failure_threshold: int = 3,
        recovery_timeout: float = 30.0,
    ):
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.last_failure_time: float = 0.0
        self._state: CircuitState = CircuitState.CLOSED
        self._probe_in_flight: bool = False

    @property
    def state(self) -> CircuitState:
        """Dynamically evaluate state based on recovery timeout expiration."""
        if self._state == CircuitState.OPEN:
            elapsed = time.time() - self.last_failure_time
            if elapsed >= self.recovery_timeout:
                logger.info(
                    f"[circuit_breaker:{self.name}] Recovery timeout {self.recovery_timeout}s elapsed. "
                    "Transitioning OPEN -> HALF_OPEN."
                )
                self._state = CircuitState.HALF_OPEN
                self._probe_in_flight = False
        return self._state

    def allow_request(self) -> bool:
        """Return True if a request is permitted to proceed with single-flight probe guard in HALF_OPEN."""
        current = self.state
        if current == CircuitState.CLOSED:
            return True
        if current == CircuitState.HALF_OPEN:
            if not self._probe_in_flight:
                self._probe_in_flight = True
                return True
            return False
        return False

    def can_execute(self) -> bool:
        """Alias for allow_request."""
        return self.allow_request()

    def record_success(self) -> None:
        """Record a successful operation. Resets failure count and closes circuit."""
        if self._state != CircuitState.CLOSED:
            logger.info(
                f"[circuit_breaker:{self.name}] Probe succeeded. "
                f"Transitioning {self._state.value} -> CLOSED."
            )
        self.failure_count = 0
        self._probe_in_flight = False
        self._state = CircuitState.CLOSED

    def record_failure(self) -> None:
        """Record an operation failure. Trips circuit to OPEN if threshold reached."""
        self.failure_count += 1
        self.last_failure_time = time.time()
        self._probe_in_flight = False

        if self._state == CircuitState.HALF_OPEN or self.failure_count >= self.failure_threshold:
            self._state = CircuitState.OPEN
            logger.warning(
                f"[circuit_breaker:{self.name}] Failure threshold reached "
                f"({self.failure_count}/{self.failure_threshold}). Circuit tripped to OPEN. "
                f"Fast-rejecting requests for {self.recovery_timeout}s."
            )

    def reset(self) -> None:
        """Manually reset the circuit breaker to clean CLOSED state."""
        self.failure_count = 0
        self.last_failure_time = 0.0
        self._probe_in_flight = False
        self._state = CircuitState.CLOSED

    async def call(self, func: Callable, *args: Any, **kwargs: Any) -> Any:
        """
        Execute an async (or sync) callable wrapped in circuit breaker protection.
        Fast-rejects with CircuitBreakerOpenError if OPEN or if probe in flight.
        """
        if not self.allow_request():
            remaining = max(0.0, self.recovery_timeout - (time.time() - self.last_failure_time))
            raise CircuitBreakerOpenError(
                f"Circuit breaker '{self.name}' is OPEN. Fast-rejecting request. Retry in {remaining:.1f}s",
                retry_after=remaining,
            )

        try:
            if inspect.iscoroutinefunction(func):
                result = await func(*args, **kwargs)
            else:
                result = func(*args, **kwargs)
                if inspect.isawaitable(result):
                    result = await result
            self.record_success()
            return result
        except Exception:
            self.record_failure()
            raise

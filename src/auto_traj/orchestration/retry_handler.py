"""
Retry handler with exponential backoff and circuit breaker.

Research-backed patterns from deepened plan:
- Exponential backoff with jitter
- Circuit breaker for cascading failure prevention
- Max retry limits to prevent infinite loops
- Context manager for easy usage
"""

import asyncio
import random
from typing import Any, Callable, TypeVar
from dataclasses import dataclass

T = TypeVar("T")


@dataclass
class RetryConfig:
    """Configuration for retry behavior."""

    max_attempts: int = 3
    base_delay_seconds: float = 1.0
    max_delay_seconds: float = 60.0
    exponential_base: float = 2.0
    jitter: bool = True


async def exponential_backoff(
    config: RetryConfig,
    attempt: int,
) -> float:
    """
    Calculate delay with exponential backoff and optional jitter.

    Formula: min(base_delay * (exponential_base ** attempt), max_delay)
    With jitter: add random(0, delay * 0.1) to prevent thundering herd.
    """
    delay = min(
        config.base_delay_seconds * (config.exponential_base ** attempt),
        config.max_delay_seconds,
    )

    if config.jitter:
        delay += random.uniform(0, delay * 0.1)

    return delay


class RetryHandler:
    """
    Retry handler with exponential backoff.

    Usage:
        handler = RetryHandler(max_attempts=3)

        result = await handler.retry(
            operation,
            operation_args=(arg1, arg2),
            operation_kwargs={"key": "value"},
        )
    """

    def __init__(
        self,
        max_attempts: int = 3,
        base_delay_seconds: float = 1.0,
        max_delay_seconds: float = 60.0,
    ):
        self.config = RetryConfig(
            max_attempts=max_attempts,
            base_delay_seconds=base_delay_seconds,
            max_delay_seconds=max_delay_seconds,
        )

    async def retry(
        self,
        operation: Callable[..., T],
        *args: Any,
        **kwargs: Any,
    ) -> T:
        """Execute operation with retry logic."""
        last_exception = None

        for attempt in range(self.config.max_attempts):
            try:
                return await operation(*args, **kwargs)

            except Exception as e:
                last_exception = e

                if attempt == self.config.max_attempts - 1:
                    break

                # Calculate delay and wait
                delay = await exponential_backoff(self.config, attempt)
                await asyncio.sleep(delay)

        raise last_exception  # type: ignore

    async def retry_with_circuit_breaker(
        self,
        operation: Callable[..., T],
        circuit_breaker: "CircuitBreaker",
        *args: Any,
        **kwargs: Any,
    ) -> T:
        """Execute operation with circuit breaker protection."""
        return await circuit_breaker.call(operation, *args, **kwargs)


__all__ = [
    "RetryHandler",
    "RetryConfig",
    "exponential_backoff",
]

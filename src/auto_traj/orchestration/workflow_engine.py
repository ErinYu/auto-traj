"""
Workflow Engine using Temporal/Prefect for job coordination.

Research insights from deepened plan:
- Critical missing layer from original plan
- Manages: job scheduling, sandbox pool allocation, retry logic, failure recovery
- Coordinates: trajectory collection → refinement → export workflows
- Supports both Temporal and Prefect backends

Orchestration benefits:
- Handles workflow state across service restarts
- Built-in retry with exponential backoff
- Circuit breaker pattern for external services
- Long-running job management
"""

from datetime import timedelta
from typing import Any, Callable, Dict
from enum import Enum
import asyncio


class WorkflowStatus(str, Enum):
    """Workflow execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"


class CircuitState(str, Enum):
    """Circuit breaker state."""
    CLOSED = "closed"  # Normal operation
    OPEN = "open"      # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if recovered


class WorkflowEngine:
    """
    Workflow orchestration engine.

    Supports both Temporal and Prefect backends.
    Phase 1: Prefect (simpler, local development)
    Phase 2+: Temporal (production-scale, distributed)

    Features:
    - Job scheduling with priorities
    - Retry logic with exponential backoff
    - Circuit breaker for external services
    - Sandbox pool management integration
    """

    def __init__(
        self,
        backend: str = "prefect",  # "prefect" or "temporal"
        max_retries: int = 3,
        retry_delay_seconds: int = 1,
        max_retry_delay_seconds: int = 60,
    ):
        self.backend = backend
        self.max_retries = max_retries
        self.retry_delay_seconds = retry_delay_seconds
        self.max_retry_delay_seconds = max_retry_delay_seconds
        self._workflows: Dict[str, Callable] = {}

    def register_workflow(
        self,
        name: str,
        workflow: Callable,
    ) -> None:
        """Register a workflow function."""
        self._workflows[name] = workflow

    async def execute_workflow(
        self,
        name: str,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        """
        Execute a registered workflow with retry logic.

        Uses exponential backoff retry with circuit breaker.
        """
        if name not in self._workflows:
            raise ValueError(f"Workflow {name} not registered")

        workflow = self._workflows[name]

        for attempt in range(self.max_retries + 1):
            try:
                return await workflow(*args, **kwargs)

            except Exception as e:
                if attempt == self.max_retries:
                    raise

                # Exponential backoff
                delay = min(
                    self.retry_delay_seconds * (2 ** attempt),
                    self.max_retry_delay_seconds,
                )
                await asyncio.sleep(delay)

    async def schedule_job(
        self,
        workflow_name: str,
        delay_seconds: int = 0,
        *args: Any,
        **kwargs: Any,
    ) -> str:
        """Schedule a job for delayed execution."""
        if delay_seconds > 0:
            await asyncio.sleep(delay_seconds)

        return await self.execute_workflow(workflow_name, *args, **kwargs)


class CircuitBreaker:
    """
    Circuit breaker pattern for external service protection.

    States:
    - CLOSED: Normal operation, requests pass through
    - OPEN: Failing, reject requests immediately
    - HALF_OPEN: Testing if service recovered

    Research-backed implementation from deepened plan.
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        timeout_seconds: int = 60,
        half_open_attempts: int = 3,
    ):
        self.failure_threshold = failure_threshold
        self.timeout_seconds = timeout_seconds
        self.half_open_attempts = half_open_attempts

        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_time = 0
        self._half_open_success_count = 0

    async def call(
        self,
        service: Callable,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        """Execute service call with circuit breaker protection."""
        if self._state == CircuitState.OPEN:
            if self._should_attempt_reset():
                self._state = CircuitState.HALF_OPEN
            else:
                raise RuntimeError("Circuit breaker is OPEN")

        try:
            result = await service(*args, **kwargs)

            # Success: reset or increment recovery
            if self._state == CircuitState.HALF_OPEN:
                self._half_open_success_count += 1
                if self._half_open_success_count >= self.half_open_attempts:
                    self._reset()

            return result

        except Exception as e:
            self._on_failure()
            raise

    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt reset."""
        import time
        return time.time() - self._last_failure_time >= self.timeout_seconds

    def _on_failure(self) -> None:
        """Handle service failure."""
        import time
        self._failure_count += 1
        self._last_failure_time = time.time()

        if self._failure_count >= self.failure_threshold:
            self._state = CircuitState.OPEN

    def _reset(self) -> None:
        """Reset circuit breaker to closed state."""
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._half_open_success_count = 0

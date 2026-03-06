"""Tests for WorkflowEngine orchestration."""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from auto_traj.orchestration.workflow_engine import (
    WorkflowEngine,
    WorkflowStatus,
    CircuitBreaker,
    CircuitState,
)


class TestWorkflowEngine:
    """Test workflow engine registration and execution."""

    def test_register_workflow(self):
        """Test workflow registration."""
        engine = WorkflowEngine(backend="prefect")

        async def dummy_workflow():
            return "result"

        engine.register_workflow("dummy", dummy_workflow)

        assert "dummy" in engine._workflows
        assert engine._workflows["dummy"] == dummy_workflow

    @pytest.mark.asyncio
    async def test_execute_workflow_success(self):
        """Test successful workflow execution."""
        engine = WorkflowEngine(backend="prefect", max_retries=2)

        async def successful_workflow():
            return "success"

        engine.register_workflow("test", successful_workflow)
        result = await engine.execute_workflow("test")

        assert result == "success"

    @pytest.mark.asyncio
    async def test_execute_workflow_with_retry(self):
        """Test workflow retry on failure."""
        engine = WorkflowEngine(backend="prefect", max_retries=2, retry_delay_seconds=0.01)

        call_count = 0

        async def flaky_workflow():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("Temporary failure")
            return "success"

        engine.register_workflow("flaky", flaky_workflow)
        result = await engine.execute_workflow("flaky")

        assert result == "success"
        assert call_count == 2  # Failed once, succeeded on retry

    @pytest.mark.asyncio
    async def test_execute_workflow_max_retries_exceeded(self):
        """Test workflow fails after max retries."""
        engine = WorkflowEngine(backend="prefect", max_retries=2, retry_delay_seconds=0.01)

        async def failing_workflow():
            raise ValueError("Permanent failure")

        engine.register_workflow("failing", failing_workflow)

        with pytest.raises(ValueError, match="Permanent failure"):
            await engine.execute_workflow("failing")

    @pytest.mark.asyncio
    async def test_execute_workflow_not_registered(self):
        """Test executing non-existent workflow raises error."""
        engine = WorkflowEngine()

        with pytest.raises(ValueError, match="not registered"):
            await engine.execute_workflow("nonexistent")

    @pytest.mark.asyncio
    async def test_schedule_job_delayed(self):
        """Test scheduling a job with delay."""
        engine = WorkflowEngine()

        async def test_workflow(x):
            return x * 2

        engine.register_workflow("double", test_workflow)

        import time
        start = time.time()
        result = await engine.schedule_job("double", delay_seconds=0.1, x=5)
        elapsed = time.time() - start

        assert result == 10
        assert elapsed >= 0.1  # At least 100ms delay

    @pytest.mark.asyncio
    async def test_schedule_job_immediate(self):
        """Test scheduling a job with no delay executes immediately."""
        engine = WorkflowEngine()

        async def test_workflow(x):
            return x + 1

        engine.register_workflow("increment", test_workflow)

        import time
        start = time.time()
        result = await engine.schedule_job("increment", delay_seconds=0, x=5)
        elapsed = time.time() - start

        assert result == 6
        assert elapsed < 0.1  # Should execute immediately


class TestCircuitBreaker:
    """Test circuit breaker pattern implementation."""

    @pytest.mark.asyncio
    async def test_circuit_breaker_initially_closed(self):
        """Test circuit breaker starts in CLOSED state."""
        breaker = CircuitBreaker()

        assert breaker._state == CircuitState.CLOSED
        assert breaker._failure_count == 0

    @pytest.mark.asyncio
    async def test_circuit_breaker_success_keeps_closed(self):
        """Test successful calls keep circuit CLOSED."""
        breaker = CircuitBreaker(failure_threshold=3)

        async def successful_service():
            return "ok"

        result = await breaker.call(successful_service)

        assert result == "ok"
        assert breaker._state == CircuitState.CLOSED

    @pytest.mark.asyncio
    async def test_circuit_breaker_opens_after_threshold(self):
        """Test circuit opens after failure threshold is reached."""
        breaker = CircuitBreaker(failure_threshold=3, timeout_seconds=0.1)

        async def failing_service():
            raise ValueError("Service unavailable")

        # Trigger failures up to threshold
        for _ in range(3):
            try:
                await breaker.call(failing_service)
            except ValueError:
                pass

        # Circuit should now be OPEN
        assert breaker._state == CircuitState.OPEN

        # Next call should fail immediately
        with pytest.raises(RuntimeError, match="Circuit breaker is OPEN"):
            await breaker.call(failing_service)

    @pytest.mark.asyncio
    async def test_circuit_breaker_half_open_after_timeout(self):
        """Test circuit transitions to HALF_OPEN after timeout."""
        breaker = CircuitBreaker(failure_threshold=2, timeout_seconds=0.1, half_open_attempts=1)

        async def failing_service():
            raise ValueError("Service unavailable")

        # Trigger failures to open circuit
        for _ in range(2):
            try:
                await breaker.call(failing_service)
            except ValueError:
                pass

        assert breaker._state == CircuitState.OPEN

        # Wait for timeout
        await asyncio.sleep(0.15)

        async def successful_service():
            return "ok"

        # Next call should transition to HALF_OPEN and succeed
        result = await breaker.call(successful_service)

        assert result == "ok"
        # With half_open_attempts=1, circuit should reset to CLOSED after one success
        assert breaker._state == CircuitState.CLOSED

    @pytest.mark.asyncio
    async def test_circuit_breaker_recovers_after_successes(self):
        """Test circuit resets to CLOSED after successful attempts in HALF_OPEN."""
        breaker = CircuitBreaker(
            failure_threshold=2,
            timeout_seconds=0.1,
            half_open_attempts=2
        )

        async def failing_service():
            raise ValueError("Service unavailable")

        # Open the circuit
        for _ in range(2):
            try:
                await breaker.call(failing_service)
            except ValueError:
                pass

        assert breaker._state == CircuitState.OPEN

        # Wait for timeout
        await asyncio.sleep(0.15)

        async def successful_service():
            return "ok"

        # First success in HALF_OPEN
        await breaker.call(successful_service)
        assert breaker._state == CircuitState.HALF_OPEN

        # Second success should reset to CLOSED
        await breaker.call(successful_service)
        assert breaker._state == CircuitState.CLOSED
        assert breaker._failure_count == 0

"""Tests for SandboxPool container pooling."""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from auto_traj.sandbox.sandbox_pool import SandboxPool
from auto_traj.sandbox.base_sandbox import SandboxConfig


class TestSandboxPool:
    """Test sandbox pool initialization and lifecycle."""

    @pytest.mark.asyncio
    async def test_pool_initialization(self):
        """Test pool creates correct number of warm containers."""
        pool = SandboxPool(pool_size=5)
        config = SandboxConfig(memory_limit_mb=256)

        with patch('auto_traj.sandbox.sandbox_pool.CodeExecutionSandbox') as MockSandbox:
            mock_sandbox = AsyncMock()
            mock_sandbox.reset = AsyncMock()
            MockSandbox.return_value = mock_sandbox

            await pool.initialize(config)

            assert MockSandbox.call_count == 5
            assert mock_sandbox.reset.call_count == 5
            assert pool._initialized is True

    @pytest.mark.asyncio
    async def test_acquire_from_warm_pool(self):
        """Test acquiring sandbox from warm pool (fast path)."""
        pool = SandboxPool(pool_size=2)
        config = SandboxConfig()

        with patch('auto_traj.sandbox.sandbox_pool.CodeExecutionSandbox') as MockSandbox:
            mock_sandbox = AsyncMock()
            mock_sandbox.execute = AsyncMock(return_value=MagicMock(success=True, output="test"))
            mock_sandbox.reset = AsyncMock()
            mock_sandbox.cleanup = AsyncMock()
            MockSandbox.return_value = mock_sandbox

            await pool.initialize(config)

            # Acquire sandbox using async with (proper context manager usage)
            async with pool.acquire() as sandbox:
                acquired = sandbox

            assert acquired is not None
            assert len(pool._active_sandboxes) == 0  # Returned to pool after use

    @pytest.mark.asyncio
    async def test_acquire_when_pool_exhausted(self):
        """Test acquiring sandbox when pool is exhausted (slow path)."""
        pool = SandboxPool(pool_size=1)

        with patch('auto_traj.sandbox.sandbox_pool.CodeExecutionSandbox') as MockSandbox:
            mock_sandbox = AsyncMock()
            mock_sandbox.execute = AsyncMock(return_value=MagicMock(success=True, output="test"))
            mock_sandbox.reset = AsyncMock()
            mock_sandbox.cleanup = AsyncMock()
            MockSandbox.return_value = mock_sandbox

            # Don't initialize pool, so it's empty
            async with pool.acquire() as sandbox:
                acquired = sandbox

            assert acquired is not None
            # Should create new sandbox, not return to pool
            assert mock_sandbox.cleanup.call_count == 1

    @pytest.mark.asyncio
    async def test_cleanup_all(self):
        """Test cleaning up all sandboxes in pool and active use."""
        pool = SandboxPool(pool_size=3)

        with patch('auto_traj.sandbox.sandbox_pool.CodeExecutionSandbox') as MockSandbox:
            mock_sandbox = AsyncMock()
            mock_sandbox.reset = AsyncMock()
            mock_sandbox.cleanup = AsyncMock()
            MockSandbox.return_value = mock_sandbox

            await pool.initialize(SandboxConfig())

            # Simulate one active sandbox
            active_sandbox = MockSandbox()
            pool._active_sandboxes.add(active_sandbox)

            await pool.cleanup_all()

            assert mock_sandbox.cleanup.call_count == 4  # 3 from pool + 1 active
            assert len(pool._active_sandboxes) == 0

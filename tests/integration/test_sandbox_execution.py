"""Integration tests for sandbox components."""

import pytest

from auto_traj.sandbox.base_sandbox import SandboxConfig
from auto_traj.sandbox.code_execution_sandbox import CodeExecutionSandbox


@pytest.mark.asyncio
class TestCodeExecutionSandbox:
    """Integration tests for Docker-based code execution sandbox."""

    @pytest.fixture
    async def sandbox(self):
        """Create and cleanup sandbox for tests."""
        sb = CodeExecutionSandbox()
        config = SandboxConfig(
            memory_limit_mb=256,
            cpu_limit=0.5,
            timeout_seconds=30,
        )
        await sb.reset(config)
        yield sb
        await sb.cleanup()

    async def test_simple_python_execution(self, sandbox):
        """Test simple Python code execution."""
        result = await sandbox.execute("print('Hello, World!')")
        assert result.success is True
        assert "Hello, World!" in result.output

    async def test_python_with_syntax_error(self, sandbox):
        """Test Python code with syntax error."""
        result = await sandbox.execute("print('unclosed string)")
        assert result.success is False
        assert result.exit_code != 0

    async def test_timeout_enforcement(self, sandbox):
        """Test that timeout is enforced."""
        result = await sandbox.execute(
            "import time; time.sleep(100)",
            timeout_seconds=2,
        )
        assert result.success is False
        # TODO: Verify it was a timeout

    async def test_memory_limit(self, sandbox):
        """Test that memory limit is enforced."""
        result = await sandbox.execute(
            "'x' * 1024 * 1024 * 1024"  # Try to allocate 1GB
        )
        # Should fail due to memory limit (256MB)
        assert result.success is False

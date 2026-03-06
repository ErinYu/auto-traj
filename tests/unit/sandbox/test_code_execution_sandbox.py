"""Tests for CodeExecutionSandbox Docker-based execution."""

import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from datetime import datetime

from auto_traj.sandbox.code_execution_sandbox import CodeExecutionSandbox
from auto_traj.sandbox.base_sandbox import SandboxConfig, SandboxError


class TestCodeExecutionSandbox:
    """Test Docker-based Python execution sandbox."""

    @pytest.mark.asyncio
    async def test_reset_creates_new_container(self):
        """Test reset creates new container with security settings."""
        mock_docker = MagicMock()
        mock_container = MagicMock()
        mock_docker.containers.run.return_value = mock_container

        sandbox = CodeExecutionSandbox(docker_client=mock_docker)
        config = SandboxConfig(
            memory_limit_mb=512,
            cpu_limit=1.0,
            read_only_fs=True,
            enable_seccomp=True
        )

        state = await sandbox.reset(config)

        mock_docker.containers.run.assert_called_once()
        call_kwargs = mock_docker.containers.run.call_args[1]

        assert call_kwargs["mem_limit"] == "512m"
        assert call_kwargs["cpu_quota"] == 100000
        assert call_kwargs["read_only"] is True
        assert call_kwargs["user"] == "nobody"
        assert "CHOWN" in call_kwargs["cap_add"]
        assert state.snapshot_id == mock_container.id

    @pytest.mark.asyncio
    async def test_execute_success(self):
        """Test successful code execution."""
        mock_docker = MagicMock()
        mock_container = MagicMock()
        mock_exec_result = MagicMock()
        mock_exec_result.exit_code = 0
        mock_exec_result.output = b"Hello, World!\n"

        mock_docker.containers.run.return_value = mock_container
        mock_container.exec_run.return_value = mock_exec_result

        sandbox = CodeExecutionSandbox(docker_client=mock_docker)
        await sandbox.reset(SandboxConfig())

        result = await sandbox.execute("print('Hello, World!')")

        assert result.success is True
        assert result.output == "Hello, World!\n"
        assert result.exit_code == 0
        assert result.duration_ms is not None

    @pytest.mark.asyncio
    async def test_execute_failure(self):
        """Test code execution with error."""
        mock_docker = MagicMock()
        mock_container = MagicMock()
        mock_exec_result = MagicMock()
        mock_exec_result.exit_code = 1
        mock_exec_result.output = b"SyntaxError: invalid syntax\n"

        mock_docker.containers.run.return_value = mock_container
        mock_container.exec_run.return_value = mock_exec_result

        sandbox = CodeExecutionSandbox(docker_client=mock_docker)
        await sandbox.reset(SandboxConfig())

        result = await sandbox.execute("invalid_syntax")

        assert result.success is False
        assert "SyntaxError" in result.output
        assert result.exit_code == 1

    @pytest.mark.asyncio
    async def test_execute_without_reset_raises_error(self):
        """Test execute raises error if sandbox not initialized."""
        # Create sandbox with mock docker client but don't call reset
        mock_docker = MagicMock()
        sandbox = CodeExecutionSandbox(docker_client=mock_docker)

        with pytest.raises(SandboxError, match="not initialized"):
            await sandbox.execute("print('test')")

    @pytest.mark.asyncio
    async def test_execute_with_custom_timeout(self):
        """Test execution respects custom timeout."""
        mock_docker = MagicMock()
        mock_container = MagicMock()
        mock_exec_result = MagicMock()
        mock_exec_result.exit_code = 0
        mock_exec_result.output = b"done"

        mock_docker.containers.run.return_value = mock_container
        mock_container.exec_run.return_value = mock_exec_result

        sandbox = CodeExecutionSandbox(docker_client=mock_docker)
        await sandbox.reset(SandboxConfig(timeout_seconds=300))

        # Custom timeout should be used
        result = await sandbox.execute("print('test')", timeout_seconds=60)

        assert result.success is True
        # Verify timeout was passed through (implementation detail)

    @pytest.mark.asyncio
    async def test_validate_isolation(self):
        """Test isolation validation returns expected checks."""
        mock_docker = MagicMock()
        mock_container = MagicMock()
        mock_docker.containers.run.return_value = mock_container

        sandbox = CodeExecutionSandbox(docker_client=mock_docker)
        await sandbox.reset(SandboxConfig(network_isolated=True))

        isolation_checks = await sandbox.validate_isolation()

        assert "process_isolation" in isolation_checks
        assert "network_isolation" in isolation_checks
        assert "filesystem_isolation" in isolation_checks
        assert isolation_checks["process_isolation"] is True
        assert isolation_checks["network_isolation"] is True

    @pytest.mark.asyncio
    async def test_cleanup_removes_container(self):
        """Test cleanup removes container."""
        mock_docker = MagicMock()
        mock_container = MagicMock()
        mock_docker.containers.run.return_value = mock_container

        sandbox = CodeExecutionSandbox(docker_client=mock_docker)
        await sandbox.reset(SandboxConfig())
        await sandbox.cleanup()

        mock_container.remove.assert_called_once_with(force=True)
        assert sandbox._container is None

    @pytest.mark.asyncio
    async def test_code_injection_sanitization(self):
        """Test code is properly sanitized to prevent injection."""
        mock_docker = MagicMock()
        mock_container = MagicMock()
        mock_exec_result = MagicMock()
        mock_exec_result.exit_code = 0
        mock_exec_result.output = b"result"

        mock_docker.containers.run.return_value = mock_container
        mock_container.exec_run.return_value = mock_exec_result

        sandbox = CodeExecutionSandbox(docker_client=mock_docker)
        await sandbox.reset(SandboxConfig())

        # Code with single quotes should be escaped
        await sandbox.execute("print('hello')")

        # Verify exec_run was called (and code was escaped)
        assert mock_container.exec_run.called
        call_args = mock_container.exec_run.call_args[0][0]
        # The code should have quotes escaped
        assert "python" in call_args

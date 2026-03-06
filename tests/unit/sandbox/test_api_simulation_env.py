"""Tests for API Simulation Environment."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import socket

from auto_traj.sandbox.api_simulation_env import (
    APISimulationSandbox,
    MockEndpoint,
    RecordedRequest,
    RecordedResponse,
    HTTPInteraction,
    APISimulationConfig,
)
from auto_traj.sandbox.base_sandbox import SandboxConfig, SandboxError


def _get_free_port():
    """Get a free port for testing."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        s.listen(1)
        port = s.getsockname()[1]
    return port


@pytest.mark.asyncio
class TestAPISimulationSandbox:
    """Test API simulation sandbox."""

    async def test_initialization(self):
        """Test sandbox initialization."""
        port = _get_free_port()
        sandbox = APISimulationSandbox(host="localhost", port=port)

        assert sandbox.host == "localhost"
        assert sandbox.port == port
        assert sandbox._app is None
        assert len(sandbox._interactions) == 0

    async def test_reset_starts_server(self):
        """Test that reset starts the mock API server."""
        port = _get_free_port()
        sandbox = APISimulationSandbox(port=port)

        config = SandboxConfig(
            timeout_seconds=60,
        )

        state = await sandbox.reset(config)

        assert state.mount_point == f"http://localhost:{port}"
        assert state.snapshot_id.startswith("api-sim-")
        assert sandbox._site is not None

        await sandbox.cleanup()

    async def test_execute_request_against_mock_server(self):
        """Test executing HTTP request against mock server."""
        port = _get_free_port()
        sandbox = APISimulationSandbox(port=port)

        # Add mock endpoint
        sandbox.add_endpoint(MockEndpoint(
            path="/api/test",
            method="GET",
            response_template={"message": "Hello, World!"},
        ))

        await sandbox.reset(SandboxConfig())

        # Execute request
        result = await sandbox.execute({
            "method": "GET",
            "path": "/api/test",
        })

        assert result.success is True
        assert '"message": "Hello, World!"' in result.output

        await sandbox.cleanup()

    async def test_execute_with_nonexistent_endpoint(self):
        """Test executing request against non-existent endpoint."""
        port = _get_free_port()
        sandbox = APISimulationSandbox(port=port)

        await sandbox.reset(SandboxConfig())

        # Execute request to non-existent endpoint
        result = await sandbox.execute({
            "method": "GET",
            "path": "/api/nonexistent",
        })

        assert result.success is False
        assert result.exit_code == 404

        await sandbox.cleanup()

    async def test_records_http_interactions(self):
        """Test that HTTP interactions are recorded."""
        port = _get_free_port()
        sandbox = APISimulationSandbox(port=port)

        sandbox.add_endpoint(MockEndpoint(
            path="/api/data",
            method="GET",
            response_template={"data": "test"},
        ))

        await sandbox.reset(SandboxConfig())

        # Make a request
        await sandbox.execute({
            "method": "GET",
            "path": "/api/data",
        })

        # Check interactions were recorded
        interactions = sandbox.get_interactions()
        assert len(interactions) == 1
        assert interactions[0].request.method == "GET"
        assert interactions[0].request.path == "/api/data"
        assert interactions[0].response.status_code == 200

        await sandbox.cleanup()

    async def test_clear_interactions(self):
        """Test clearing recorded interactions."""
        port = _get_free_port()
        sandbox = APISimulationSandbox(port=port)

        sandbox.add_endpoint(MockEndpoint(
            path="/api/test",
            method="GET",
            response_template={"test": True},
        ))

        await sandbox.reset(SandboxConfig())

        # Make some requests
        await sandbox.execute({"method": "GET", "path": "/api/test"})
        await sandbox.execute({"method": "GET", "path": "/api/test"})

        assert len(sandbox.get_interactions()) == 2

        # Clear interactions
        sandbox.clear_interactions()
        assert len(sandbox.get_interactions()) == 0

        await sandbox.cleanup()

    async def test_remove_endpoint(self):
        """Test removing a mock endpoint."""
        port = _get_free_port()
        sandbox = APISimulationSandbox(port=port)

        endpoint = MockEndpoint(
            path="/api/temp",
            method="GET",
            response_template={"temp": True},
        )

        sandbox.add_endpoint(endpoint)
        await sandbox.reset(SandboxConfig())

        # Should work initially
        result = await sandbox.execute({"method": "GET", "path": "/api/temp"})
        assert result.success is True

        # Remove endpoint
        sandbox.remove_endpoint("/api/temp", "GET")

        # Should now return 404
        result = await sandbox.execute({"method": "GET", "path": "/api/temp"})
        assert result.success is False
        assert result.exit_code == 404

        await sandbox.cleanup()

    async def test_validate_isolation(self):
        """Test isolation validation."""
        port = _get_free_port()
        sandbox = APISimulationSandbox(port=port)

        await sandbox.reset(SandboxConfig())

        isolation = await sandbox.validate_isolation()

        assert isolation["process_isolation"] is True
        assert isolation["network_isolation"] is True
        assert isolation["filesystem_isolation"] is True

        await sandbox.cleanup()

    async def test_cleanup_stops_server(self):
        """Test that cleanup stops the server."""
        port = _get_free_port()
        sandbox = APISimulationSandbox(port=port)

        await sandbox.reset(SandboxConfig())
        assert sandbox._site is not None

        await sandbox.cleanup()
        assert sandbox._site is None


@pytest.mark.asyncio
class TestMockEndpoint:
    """Test MockEndpoint dataclass."""

    async def test_default_values(self):
        """Test default endpoint values."""
        endpoint = MockEndpoint(path="/api/test")

        assert endpoint.path == "/api/test"
        assert endpoint.method == "GET"
        assert endpoint.status_code == 200
        assert endpoint.response_template is None
        assert endpoint.response_delay_ms == 0
        assert endpoint.handler is None

    async def test_custom_values(self):
        """Test custom endpoint values."""
        endpoint = MockEndpoint(
            path="/api/data",
            method="POST",
            status_code=201,
            response_template={"created": True},
            response_delay_ms=100,
        )

        assert endpoint.path == "/api/data"
        assert endpoint.method == "POST"
        assert endpoint.status_code == 201
        assert endpoint.response_template == {"created": True}
        assert endpoint.response_delay_ms == 100


@pytest.mark.asyncio
class TestAPISimulationConfig:
    """Test API simulation configuration helpers."""

    async def test_github_repo_mock(self):
        """Test GitHub repo mock configuration."""
        endpoints = APISimulationConfig.github_repo_mock()

        assert len(endpoints) == 2
        assert endpoints[0].path == "/api/repos/{owner}/{repo}"
        assert endpoints[1].path == "/api/repos/{owner}/{repo}/issues"

    async def test_weather_api_mock(self):
        """Test weather API mock configuration."""
        endpoints = APISimulationConfig.weather_api_mock()

        assert len(endpoints) == 1
        assert endpoints[0].path == "/api/weather/{city}"
        assert "temperature" in endpoints[0].response_template

    async def test_database_api_mock(self):
        """Test database API mock configuration."""
        endpoints = APISimulationConfig.database_api_mock()

        assert len(endpoints) == 2
        assert endpoints[0].path == "/api/data/query"
        assert endpoints[1].path == "/api/data/insert"

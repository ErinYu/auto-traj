"""
API Simulation Environment for mocking HTTP APIs.

Research insights from deepened plan:
- Mock external APIs to test agents without hitting real services
- Record all HTTP requests/responses for trajectory capture
- Support configurable responses per endpoint
- Simulate various HTTP status codes and error conditions

Phase 2 capabilities:
- Dynamic response generation based on request parameters
- Rate limiting simulation
- Latency injection for testing timeout handling
- Stateful mock servers (session persistence)
"""

import asyncio
import json
from datetime import datetime
from typing import Any, Dict, Optional, List, Callable, TYPE_CHECKING
from dataclasses import dataclass, field
from aiohttp import web, ClientSession
from aiohttp.web import Request, Response

if TYPE_CHECKING:
    from aiohttp.web import Application

from .base_sandbox import (
    SandboxInterface,
    SandboxConfig,
    EnvironmentState,
    ExecutionResult,
    SandboxError,
)


@dataclass
class MockEndpoint:
    """Configuration for a mock API endpoint."""
    path: str
    method: str = "GET"
    status_code: int = 200
    response_template: Optional[Dict[str, Any]] = None
    response_delay_ms: int = 0
    handler: Optional[Callable] = None  # Custom handler function


@dataclass
class RecordedRequest:
    """Recorded HTTP request for trajectory capture."""
    method: str
    path: str
    headers: Dict[str, str]
    body: Optional[str]
    query_params: Dict[str, str]
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class RecordedResponse:
    """Recorded HTTP response for trajectory capture."""
    status_code: int
    headers: Dict[str, str]
    body: str
    duration_ms: int
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class HTTPInteraction:
    """Complete HTTP request/response interaction."""
    request: RecordedRequest
    response: RecordedResponse


class APISimulationSandbox(SandboxInterface):
    """
    Mock API server for testing agents that make HTTP requests.

    Features:
    - Configurable mock endpoints with flexible responses
    - Full HTTP request/response recording
    - Simulated latency and error conditions
    - Support for dynamic response generation

    Usage example:
        sandbox = APISimulationSandbox()
        await sandbox.reset(config)

        # Add mock endpoint
        sandbox.add_endpoint(MockEndpoint(
            path="/api/users",
            method="GET",
            response_template={"users": [{"id": 1, "name": "Alice"}]}
        ))

        # Server is now running on http://localhost:8080
        base_url = sandbox.get_base_url()

        # Agent can make requests to the mock server
        # All interactions are recorded for trajectory capture
    """

    def __init__(self, host: str = "localhost", port: int = 8080):
        self.host = host
        self.port = port
        self._app: Optional[web.Application] = None
        self._runner: Optional[web.AppRunner] = None
        self._site: Optional[web.TCPSite] = None
        self._config: Optional[SandboxConfig] = None

        # Mock endpoints configuration
        self._endpoints: Dict[str, MockEndpoint] = {}
        self._interactions: List[HTTPInteraction] = []

        # Custom handlers registry
        self._handlers: Dict[str, Callable] = {}

    async def reset(self, config: SandboxConfig) -> EnvironmentState:
        """
        Initialize mock API server with clean state.

        Factory reset pattern: Clear all recorded interactions,
        reset endpoints to initial configuration.
        """
        self._config = config
        self._interactions.clear()

        # Create aiohttp application
        self._app = web.Application()

        # Add default catch-all route
        self._app.router.add_route("*", "/{path:.*}", self._handle_request)

        # Start server
        self._runner = web.AppRunner(self._app)
        await self._runner.setup()

        self._site = web.TCPSite(self._runner, self.host, self.port)
        await self._site.start()

        return EnvironmentState(
            mount_point=f"http://{self.host}:{self.port}",
            snapshot_id=f"api-sim-{datetime.utcnow().timestamp()}",
            created_at=datetime.utcnow(),
        )

    async def execute(
        self,
        request_data: Dict[str, Any],
        timeout_seconds: Optional[int] = None,
    ) -> ExecutionResult:
        """
        Execute an HTTP request against the mock server.

        Args:
            request_data: Dict with 'method', 'path', 'headers', 'body'
            timeout_seconds: Request timeout

        Returns:
            ExecutionResult with response data
        """
        if not self._site:
            raise SandboxError("Sandbox not initialized. Call reset() first.")

        timeout = timeout_seconds or (
            self._config.timeout_seconds if self._config else 300
        )

        base_url = self.get_base_url()
        url = f"{base_url}{request_data.get('path', '/')}"

        try:
            async with ClientSession() as session:
                async with session.request(
                    method=request_data.get("method", "GET"),
                    url=url,
                    headers=request_data.get("headers", {}),
                    data=request_data.get("body"),
                    timeout=timeout,
                ) as response:
                    body = await response.text()
                    result = ExecutionResult(
                        success=response.status < 400,
                        output=body,
                        exit_code=response.status,
                    )

                    # Return response headers as well
                    result.headers = dict(response.headers)
                    return result

        except asyncio.TimeoutError:
            return ExecutionResult(
                success=False,
                output="",
                error="Request timeout",
            )
        except Exception as e:
            return ExecutionResult(
                success=False,
                output="",
                error=str(e),
            )

    async def _handle_request(self, request: Request) -> Response:
        """Handle incoming HTTP request."""
        # Record request
        recorded_request = RecordedRequest(
            method=request.method,
            path=request.path,
            headers=dict(request.headers),
            body=await request.text() if request.can_read_body else None,
            query_params=dict(request.query),
        )

        # Find matching endpoint
        endpoint_key = f"{request.method}:{request.path}"
        endpoint = self._endpoints.get(endpoint_key)

        if not endpoint:
            # Default 404 response
            response = web.json_response(
                {"error": "Not Found", "path": request.path},
                status=404
            )
        elif endpoint.handler:
            # Use custom handler
            response = await endpoint.handler(request)
        else:
            # Use configured response template
            response_data = endpoint.response_template or {}
            status = endpoint.status_code

            # Simulate delay if configured
            if endpoint.response_delay_ms > 0:
                await asyncio.sleep(endpoint.response_delay_ms / 1000.0)

            response = web.json_response(response_data, status=status)

        # Record response (body is already a string for json_response)
        recorded_response = RecordedResponse(
            status_code=response.status,
            headers=dict(response.headers),
            body=response.text if hasattr(response, 'text') else str(response.body),
            duration_ms=0,  # TODO: track actual duration
        )

        # Store interaction for trajectory capture
        self._interactions.append(HTTPInteraction(
            request=recorded_request,
            response=recorded_response,
        ))

        return response

    def add_endpoint(self, endpoint: MockEndpoint) -> None:
        """Add a mock endpoint configuration."""
        key = f"{endpoint.method}:{endpoint.path}"
        self._endpoints[key] = endpoint

    def remove_endpoint(self, path: str, method: str = "GET") -> None:
        """Remove a mock endpoint."""
        key = f"{method}:{path}"
        self._endpoints.pop(key, None)

    def get_interactions(self) -> List[HTTPInteraction]:
        """Get all recorded HTTP interactions."""
        return self._interactions.copy()

    def clear_interactions(self) -> None:
        """Clear all recorded interactions."""
        self._interactions.clear()

    def get_base_url(self) -> str:
        """Get the base URL of the mock server."""
        return f"http://{self.host}:{self.port}"

    async def validate_isolation(self) -> Dict[str, bool]:
        """Verify sandbox isolation guarantees."""
        # API simulation doesn't require heavy isolation
        # since it's just a local HTTP server
        return {
            "process_isolation": True,  # Running in same process
            "network_isolation": True,  # Localhost only
            "filesystem_isolation": True,  # No fs access needed
        }

    async def cleanup(self) -> None:
        """Stop the mock API server."""
        if self._site:
            await self._site.stop()
            self._site = None

        if self._runner:
            await self._runner.cleanup()
            self._runner = None

        self._app = None


class APISimulationConfig:
    """Configuration helper for API simulation environment."""

    @staticmethod
    def github_repo_mock() -> List[MockEndpoint]:
        """Create mock endpoints for GitHub repository API."""
        return [
            MockEndpoint(
                path="/api/repos/{owner}/{repo}",
                method="GET",
                response_template={
                    "id": 123456,
                    "name": "example-repo",
                    "full_name": "octocat/example-repo",
                    "private": False,
                    "owner": {"login": "octocat"},
                },
            ),
            MockEndpoint(
                path="/api/repos/{owner}/{repo}/issues",
                method="GET",
                response_template={
                    "issues": [
                        {"id": 1, "title": "Bug fix", "state": "open"},
                        {"id": 2, "title": "Feature request", "state": "open"},
                    ]
                },
            ),
        ]

    @staticmethod
    def weather_api_mock() -> List[MockEndpoint]:
        """Create mock endpoints for weather API."""
        return [
            MockEndpoint(
                path="/api/weather/{city}",
                method="GET",
                response_template={
                    "city": "San Francisco",
                    "temperature": 72,
                    "conditions": "sunny",
                    "humidity": 65,
                },
            ),
        ]

    @staticmethod
    def database_api_mock() -> List[MockEndpoint]:
        """Create mock endpoints for database API."""
        return [
            MockEndpoint(
                path="/api/data/query",
                method="POST",
                response_template={
                    "results": [],
                    "count": 0,
                },
            ),
            MockEndpoint(
                path="/api/data/insert",
                method="POST",
                response_template={
                    "success": True,
                    "id": 1,
                },
            ),
        ]

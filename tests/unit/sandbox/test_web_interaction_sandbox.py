"""Tests for Web Interaction Sandbox."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from auto_traj.sandbox.web_interaction_sandbox import (
    WebInteractionSandbox,
    BrowserConfig,
    BrowserType,
    NavigationAction,
    PageSnapshot,
    JavaScriptExecution,
    WebInteractionConfig,
)
from auto_traj.sandbox.base_sandbox import SandboxConfig, SandboxError


class TestBrowserConfig:
    """Test BrowserConfig dataclass."""

    def test_default_values(self):
        """Test default browser configuration."""
        config = BrowserConfig()

        assert config.browser_type == BrowserType.CHROMIUM
        assert config.headless is True
        assert config.viewport_width == 1920
        assert config.viewport_height == 1080
        assert config.navigation_timeout_ms == 30000

    def test_custom_values(self):
        """Test custom browser configuration."""
        config = BrowserConfig(
            browser_type=BrowserType.FIREFOX,
            headless=False,
            viewport_width=1280,
            viewport_height=720,
        )

        assert config.browser_type == BrowserType.FIREFOX
        assert config.headless is False
        assert config.viewport_width == 1280
        assert config.viewport_height == 720


@pytest.mark.asyncio
class TestWebInteractionSandbox:
    """Test web interaction sandbox (without Playwright installed)."""

    async def test_initialization(self):
        """Test sandbox initialization."""
        config = BrowserConfig(browser_type=BrowserType.CHROMIUM)
        sandbox = WebInteractionSandbox(config)

        assert sandbox._config == config
        assert sandbox._browser is None
        assert sandbox._page is None
        assert len(sandbox._navigation_actions) == 0

    async def test_reset_without_playwright_raises_error(self):
        """Test that reset fails without Playwright installed."""
        sandbox = WebInteractionSandbox()

        with pytest.raises(SandboxError, match="playwright module is required"):
            await sandbox.reset(SandboxConfig())

    async def test_execute_without_reset_raises_error(self):
        """Test that execute fails without calling reset first."""
        sandbox = WebInteractionSandbox()

        with pytest.raises(SandboxError, match="Browser not initialized"):
            await sandbox.execute({"action": "goto", "url": "https://example.com"})

    async def test_get_navigation_actions(self):
        """Test getting navigation actions."""
        sandbox = WebInteractionSandbox()

        # Add mock action
        sandbox._navigation_actions.append(NavigationAction(
            action_type="goto",
            selector=None,
            value="https://example.com",
        ))

        actions = sandbox.get_navigation_actions()

        assert len(actions) == 1
        assert actions[0].action_type == "goto"

    async def test_get_page_snapshots(self):
        """Test getting page snapshots."""
        sandbox = WebInteractionSandbox()

        # Add mock snapshot
        sandbox._page_snapshots.append(PageSnapshot(
            url="https://example.com",
            title="Example",
            html="<html></html>",
            screenshot_b64="abc123",
        ))

        snapshots = sandbox.get_page_snapshots()

        assert len(snapshots) == 1
        assert snapshots[0].url == "https://example.com"

    async def test_get_js_executions(self):
        """Test getting JavaScript executions."""
        sandbox = WebInteractionSandbox()

        # Add mock execution
        sandbox._js_executions.append(JavaScriptExecution(
            code="document.title",
            result="Example",
            error=None,
            execution_time_ms=10,
        ))

        executions = sandbox.get_js_executions()

        assert len(executions) == 1
        assert executions[0].code == "document.title"

    async def test_clear_recordings(self):
        """Test clearing all recordings."""
        sandbox = WebInteractionSandbox()

        # Add mock data
        sandbox._navigation_actions.append(NavigationAction(
            action_type="goto",
            selector=None,
            value="https://example.com",
        ))
        sandbox._page_snapshots.append(PageSnapshot(
            url="https://example.com",
            title="Example",
            html=None,
            screenshot_b64=None,
        ))

        assert len(sandbox._navigation_actions) == 1
        assert len(sandbox._page_snapshots) == 1

        # Clear recordings
        sandbox.clear_recordings()

        assert len(sandbox._navigation_actions) == 0
        assert len(sandbox._page_snapshots) == 0

    async def test_validate_isolation(self):
        """Test isolation validation."""
        sandbox = WebInteractionSandbox()

        isolation = await sandbox.validate_isolation()

        assert isolation["process_isolation"] is True
        assert isolation["network_isolation"] is True
        assert isolation["filesystem_isolation"] is True

    async def test_cleanup_without_initialization(self):
        """Test cleanup without initialization."""
        sandbox = WebInteractionSandbox()

        # Should not raise error
        await sandbox.cleanup()

        assert sandbox._browser is None
        assert sandbox._page is None


@pytest.mark.asyncio
class TestNavigationAction:
    """Test NavigationAction dataclass."""

    async def test_default_values(self):
        """Test default navigation action."""
        action = NavigationAction(
            action_type="goto",
            selector=None,
            value="https://example.com",
        )

        assert action.action_type == "goto"
        assert action.selector is None
        assert action.value == "https://example.com"
        assert action.metadata == {}

    async def test_with_metadata(self):
        """Test navigation action with metadata."""
        action = NavigationAction(
            action_type="click",
            selector="#button",
            value=None,
            metadata={"duration_ms": 100},
        )

        assert action.action_type == "click"
        assert action.selector == "#button"
        assert action.value is None
        assert action.metadata["duration_ms"] == 100


@pytest.mark.asyncio
class TestPageSnapshot:
    """Test PageSnapshot dataclass."""

    async def test_default_values(self):
        """Test default page snapshot."""
        snapshot = PageSnapshot(
            url="https://example.com",
            title="Example",
            html="<html></html>",
            screenshot_b64="abc123",
        )

        assert snapshot.url == "https://example.com"
        assert snapshot.title == "Example"
        assert snapshot.html == "<html></html>"
        assert snapshot.screenshot_b64 == "abc123"
        assert snapshot.metadata == {}

    async def test_with_metadata(self):
        """Test page snapshot with metadata."""
        snapshot = PageSnapshot(
            url="https://example.com",
            title="Example",
            html=None,
            screenshot_b64=None,
            metadata={"viewport": {"width": 1920, "height": 1080}},
        )

        assert snapshot.metadata["viewport"]["width"] == 1920


@pytest.mark.asyncio
class TestJavaScriptExecution:
    """Test JavaScriptExecution dataclass."""

    async def test_successful_execution(self):
        """Test successful JavaScript execution."""
        execution = JavaScriptExecution(
            code="document.title",
            result="Example",
            error=None,
            execution_time_ms=10,
        )

        assert execution.code == "document.title"
        assert execution.result == "Example"
        assert execution.error is None
        assert execution.execution_time_ms == 10

    async def test_failed_execution(self):
        """Test failed JavaScript execution."""
        execution = JavaScriptExecution(
            code="invalid.function()",
            result=None,
            error="ReferenceError: invalid is not defined",
            execution_time_ms=5,
        )

        assert execution.code == "invalid.function()"
        assert execution.result is None
        assert execution.error == "ReferenceError: invalid is not defined"


@pytest.mark.asyncio
class TestWebInteractionConfig:
    """Test web interaction configuration helpers."""

    async def test_headless_chromium(self):
        """Test headless Chromium configuration."""
        config = WebInteractionConfig.headless_chromium()

        assert config.browser_type == BrowserType.CHROMIUM
        assert config.headless is True

    async def test_headed_firefox(self):
        """Test headed Firefox configuration."""
        config = WebInteractionConfig.headed_firefox()

        assert config.browser_type == BrowserType.FIREFOX
        assert config.headless is False

    async def test_mobile_webkit(self):
        """Test mobile WebKit configuration."""
        config = WebInteractionConfig.mobile_webkit()

        assert config.browser_type == BrowserType.WEBKIT
        assert config.viewport_width == 375
        assert config.viewport_height == 667
        assert "iPhone" in config.user_agent

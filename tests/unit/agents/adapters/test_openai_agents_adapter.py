"""Tests for OpenAI Agents SDK adapter."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import asyncio

from auto_traj.agents.adapters.openai_agents_adapter import (
    OpenAIAgentsTrajectoryRecorder,
    OpenAIAgentsAdapter,
    record_openai_assistant,
    wrap_function_calls,
)
from auto_traj.trajectory.schemas.atif_v16 import StepStatus


class TestOpenAIAgentsTrajectoryRecorder:
    """Test OpenAI Agents trajectory recorder (without openai installed)."""

    @pytest.fixture(autouse=True)
    def check_openai_not_installed(self):
        """Skip tests if openai IS installed (test only applies when not installed)."""
        try:
            import openai  # noqa: F401
            pytest.skip("openai is installed, these tests test behavior when not installed")
        except ImportError:
            pass

    def test_initialization_without_openai_raises_error(self):
        """Test that initialization fails without OpenAI installed."""
        with pytest.raises(ImportError, match="openai is required"):
            OpenAIAgentsTrajectoryRecorder(
                task_description="Test task",
                assistant_id="test-assistant",
            )


class TestOpenAIAgentsAdapter:
    """Test OpenAI Agents adapter."""

    @pytest.fixture(autouse=True)
    def check_openai_not_installed(self):
        """Skip tests if openai IS installed."""
        try:
            import openai  # noqa: F401
            pytest.skip("openai is installed")
        except ImportError:
            pass

    def test_initialization(self):
        """Test adapter initialization."""
        adapter = OpenAIAgentsAdapter()

        assert adapter._recorders == {}

    def test_create_recorder_without_openai_raises_error(self):
        """Test that creating recorder fails without OpenAI installed."""
        adapter = OpenAIAgentsAdapter()

        with pytest.raises(ImportError, match="openai is required"):
            adapter.create_recorder(
                task_description="Test task",
                assistant_id="test-assistant",
            )

    def test_wrap_client_without_openai_raises_error(self):
        """Test that wrapping client fails without OpenAI installed."""
        adapter = OpenAIAgentsAdapter()

        mock_client = MagicMock()

        with pytest.raises(ImportError, match="openai is required"):
            adapter.wrap_client(
                mock_client,
                task_description="Test task",
                assistant_id="test-assistant",
            )


class TestRecordOpenAIAssistant:
    """Test convenience function for recording OpenAI assistant."""

    @pytest.fixture(autouse=True)
    def check_openai_not_installed(self):
        """Skip tests if openai IS installed."""
        try:
            import openai  # noqa: F401
            pytest.skip("openai is installed")
        except ImportError:
            pass

    def test_without_openai_raises_error(self):
        """Test that function fails without OpenAI installed."""
        mock_client = MagicMock()

        with pytest.raises(ImportError, match="openai is required"):
            record_openai_assistant(
                mock_client,
                "Test task",
            )


@pytest.mark.openai
class TestOpenAIAgentsTrajectoryRecorderWithOpenAI:
    """Test OpenAI Agents trajectory recorder (requires openai)."""

    @pytest.fixture(autouse=True)
    def check_openai(self):
        """Skip tests if openai is not installed."""
        try:
            import openai  # noqa: F401
        except ImportError:
            pytest.skip("openai not installed")

    @pytest.mark.asyncio
    async def test_initialization_with_openai(self):
        """Test recorder initialization with OpenAI installed."""
        recorder = OpenAIAgentsTrajectoryRecorder(
            task_description="Solve math problem",
            assistant_id="math-assistant",
        )

        assert recorder.task_description == "Solve math problem"
        assert recorder.assistant_id == "math-assistant"
        assert recorder.trajectory.agent_framework == "openai"
        assert len(recorder.trajectory.steps) == 0

    @pytest.mark.asyncio
    async def test_record_message(self):
        """Test recording assistant/user message."""
        recorder = OpenAIAgentsTrajectoryRecorder(
            task_description="Test",
            assistant_id="test-assistant",
        )

        recorder.record_message("assistant", "Hello, how can I help?")

        assert len(recorder.trajectory.steps) == 1
        step = recorder.trajectory.steps[0]

        assert step.action_type == "thought"
        assert "[assistant]" in step.action_content
        assert step.action_parameters["role"] == "assistant"

    @pytest.mark.asyncio
    async def test_record_function_result_success(self):
        """Test recording successful function result."""
        recorder = OpenAIAgentsTrajectoryRecorder(
            task_description="Test",
            assistant_id="test-assistant",
        )

        recorder.record_function_result(
            tool_call_id="call-123",
            function_name="calculator",
            result=42,
            success=True,
        )

        assert len(recorder.trajectory.steps) == 1
        step = recorder.trajectory.steps[0]

        assert step.action_type == "tool_use"
        assert step.action_content == "calculator"
        assert step.observation_type == "result"
        assert step.status == StepStatus.COMPLETED

    @pytest.mark.asyncio
    async def test_record_function_result_failure(self):
        """Test recording failed function result."""
        recorder = OpenAIAgentsTrajectoryRecorder(
            task_description="Test",
            assistant_id="test-assistant",
        )

        recorder.record_function_result(
            tool_call_id="call-123",
            function_name="calculator",
            result="Division by zero",
            success=False,
        )

        assert len(recorder.trajectory.steps) == 1
        step = recorder.trajectory.steps[0]

        assert step.observation_type == "error"
        assert step.status == StepStatus.FAILED

    @pytest.mark.asyncio
    async def test_record_streaming_delta(self):
        """Test recording streaming response delta."""
        recorder = OpenAIAgentsTrajectoryRecorder(
            task_description="Test",
            assistant_id="test-assistant",
        )

        recorder.record_streaming_delta("text", "Hello, world!")

        assert len(recorder.trajectory.steps) == 1
        step = recorder.trajectory.steps[0]

        assert step.action_type == "thought"
        assert "Hello" in step.action_content

    @pytest.mark.asyncio
    async def test_finalize_returns_trajectory(self):
        """Test finalizing returns complete trajectory."""
        recorder = OpenAIAgentsTrajectoryRecorder(
            task_description="Test task",
            assistant_id="test-assistant",
        )

        # Add some steps
        recorder.record_message("user", "Hello")

        trajectory = recorder.finalize()

        assert trajectory.agent_id == "test-assistant"
        assert trajectory.agent_framework == "openai"
        assert trajectory.task_description == "Test task"
        assert trajectory.status == StepStatus.COMPLETED


@pytest.mark.openai
class TestOpenAIAgentsAdapterWithOpenAI:
    """Test OpenAI Agents adapter with openai installed."""

    @pytest.fixture(autouse=True)
    def check_openai(self):
        """Skip tests if openai is not installed."""
        try:
            import openai  # noqa: F401
        except ImportError:
            pytest.skip("openai not installed")

    @pytest.mark.asyncio
    async def test_create_recorder(self):
        """Test creating a recorder."""
        adapter = OpenAIAgentsAdapter()

        recorder = adapter.create_recorder(
            task_description="Test task",
            assistant_id="test-assistant",
        )

        assert recorder.task_description == "Test task"
        assert recorder.assistant_id == "test-assistant"

        # Recorder should be tracked
        assert len(adapter._recorders) == 1

    @pytest.mark.asyncio
    async def test_wrap_client(self):
        """Test wrapping client."""
        from openai import AsyncOpenAI

        adapter = OpenAIAgentsAdapter()

        # Create mock client (with minimal setup)
        client = AsyncOpenAI(api_key="test-key")

        wrapped_client, recorder = adapter.wrap_client(
            client,
            task_description="Test task",
            assistant_id="test-assistant",
        )

        assert wrapped_client is not None
        assert recorder.assistant_id == "test-assistant"

    @pytest.mark.asyncio
    async def test_extract_trajectory(self):
        """Test extracting trajectory from recorder."""
        adapter = OpenAIAgentsAdapter()

        recorder = adapter.create_recorder(
            task_description="Test task",
            assistant_id="test-assistant",
        )

        # Add some data
        recorder.record_message("user", "Hello")

        trajectory = adapter.extract_trajectory(recorder)

        assert trajectory.agent_id == "test-assistant"
        assert len(trajectory.steps) == 1


@pytest.mark.openai
class TestWrapFunctionCalls:
    """Test function call wrapping."""

    @pytest.fixture(autouse=True)
    def check_openai(self):
        """Skip tests if openai is not installed."""
        try:
            import openai  # noqa: F401
        except ImportError:
            pytest.skip("openai not installed")

    @pytest.mark.asyncio
    async def test_wrap_function_records_result(self):
        """Test that wrapped function records result."""
        recorder = OpenAIAgentsTrajectoryRecorder(
            task_description="Test",
            assistant_id="test-assistant",
        )

        # Define test function
        async def test_function(x: int, y: int) -> int:
            return x + y

        # Wrap function
        wrapped = wrap_function_calls(recorder, {"test": test_function})

        # Call wrapped function
        result = await wrapped["test"](x=1, y=2, tool_call_id="call-123")

        assert result == 3
        assert len(recorder.trajectory.steps) == 1
        step = recorder.trajectory.steps[0]

        assert step.action_type == "tool_use"
        assert step.action_content == "test"
        assert step.observation_type == "result"

    @pytest.mark.asyncio
    async def test_wrap_function_records_error(self):
        """Test that wrapped function records errors."""
        recorder = OpenAIAgentsTrajectoryRecorder(
            task_description="Test",
            assistant_id="test-assistant",
        )

        # Define failing function
        async def failing_function() -> None:
            raise ValueError("Test error")

        # Wrap function
        wrapped = wrap_function_calls(recorder, {"failing": failing_function})

        # Call wrapped function
        result = await wrapped["failing"](tool_call_id="call-123")

        assert "Test error" in str(result)
        assert len(recorder.trajectory.steps) == 1
        step = recorder.trajectory.steps[0]

        assert step.observation_type == "error"
        assert step.status == StepStatus.FAILED

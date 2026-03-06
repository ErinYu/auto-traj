"""Tests for AutoGen agent adapter."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from auto_traj.agents.adapters.autogen_adapter import (
    AutoGenTrajectoryRecorder,
    AutoGenAdapter,
    record_autogen_conversation,
)
from auto_traj.trajectory.schemas.atif_v16 import StepStatus


class TestAutoGenTrajectoryRecorder:
    """Test AutoGen trajectory recorder (without autogen installed)."""

    def test_initialization_without_autogen_raises_error(self):
        """Test that initialization fails without AutoGen installed."""
        with pytest.raises(ImportError, match="autogen is required"):
            AutoGenTrajectoryRecorder(
                task_description="Test task",
                agent_id="test-agent",
            )


class TestAutoGenAdapter:
    """Test AutoGen adapter."""

    def test_initialization(self):
        """Test adapter initialization."""
        adapter = AutoGenAdapter()

        assert adapter._recorders == {}

    def test_create_recorder_without_autogen_raises_error(self):
        """Test that creating recorder fails without AutoGen installed."""
        adapter = AutoGenAdapter()

        with pytest.raises(ImportError, match="autogen is required"):
            adapter.create_recorder(
                task_description="Test task",
                agent_id="test-agent",
            )

    def test_wrap_agents_without_autogen_raises_error(self):
        """Test that wrapping agents fails without AutoGen installed."""
        adapter = AutoGenAdapter()

        mock_agents = [MagicMock(), MagicMock()]

        with pytest.raises(ImportError, match="autogen is required"):
            adapter.wrap_agents(
                mock_agents,
                task_description="Test task",
                agent_id="test-agent",
            )


class TestRecordAutoGenConversation:
    """Test convenience function for recording AutoGen conversations."""

    def test_without_autogen_raises_error(self):
        """Test that function fails without AutoGen installed."""
        mock_assistant = MagicMock()
        mock_user_proxy = MagicMock()

        with pytest.raises(ImportError, match="autogen is required"):
            record_autogen_conversation(
                mock_assistant,
                mock_user_proxy,
                "Test task",
            )


@pytest.mark.autogen
class TestAutoGenTrajectoryRecorderWithAutoGen:
    """Test AutoGen trajectory recorder (requires autogen)."""

    @pytest.fixture(autouse=True)
    def check_autogen(self):
        """Skip tests if autogen is not installed."""
        try:
            import autogen  # noqa: F401
        except ImportError:
            pytest.skip("autogen not installed")

    @pytest.mark.asyncio
    async def test_initialization_with_autogen(self):
        """Test recorder initialization with AutoGen installed."""
        recorder = AutoGenTrajectoryRecorder(
            task_description="Solve math problem",
            agent_id="autogen-math-agent",
        )

        assert recorder.task_description == "Solve math problem"
        assert recorder.agent_id == "autogen-math-agent"
        assert recorder.trajectory.agent_framework == "autogen"
        assert len(recorder.trajectory.steps) == 0

    @pytest.mark.asyncio
    async def test_wrap_agent_preserves_behavior(self):
        """Test that wrapping agent preserves original behavior."""
        from autogen import ConversableAgent

        recorder = AutoGenTrajectoryRecorder(
            task_description="Test",
            agent_id="test-agent",
        )

        # Create mock agent
        agent = ConversableAgent(
            name="test_agent",
            llm_config=False,
        )

        # Wrap agent
        wrapped = recorder.wrap_agent(agent)

        # Agent should still have same name
        assert wrapped.name == "test_agent"

        # Recorder should be stored on agent
        assert hasattr(wrapped, "_trajectory_recorder")
        assert wrapped._trajectory_recorder is recorder

    @pytest.mark.asyncio
    async def test_extract_message_content_from_dict(self):
        """Test extracting message content from dict."""
        recorder = AutoGenTrajectoryRecorder(
            task_description="Test",
            agent_id="test-agent",
        )

        message = {"content": "Hello, world!", "role": "user"}
        content = recorder._extract_message_content(message)

        assert content == "Hello, world!"

    @pytest.mark.asyncio
    async def test_extract_message_content_from_string(self):
        """Test extracting message content from string."""
        recorder = AutoGenTrajectoryRecorder(
            task_description="Test",
            agent_id="test-agent",
        )

        content = recorder._extract_message_content("Plain text message")

        assert content == "Plain text message"

    @pytest.mark.asyncio
    async def test_is_function_call(self):
        """Test function call detection."""
        recorder = AutoGenTrajectoryRecorder(
            task_description="Test",
            agent_id="test-agent",
        )

        # Function call message
        func_message = {"function_call": {"name": "calculator"}}
        assert recorder._is_function_call(func_message) is True

        # Tool calls message
        tool_message = {"tool_calls": [{"function": {"name": "search"}}]}
        assert recorder._is_function_call(tool_message) is True

        # Regular message
        regular_message = {"content": "Hello"}
        assert recorder._is_function_call(regular_message) is False

    @pytest.mark.asyncio
    async def test_extract_function_call(self):
        """Test function call extraction."""
        recorder = AutoGenTrajectoryRecorder(
            task_description="Test",
            agent_id="test-agent",
        )

        # OpenAI function call format
        message = {
            "function_call": {
                "name": "calculator",
                "arguments": '{"x": 1, "y": 2}',
            }
        }

        func_call = recorder._extract_function_call(message)

        assert func_call["name"] == "calculator"
        assert func_call["arguments"] == '{"x": 1, "y": 2}'

    @pytest.mark.asyncio
    async def test_record_function_result(self):
        """Test recording function execution result."""
        recorder = AutoGenTrajectoryRecorder(
            task_description="Test",
            agent_id="test-agent",
        )

        recorder.record_function_result(
            agent_name="assistant",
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
        """Test recording failed function execution."""
        recorder = AutoGenTrajectoryRecorder(
            task_description="Test",
            agent_id="test-agent",
        )

        recorder.record_function_result(
            agent_name="assistant",
            function_name="calculator",
            result="Division by zero",
            success=False,
        )

        assert len(recorder.trajectory.steps) == 1
        step = recorder.trajectory.steps[0]

        assert step.observation_type == "error"
        assert step.status == StepStatus.FAILED

    @pytest.mark.asyncio
    async def test_finalize_returns_trajectory(self):
        """Test finalizing returns complete trajectory."""
        recorder = AutoGenTrajectoryRecorder(
            task_description="Test task",
            agent_id="test-agent",
        )

        # Add some steps
        recorder.record_function_result(
            agent_name="assistant",
            function_name="test",
            result="ok",
        )

        trajectory = recorder.finalize()

        assert trajectory.agent_id == "test-agent"
        assert trajectory.agent_framework == "autogen"
        assert trajectory.task_description == "Test task"
        assert trajectory.status == StepStatus.COMPLETED


@pytest.mark.autogen
class TestAutoGenAdapterWithAutoGen:
    """Test AutoGen adapter with autogen installed."""

    @pytest.fixture(autouse=True)
    def check_autogen(self):
        """Skip tests if autogen is not installed."""
        try:
            import autogen  # noqa: F401
        except ImportError:
            pytest.skip("autogen not installed")

    @pytest.mark.asyncio
    async def test_create_recorder(self):
        """Test creating a recorder."""
        adapter = AutoGenAdapter()

        recorder = adapter.create_recorder(
            task_description="Test task",
            agent_id="test-agent",
        )

        assert recorder.task_description == "Test task"
        assert recorder.agent_id == "test-agent"

        # Recorder should be tracked
        assert len(adapter._recorders) == 1

    @pytest.mark.asyncio
    async def test_wrap_agents(self):
        """Test wrapping multiple agents."""
        from autogen import ConversableAgent

        adapter = AutoGenAdapter()

        agent1 = ConversableAgent(name="agent1", llm_config=False)
        agent2 = ConversableAgent(name="agent2", llm_config=False)

        wrapped_agents, recorder = adapter.wrap_agents(
            [agent1, agent2],
            task_description="Test task",
            agent_id="test-agent",
        )

        assert len(wrapped_agents) == 2
        assert wrapped_agents[0].name == "agent1"
        assert wrapped_agents[1].name == "agent2"

    @pytest.mark.asyncio
    async def test_extract_trajectory(self):
        """Test extracting trajectory from recorder."""
        adapter = AutoGenAdapter()

        recorder = adapter.create_recorder(
            task_description="Test task",
            agent_id="test-agent",
        )

        # Add some data
        recorder.record_function_result(
            agent_name="assistant",
            function_name="test",
            result="ok",
        )

        trajectory = adapter.extract_trajectory(recorder)

        assert trajectory.agent_id == "test-agent"
        assert len(trajectory.steps) == 1

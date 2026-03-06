"""Tests for LangChain Agent Adapter."""

import pytest
from unittest.mock import MagicMock


class TestModuleStructure:
    """Test that the adapter module structure exists (works without langchain)."""

    def test_adapter_class_exists(self):
        """Test that LangChainAdapter class is defined."""
        from auto_traj.agents.adapters.langchain_adapter import LangChainAdapter

        assert LangChainAdapter is not None
        assert hasattr(LangChainAdapter, "wrap_agent")
        assert hasattr(LangChainAdapter, "extract_trajectory")

    def test_handler_class_exists(self):
        """Test that TrajectoryCallbackHandler class is defined."""
        from auto_traj.agents.adapters.langchain_adapter import (
            TrajectoryCallbackHandler
        )

        assert TrajectoryCallbackHandler is not None

    def test_adapter_requires_langchain_message(self):
        """Test that helpful error message is shown when langchain is missing."""
        from auto_traj.agents.adapters.langchain_adapter import (
            TrajectoryCallbackHandler
        )

        # Check if langchain is installed
        try:
            import langchain  # noqa: F401
            has_langchain = True
        except ImportError:
            has_langchain = False

        if not has_langchain:
            with pytest.raises(ImportError, match="langchain is required"):
                TrajectoryCallbackHandler(task_description="Test")


@pytest.mark.langchain
class TestTrajectoryCallbackHandler:
    """Test trajectory callback handler for LangChain agents (requires langchain)."""

    @pytest.fixture(autouse=True)
    def check_langchain(self):
        """Skip tests if langchain is not installed."""
        try:
            import langchain  # noqa: F401
        except ImportError:
            pytest.skip("langchain not installed")

    def test_initialization_creates_trajectory(self):
        """Test handler initialization creates ATIF trajectory."""
        from auto_traj.agents.adapters.langchain_adapter import (
            TrajectoryCallbackHandler
        )
        from auto_traj.trajectory.schemas.atif_v16 import StepStatus

        handler = TrajectoryCallbackHandler(
            task_description="Solve math problems",
            agent_id="test-agent",
            environment_type="code-execution",
        )

        assert handler.trajectory.trajectory_id.startswith("traj-")
        assert handler.trajectory.agent_id == "test-agent"
        assert handler.trajectory.agent_framework == "langchain"
        assert handler.trajectory.task_description == "Solve math problems"
        assert handler.trajectory.environment_type == "code-execution"
        assert handler.trajectory.status == StepStatus.PENDING

    def test_on_llm_start_records_thought(self):
        """Test LLM start event is recorded as thought."""
        from auto_traj.agents.adapters.langchain_adapter import (
            TrajectoryCallbackHandler
        )

        handler = TrajectoryCallbackHandler(task_description="Test task")

        prompts = ["What is 2+2?"]
        handler.on_llm_start(prompts=prompts)

        assert len(handler.trajectory.steps) == 1
        step = handler.trajectory.steps[0]
        assert step.action_type == "thought"
        assert step.action_content == "What is 2+2?"
        assert step.observation_type == "intermediate"
        assert step.observation_content == "LLM processing"

    def test_finalize_sets_end_time(self):
        """Test finalizing trajectory sets end time and status."""
        from auto_traj.agents.adapters.langchain_adapter import (
            TrajectoryCallbackHandler
        )
        from auto_traj.trajectory.schemas.atif_v16 import StepStatus

        handler = TrajectoryCallbackHandler(task_description="Test task")

        assert handler.trajectory.end_time is None

        trajectory = handler.finalize()

        assert trajectory.end_time is not None
        assert trajectory.status == StepStatus.COMPLETED

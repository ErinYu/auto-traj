"""Tests for CrewAI agent adapter."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from auto_traj.agents.adapters.crewai_adapter import (
    CrewAITrajectoryRecorder,
    CrewAIAdapter,
    record_crew_execution,
)
from auto_traj.trajectory.schemas.atif_v16 import StepStatus


class TestCrewAITrajectoryRecorder:
    """Test CrewAI trajectory recorder (without crewai installed)."""

    def test_initialization_without_crewai_raises_error(self):
        """Test that initialization fails without CrewAI installed."""
        with pytest.raises(ImportError, match="crewai is required"):
            CrewAITrajectoryRecorder(
                task_description="Test task",
                crew_id="test-crew",
            )


class TestCrewAIAdapter:
    """Test CrewAI adapter."""

    def test_initialization(self):
        """Test adapter initialization."""
        adapter = CrewAIAdapter()

        assert adapter._recorders == {}

    def test_create_recorder_without_crewai_raises_error(self):
        """Test that creating recorder fails without CrewAI installed."""
        adapter = CrewAIAdapter()

        with pytest.raises(ImportError, match="crewai is required"):
            adapter.create_recorder(
                task_description="Test task",
                crew_id="test-crew",
            )

    def test_wrap_crew_without_crewai_raises_error(self):
        """Test that wrapping crew fails without CrewAI installed."""
        adapter = CrewAIAdapter()

        mock_crew = MagicMock()

        with pytest.raises(ImportError, match="crewai is required"):
            adapter.wrap_crew(
                mock_crew,
                task_description="Test task",
                crew_id="test-crew",
            )


class TestRecordCrewExecution:
    """Test convenience function for recording CrewAI execution."""

    def test_without_crewai_raises_error(self):
        """Test that function fails without CrewAI installed."""
        mock_crew = MagicMock()

        with pytest.raises(ImportError, match="crewai is required"):
            record_crew_execution(
                mock_crew,
                "Test task",
            )


@pytest.mark.crewai
class TestCrewAITrajectoryRecorderWithCrewAI:
    """Test CrewAI trajectory recorder (requires crewai)."""

    @pytest.fixture(autouse=True)
    def check_crewai(self):
        """Skip tests if crewai is not installed."""
        try:
            import crewai  # noqa: F401
        except ImportError:
            pytest.skip("crewai not installed")

    @pytest.mark.asyncio
    async def test_initialization_with_crewai(self):
        """Test recorder initialization with CrewAI installed."""
        recorder = CrewAITrajectoryRecorder(
            task_description="Complete research",
            crew_id="research-crew",
        )

        assert recorder.task_description == "Complete research"
        assert recorder.crew_id == "research-crew"
        assert recorder.trajectory.agent_framework == "crewai"
        assert len(recorder.trajectory.steps) == 0

    @pytest.mark.asyncio
    async def test_wrap_crew(self):
        """Test wrapping crew preserves behavior."""
        from crewai import Crew, Agent

        recorder = CrewAITrajectoryRecorder(
            task_description="Test",
            crew_id="test-crew",
        )

        # Create mock crew
        agent = Agent(role="test", goal="test", backstory="test")
        crew = Crew(agents=[agent], tasks=[])

        # Wrap crew
        wrapped = recorder.wrap_crew(crew)

        # Recorder should be stored on crew
        assert hasattr(wrapped, "_trajectory_recorder")
        assert wrapped._trajectory_recorder is recorder

    @pytest.mark.asyncio
    async def test_record_agent_action(self):
        """Test recording agent action."""
        recorder = CrewAITrajectoryRecorder(
            task_description="Test",
            crew_id="test-crew",
        )

        recorder.record_agent_action(
            agent_name="researcher",
            action="Searching for information",
        )

        assert len(recorder.trajectory.steps) == 1
        step = recorder.trajectory.steps[0]

        assert step.action_type == "thought"
        assert "[researcher]" in step.action_content
        assert "Searching for information" in step.action_content

    @pytest.mark.asyncio
    async def test_record_tool_use(self):
        """Test recording tool usage."""
        recorder = CrewAITrajectoryRecorder(
            task_description="Test",
            crew_id="test-crew",
        )

        recorder.record_tool_use(
            agent_name="researcher",
            tool_name="search_engine",
            tool_input={"query": "AI research"},
        )

        assert len(recorder.trajectory.steps) == 1
        step = recorder.trajectory.steps[0]

        assert step.action_type == "tool_use"
        assert "researcher" in step.action_content
        assert "search_engine" in step.action_content
        assert step.action_parameters == {"query": "AI research"}

    @pytest.mark.asyncio
    async def test_record_task_result_success(self):
        """Test recording successful task result."""
        recorder = CrewAITrajectoryRecorder(
            task_description="Test",
            crew_id="test-crew",
        )

        recorder.record_task_result(
            task_id="task-123",
            result="Research completed successfully",
            success=True,
        )

        assert len(recorder.trajectory.steps) == 1
        step = recorder.trajectory.steps[0]

        assert step.action_type == "thought"
        assert step.observation_type == "result"
        assert step.status == StepStatus.COMPLETED
        assert "Research completed successfully" in step.observation_content

    @pytest.mark.asyncio
    async def test_record_task_result_failure(self):
        """Test recording failed task result."""
        recorder = CrewAITrajectoryRecorder(
            task_description="Test",
            crew_id="test-crew",
        )

        recorder.record_task_result(
            task_id="task-123",
            result="Failed to complete research",
            success=False,
        )

        assert len(recorder.trajectory.steps) == 1
        step = recorder.trajectory.steps[0]

        assert step.observation_type == "error"
        assert step.status == StepStatus.FAILED

    @pytest.mark.asyncio
    async def test_record_delegation(self):
        """Test recording task delegation."""
        recorder = CrewAITrajectoryRecorder(
            task_description="Test",
            crew_id="test-crew",
        )

        recorder.record_delegation(
            from_agent="researcher",
            to_agent="writer",
            task_description="Write summary",
        )

        assert len(recorder.trajectory.steps) == 1
        step = recorder.trajectory.steps[0]

        assert step.action_type == "thought"
        assert "Delegation" in step.action_content
        assert step.action_parameters["from_agent"] == "researcher"
        assert step.action_parameters["to_agent"] == "writer"

    @pytest.mark.asyncio
    async def test_finalize_returns_trajectory(self):
        """Test finalizing returns complete trajectory."""
        recorder = CrewAITrajectoryRecorder(
            task_description="Test task",
            crew_id="test-crew",
        )

        # Add some steps
        recorder.record_agent_action("agent1", "Test action")

        trajectory = recorder.finalize()

        assert trajectory.agent_id == "test-crew"
        assert trajectory.agent_framework == "crewai"
        assert trajectory.task_description == "Test task"
        assert trajectory.status == StepStatus.COMPLETED


@pytest.mark.crewai
class TestCrewAIAdapterWithCrewAI:
    """Test CrewAI adapter with crewai installed."""

    @pytest.fixture(autouse=True)
    def check_crewai(self):
        """Skip tests if crewai is not installed."""
        try:
            import crewai  # noqa: F401
        except ImportError:
            pytest.skip("crewai not installed")

    @pytest.mark.asyncio
    async def test_create_recorder(self):
        """Test creating a recorder."""
        adapter = CrewAIAdapter()

        recorder = adapter.create_recorder(
            task_description="Test task",
            crew_id="test-crew",
        )

        assert recorder.task_description == "Test task"
        assert recorder.crew_id == "test-crew"

        # Recorder should be tracked
        assert len(adapter._recorders) == 1

    @pytest.mark.asyncio
    async def test_wrap_crew(self):
        """Test wrapping crew."""
        from crewai import Crew, Agent

        adapter = CrewAIAdapter()

        agent = Agent(role="test", goal="test", backstory="test")
        crew = Crew(agents=[agent], tasks=[])

        wrapped_crew, recorder = adapter.wrap_crew(
            crew,
            task_description="Test task",
            crew_id="test-crew",
        )

        assert wrapped_crew is not None
        assert recorder.crew_id == "test-crew"

    @pytest.mark.asyncio
    async def test_extract_trajectory(self):
        """Test extracting trajectory from recorder."""
        adapter = CrewAIAdapter()

        recorder = adapter.create_recorder(
            task_description="Test task",
            crew_id="test-crew",
        )

        # Add some data
        recorder.record_agent_action("agent1", "Test action")

        trajectory = adapter.extract_trajectory(recorder)

        assert trajectory.agent_id == "test-crew"
        assert len(trajectory.steps) == 1

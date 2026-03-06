"""Unit tests for trajectory components."""

import pytest
from datetime import datetime

from auto_traj.trajectory.schemas.atif_v16 import (
    ATIFTrajectory,
    TrajectoryStep,
    StepStatus,
    validate_atif_schema,
)


class TestATIFTrajectory:
    """Test ATIF v1.6 trajectory schema."""

    def test_create_trajectory(self):
        """Test creating a basic trajectory."""
        trajectory = ATIFTrajectory(
            trajectory_id="test-traj-1",
            agent_id="test-agent",
            agent_framework="langchain",
            task_description="Test task",
            environment_type="code-execution",
            start_time=datetime.utcnow(),
        )
        assert trajectory.trajectory_id == "test-traj-1"
        assert trajectory.status == StepStatus.PENDING
        assert len(trajectory.steps) == 0

    def test_add_step_increments_step_id(self):
        """Test that add_step auto-assigns sequential step IDs."""
        trajectory = ATIFTrajectory(
            trajectory_id="test-traj-2",
            agent_id="test-agent",
            agent_framework="langchain",
            task_description="Test task",
            environment_type="code-execution",
            start_time=datetime.utcnow(),
        )

        step1 = TrajectoryStep(
            step_id=1,
            timestamp=datetime.utcnow(),
            status=StepStatus.IN_PROGRESS,
            action_type="thought",
            action_content="Thinking...",
            observation_type="intermediate",
            observation_content="Processing",
        )

        trajectory.add_step(step1)
        assert trajectory.steps[0].step_id == 1

        step2 = TrajectoryStep(
            step_id=2,
            timestamp=datetime.utcnow(),
            status=StepStatus.COMPLETED,
            action_type="tool_use",
            action_content="tool_name",
            observation_type="result",
            observation_content="Success",
        )

        trajectory.add_step(step2)
        assert trajectory.steps[1].step_id == 2

    def test_step_sequence_validation(self):
        """Test that non-sequential step IDs fail validation."""
        with pytest.raises(ValueError, match="Step 2 has step_id 5"):
            ATIFTrajectory(
                trajectory_id="test-traj-3",
                agent_id="test-agent",
                agent_framework="langchain",
                task_description="Test task",
                environment_type="code-execution",
                start_time=datetime.utcnow(),
                steps=[
                    TrajectoryStep(
                        step_id=1,
                        timestamp=datetime.utcnow(),
                        status=StepStatus.IN_PROGRESS,
                        action_type="thought",
                        action_content="First",
                        observation_type="intermediate",
                        observation_content="",
                    ),
                    TrajectoryStep(
                        step_id=5,  # Wrong! Should be 2
                        timestamp=datetime.utcnow(),
                        status=StepStatus.COMPLETED,
                        action_type="thought",
                        action_content="Second",
                        observation_type="result",
                        observation_content="",
                    ),
                ],
            )

    def test_aggregate_metrics(self):
        """Test that metrics are aggregated correctly."""
        trajectory = ATIFTrajectory(
            trajectory_id="test-traj-4",
            agent_id="test-agent",
            agent_framework="langchain",
            task_description="Test task",
            environment_type="code-execution",
            start_time=datetime.utcnow(),
        )

        step = TrajectoryStep(
            step_id=1,
            timestamp=datetime.utcnow(),
            status=StepStatus.COMPLETED,
            action_type="thought",
            action_content="Test",
            observation_type="result",
            observation_content="Result",
            token_count=100,
            cost_usd=0.01,
            duration_ms=500,
        )

        trajectory.add_step(step)

        assert trajectory.total_tokens == 100
        assert trajectory.total_cost_usd == 0.01
        assert trajectory.total_duration_ms == 500


class TestSchemaValidation:
    """Test ATIF schema validation."""

    def test_validate_valid_trajectory(self):
        """Test validation of valid trajectory."""
        trajectory = ATIFTrajectory(
            trajectory_id="test-traj-5",
            agent_id="test-agent",
            agent_framework="langchain",
            task_description="Test",
            environment_type="code-execution",
            start_time=datetime.utcnow(),
        )

        result = validate_atif_schema(trajectory)
        assert result["valid"] is True
        assert len(result["errors"]) == 0

    def test_validate_invalid_trajectory(self):
        """Test validation of invalid trajectory."""
        # Create invalid trajectory (will fail Pydantic validation)
        class FakeTrajectory:
            def __init__(self):
                self.trajectory_id = "test"
                # Missing required fields

        fake = FakeTrajectory()
        result = validate_atif_schema(fake)  # type: ignore
        assert result["valid"] is False
        assert len(result["errors"]) > 0

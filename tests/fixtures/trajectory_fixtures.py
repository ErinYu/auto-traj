"""Fixtures for testing."""

import pytest
from datetime import datetime

from auto_traj.trajectory.schemas.atif_v16 import (
    ATIFTrajectory,
    TrajectoryStep,
    StepStatus,
)


@pytest.fixture
def sample_trajectory():
    """Create a sample trajectory for testing."""
    trajectory = ATIFTrajectory(
        trajectory_id="test-traj-sample",
        agent_id="test-agent",
        agent_framework="langchain",
        task_description="Solve a simple math problem",
        environment_type="code-execution",
        start_time=datetime.utcnow(),
    )

    # Add some steps
    trajectory.add_step(
        TrajectoryStep(
            step_id=1,
            timestamp=datetime.utcnow(),
            status=StepStatus.IN_PROGRESS,
            action_type="thought",
            action_content="I need to calculate 2 + 2",
            observation_type="intermediate",
            observation_content="Thinking",
        )
    )

    trajectory.add_step(
        TrajectoryStep(
            step_id=2,
            timestamp=datetime.utcnow(),
            status=StepStatus.COMPLETED,
            action_type="code_execution",
            action_content="print(2 + 2)",
            observation_type="result",
            observation_content="4",
        )
    )

    return trajectory


@pytest.fixture
def sandbox_config():
    """Create a test sandbox configuration."""
    from auto_traj.sandbox.base_sandbox import SandboxConfig

    return SandboxConfig(
        memory_limit_mb=256,
        cpu_limit=0.5,
        timeout_seconds=30,
        read_only_fs=False,
        network_isolated=False,
    )

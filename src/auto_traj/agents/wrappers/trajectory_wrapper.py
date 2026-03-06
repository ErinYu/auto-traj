"""
Trajectory recording wrapper for agent-agnostic integration.

Can be used with any agent framework by calling methods directly.
Provides primitives for manual trajectory construction.
"""

from typing import Any, Dict, Optional, Union
from datetime import datetime

from ...trajectory.schemas.atif_v16 import (
    ATIFTrajectory,
    TrajectoryStep,
    StepStatus,
)


class TrajectoryRecorder:
    """
    Manual trajectory recorder for framework-agnostic integration.

    Usage:
        recorder = TrajectoryRecorder(
            task_description="Solve X",
            agent_id="custom-agent",
            agent_framework="custom",
        )

        # Record each step
        recorder.record_thought("I need to use tool Y")
        recorder.record_tool_use("tool_y", {"param": "value"})
        recorder.record_observation("Tool result", "success")

        # Get final trajectory
        trajectory = recorder.finalize()
    """

    def __init__(
        self,
        task_description: str,
        agent_id: str = "custom-agent",
        agent_framework: str = "custom",
        environment_type: str = "code-execution",
    ):
        self.trajectory = ATIFTrajectory(
            trajectory_id=self._generate_id(),
            agent_id=agent_id,
            agent_framework=agent_framework,  # type: ignore
            task_description=task_description,
            environment_type=environment_type,
            start_time=datetime.utcnow(),
        )

    def record_thought(self, thought: str) -> None:
        """Record agent thought/reasoning."""
        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.IN_PROGRESS,
                action_type="thought",
                action_content=thought,
                observation_type="intermediate",
                observation_content="Agent reasoning",
            )
        )

    def record_tool_use(
        self,
        tool_name: str,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Record tool use action."""
        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.IN_PROGRESS,
                action_type="tool_use",
                action_content=tool_name,
                action_parameters=parameters or {},
                observation_type="intermediate",
                observation_content="Tool execution",
            )
        )

    def record_observation(
        self,
        content: str,
        obs_type: str = "result",
    ) -> None:
        """Record environment observation."""
        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.COMPLETED,
                action_type="tool_use",  # Associate with last tool
                action_content="",
                observation_type=obs_type,  # type: ignore
                observation_content=content,
            )
        )

    def record_error(self, error: Union[Exception, str]) -> None:
        """Record error."""
        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.FAILED,
                action_type="thought",
                action_content="",
                observation_type="error",
                observation_content=str(error),
            )
        )

    def finalize(self, status: StepStatus = StepStatus.COMPLETED) -> ATIFTrajectory:
        """Finalize and return trajectory."""
        self.trajectory.finalize(status)
        return self.trajectory

    def _generate_id(self) -> str:
        """Generate unique trajectory ID."""
        import uuid
        return f"traj-{uuid.uuid4().hex[:16]}"

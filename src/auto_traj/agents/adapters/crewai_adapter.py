"""
CrewAI Agent Adapter for transparent trajectory recording.

Research insights from deepened plan:
- CrewAI uses crews with agents and tasks
- Sequential execution process with delegation
- Need to capture task execution and agent handoffs
- Track task dependencies and results
- Compatible with CrewAI 0.1+ architecture
"""

from typing import Any, Dict, List, Optional, TYPE_CHECKING, Union
from datetime import datetime

from ...trajectory.schemas.atif_v16 import (
    ATIFTrajectory,
    TrajectoryStep,
    StepStatus,
)


def _import_crewai():
    """Lazy import crewai to allow testing without it installed."""
    try:
        from crewai import Agent, Task, Crew, Process
        return Agent, Task, Crew, Process, None
    except ImportError:
        return None, None, None, None, "crewai not installed"


# Try to import crewai
_Agent, _Task, _Crew, _Process, _import_error = _import_crewai()


# Stub base classes for type checking when crewai is not available
if _Agent is None:
    class _StubAgent:
        """Stub class when crewai is not available."""
        pass

    class _StubTask:
        """Stub class when crewai is not available."""
        pass

    class _StubCrew:
        """Stub class when crewai is not available."""
        pass

    _Agent = _StubAgent  # type: ignore
    _Task = _StubTask  # type: ignore
    _Crew = _StubCrew  # type: ignore


# For type checking
if TYPE_CHECKING:
    from crewai import Agent, Task, Crew, Process


class CrewAITrajectoryRecorder:
    """
    Trajectory recorder for CrewAI crew execution.

    CrewAI executes tasks sequentially through a crew of agents.
    We capture:
    - Task assignments to agents
    - Agent reasoning and actions
    - Task results and outputs
    - Delegation between agents

    Usage:
        recorder = CrewAITrajectoryRecorder(
            task_description="Complete research",
            crew_id="research-crew",
        )

        # Wrap crew
        wrapped_crew = recorder.wrap_crew(crew)

        # Execute crew
        result = wrapped_crew.kickoff()

        trajectory = recorder.finalize()
    """

    def __init__(
        self,
        task_description: str,
        crew_id: str = "crewai-crew",
        environment_type: str = "code-execution",
        parent_trajectory_id: Optional[str] = None,
    ):
        if _import_error:
            raise ImportError(
                f"crewai is required for CrewAITrajectoryRecorder. "
                f"Install it with: pip install 'crewai>=0.1.0'"
            )

        self.task_description = task_description
        self.crew_id = crew_id
        self.environment_type = environment_type
        self.parent_trajectory_id = parent_trajectory_id

        self.trajectory = ATIFTrajectory(
            trajectory_id=self._generate_id(),
            agent_id=crew_id,
            agent_framework="crewai",
            task_description=task_description,
            environment_type=environment_type,
            parent_trajectory_id=parent_trajectory_id,
            start_time=datetime.utcnow(),
        )

        # Track task execution
        self._task_results: Dict[str, Any] = {}
        self._agent_assignments: Dict[str, str] = {}  # task_id -> agent_name

    def _generate_id(self) -> str:
        """Generate unique trajectory ID."""
        import uuid
        return f"crewai-traj-{uuid.uuid4().hex[:16]}"

    def wrap_crew(self, crew: Any) -> Any:
        """
        Wrap CrewAI crew to intercept task execution.

        Preserves original crew behavior while recording trajectory.
        """
        # Store original crew reference
        crew._trajectory_recorder = self  # type: ignore

        # Get tasks from crew
        tasks = getattr(crew, "tasks", [])

        # Record initial task assignments
        for task in tasks:
            task_id = str(id(task))
            task_description = getattr(task, "description", "")
            agent = getattr(task, "agent", None)

            if agent:
                agent_name = getattr(agent, "role", str(agent))
                self._agent_assignments[task_id] = agent_name

                self._record_task_assignment(
                    task_id=task_id,
                    task_description=task_description,
                    agent_name=agent_name,
                )

        return crew

    def _record_task_assignment(
        self,
        task_id: str,
        task_description: str,
        agent_name: str,
    ) -> None:
        """Record task assignment to agent."""
        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.IN_PROGRESS,
                action_type="thought",
                action_content=f"Task assigned to {agent_name}",
                action_parameters={
                    "task_id": task_id,
                    "task_description": task_description,
                    "agent": agent_name,
                },
                observation_type="intermediate",
                observation_content="Task assignment",
            )
        )

    def record_agent_action(
        self,
        agent_name: str,
        action: str,
        action_type: str = "thought",
    ) -> None:
        """
        Record agent action during task execution.

        Call this during agent execution to record reasoning/actions.
        """
        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.IN_PROGRESS,
                action_type=action_type,
                action_content=f"[{agent_name}] {action}",
                observation_type="intermediate",
                observation_content="Agent action",
            )
        )

    def record_tool_use(
        self,
        agent_name: str,
        tool_name: str,
        tool_input: Dict[str, Any],
    ) -> None:
        """Record tool usage by agent."""
        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.IN_PROGRESS,
                action_type="tool_use",
                action_content=f"[{agent_name}] Using {tool_name}",
                action_parameters=tool_input,
                observation_type="intermediate",
                observation_content="Tool execution",
            )
        )

    def record_task_result(
        self,
        task_id: str,
        result: Any,
        success: bool = True,
    ) -> None:
        """Record task completion result."""
        self._task_results[task_id] = result

        agent_name = self._agent_assignments.get(task_id, "unknown")

        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.COMPLETED if success else StepStatus.FAILED,
                action_type="thought",
                action_content=f"[{agent_name}] Task completed",
                observation_type="result" if success else "error",
                observation_content=str(result),
            )
        )

    def record_delegation(
        self,
        from_agent: str,
        to_agent: str,
        task_description: str,
    ) -> None:
        """Record task delegation between agents."""
        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.IN_PROGRESS,
                action_type="thought",
                action_content=f"Delegation: {from_agent} -> {to_agent}",
                action_parameters={
                    "from_agent": from_agent,
                    "to_agent": to_agent,
                    "task": task_description,
                },
                observation_type="intermediate",
                observation_content="Task delegation",
            )
        )

    def finalize(self) -> ATIFTrajectory:
        """Finalize trajectory and return it."""
        self.trajectory.finalize()
        return self.trajectory


class CrewAIAdapter:
    """
    Adapter for integrating CrewAI crews with trajectory recording.

    Provides transparent recording without crew code modifications.
    """

    def __init__(self):
        self._recorders: Dict[str, CrewAITrajectoryRecorder] = {}

    def create_recorder(
        self,
        task_description: str,
        crew_id: str = "crewai-crew",
        environment_type: str = "code-execution",
        parent_trajectory_id: Optional[str] = None,
    ) -> CrewAITrajectoryRecorder:
        """
        Create a new trajectory recorder.

        Returns recorder that can be used to wrap crews.
        """
        recorder = CrewAITrajectoryRecorder(
            task_description=task_description,
            crew_id=crew_id,
            environment_type=environment_type,
            parent_trajectory_id=parent_trajectory_id,
        )

        recorder_id = f"{crew_id}-{id(recorder)}"
        self._recorders[recorder_id] = recorder

        return recorder

    def wrap_crew(
        self,
        crew: Any,
        task_description: str,
        crew_id: str = "crewai-crew",
    ) -> tuple[Any, CrewAITrajectoryRecorder]:
        """
        Wrap CrewAI crew with trajectory recording.

        Returns:
            Tuple of (wrapped_crew, recorder)
        """
        recorder = self.create_recorder(
            task_description=task_description,
            crew_id=crew_id,
        )

        wrapped_crew = recorder.wrap_crew(crew)

        return wrapped_crew, recorder

    def extract_trajectory(self, recorder: CrewAITrajectoryRecorder) -> ATIFTrajectory:
        """Extract recorded trajectory from recorder."""
        return recorder.finalize()


# Convenience functions for quick integration

def record_crew_execution(
    crew: Any,
    task_description: str,
    crew_id: str = "crewai-crew",
) -> tuple[Any, CrewAITrajectoryRecorder]:
    """
    Wrap CrewAI crew for trajectory recording.

    Usage:
        crew, recorder = record_crew_execution(
            my_crew,
            "Complete market research"
        )

        result = crew.kickoff()
        trajectory = recorder.finalize()

    Returns:
        Tuple of (wrapped_crew, recorder)
    """
    adapter = CrewAIAdapter()
    return adapter.wrap_crew(
        crew,
        task_description=task_description,
        crew_id=crew_id,
    )

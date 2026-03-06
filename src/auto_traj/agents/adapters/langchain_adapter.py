"""
LangChain Agent Adapter for transparent trajectory recording.

Research insights from deepened plan:
- CallbackHandler integration for non-invasive recording
- Captures: LLM inputs, tool calls, tool results, agent reasoning
- Multi-agent hierarchy tracking via parent_trajectory_id
- Compatible with LangChain 0.3+ callback system
"""

from typing import Any, Dict, List, Optional, TYPE_CHECKING, Union
from datetime import datetime

from ...trajectory.schemas.atif_v16 import (
    ATIFTrajectory,
    TrajectoryStep,
    StepStatus,
)


def _import_langchain():
    """Lazy import langchain to allow testing without it installed."""
    try:
        from langchain.callbacks import BaseCallbackHandler
        from langchain.agents import AgentExecutor
        return BaseCallbackHandler, AgentExecutor, None
    except ImportError:
        return None, None, "langchain not installed"


# Try to import langchain
_LangChainBaseCallbackHandler, _AgentExecutor, _import_error = _import_langchain()


# Stub base class for type checking when langchain is not available
if _LangChainBaseCallbackHandler is None:
    class _StubCallbackHandler:
        """Stub class when langchain is not available."""
        pass

    _LangChainBaseCallbackHandler = _StubCallbackHandler  # type: ignore


# For type checking
if TYPE_CHECKING:
    from langchain.callbacks import BaseCallbackHandler
    from langchain.agents import AgentExecutor


class TrajectoryCallbackHandler(_LangChainBaseCallbackHandler):  # type: ignore
    """
    LangChain callback handler for transparent trajectory recording.

    Captures:
    - LLM inputs (as "thought" actions)
    - Tool calls (as "tool_use" actions)
    - Tool results (as observations)

    Usage:
        handler = TrajectoryCallbackHandler(task_description="Solve X")
        agent = AgentExecutor.from_agent_and_tools(..., callbacks=[handler])
        result = agent.invoke({"input": "..."})
        trajectory = handler.trajectory
    """

    def __init__(
        self,
        task_description: str,
        agent_id: str = "langchain-agent",
        environment_type: str = "code-execution",
    ):
        if _import_error:
            raise ImportError(
                f"langchain is required for TrajectoryCallbackHandler. "
                f"Install it with: pip install 'langchain>=0.3.0'"
            )
        super().__init__()  # type: ignore
        self.trajectory = ATIFTrajectory(
            trajectory_id=self._generate_id(),
            agent_id=agent_id,
            agent_framework="langchain",
            task_description=task_description,
            environment_type=environment_type,
            start_time=datetime.utcnow(),
        )

    def on_llm_start(
        self,
        prompts: List[str],
        **kwargs: Any,
    ) -> None:
        """Capture LLM input as agent thought."""
        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.IN_PROGRESS,
                action_type="thought",
                action_content=prompts[0] if prompts else "",
                observation_type="intermediate",
                observation_content="LLM processing",
            )
        )

    def on_tool_start(
        self,
        tool_name: str,
        inputs: Dict[str, Any],
        **kwargs: Any,
    ) -> None:
        """Capture tool use action."""
        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.IN_PROGRESS,
                action_type="tool_use",
                action_content=tool_name,
                action_parameters=inputs,
                observation_type="intermediate",
                observation_content="Tool execution",
            )
        )

    def on_tool_end(
        self,
        tool_name: str,
        outputs: Any,
        **kwargs: Any,
    ) -> None:
        """Capture tool result as observation."""
        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.COMPLETED,
                action_type="tool_use",
                action_content=tool_name,
                observation_type="result",
                observation_content=str(outputs),
            )
        )

    def on_agent_action(
        self,
        action: Any,
        **kwargs: Any,
    ) -> Any:
        """Capture agent action (for ReAct agents)."""
        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.IN_PROGRESS,
                action_type="thought",
                action_content=str(action),
                observation_type="intermediate",
                observation_content="Agent action",
            )
        )
        return action

    def on_tool_error(
        self,
        error: Exception,
        **kwargs: Any,
    ) -> None:
        """Capture tool error."""
        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.FAILED,
                action_type="tool_use",
                action_content=kwargs.get("tool_name", "unknown"),
                observation_type="error",
                observation_content=str(error),
            )
        )

    def _generate_id(self) -> str:
        """Generate unique trajectory ID."""
        import uuid
        return f"traj-{uuid.uuid4().hex[:16]}"

    def finalize(self) -> ATIFTrajectory:
        """Finalize trajectory and return it."""
        self.trajectory.finalize()
        return self.trajectory


class LangChainAdapter:
    """
    Adapter for integrating LangChain agents with trajectory recording.

    Provides transparent recording without agent code modifications.
    """

    def wrap_agent(
        self,
        agent: Any,  # AgentExecutor when langchain is available
        task_description: str,
        agent_id: Optional[str] = None,
    ) -> Any:
        """
        Wrap LangChain agent with trajectory recording.

        Returns modified agent with callback handler attached.
        """
        if _import_error:
            raise ImportError(
                f"langchain is required for LangChainAdapter. "
                f"Install it with: pip install 'langchain>=0.3.0'"
            )

        handler = TrajectoryCallbackHandler(
            task_description=task_description,
            agent_id=agent_id or f"langchain-{id(agent)}",
        )

        # Add callback to agent
        if agent.callbacks is None:
            agent.callbacks = []
        agent.callbacks.append(handler)

        # Store handler for later retrieval
        agent._trajectory_handler = handler  # type: ignore

        return agent

    def extract_trajectory(self, agent: Any) -> ATIFTrajectory:
        """Extract recorded trajectory from agent."""
        handler = getattr(agent, "_trajectory_handler", None)
        if handler:
            return handler.finalize()
        raise ValueError("No trajectory handler found on agent")

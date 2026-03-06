"""
AutoGen Agent Adapter for transparent trajectory recording.

Research insights from deepened plan:
- AutoGen uses multi-agent conversations (not callbacks like LangChain)
- Agents send/receive messages asynchronously
- Need to intercept message flow for trajectory capture
- Track parent-child relationships for nested agent calls
- Compatible with AutoGen 0.2+ architecture
"""

from typing import Any, Dict, List, Optional, TYPE_CHECKING, Union
from datetime import datetime

from ...trajectory.schemas.atif_v16 import (
    ATIFTrajectory,
    TrajectoryStep,
    StepStatus,
)


def _import_autogen():
    """Lazy import autogen to allow testing without it installed."""
    try:
        from autogen import Agent, ConversableAgent, AssistantAgent
        return Agent, ConversableAgent, AssistantAgent, None
    except ImportError:
        return None, None, None, "autogen not installed"


# Try to import autogen
_Agent, _ConversableAgent, _AssistantAgent, _import_error = _import_autogen()


# Stub base class for type checking when autogen is not available
if _ConversableAgent is None:
    class _StubAgent:
        """Stub class when autogen is not available."""
        pass

    _ConversableAgent = _StubAgent  # type: ignore


# For type checking
if TYPE_CHECKING:
    from autogen import Agent, ConversableAgent, AssistantAgent


class AutoGenTrajectoryRecorder:
    """
    Trajectory recorder for AutoGen multi-agent conversations.

    AutoGen doesn't use callbacks like LangChain - instead, agents
    send messages to each other. We intercept this by wrapping the
    generate_reply method.

    Captures:
    - Agent messages (as "thought" actions)
    - Tool/function calls (as "tool_use" actions)
    - Multi-agent conversations (with parent-child tracking)
    - Final responses

    Usage:
        recorder = AutoGenTrajectoryRecorder(
            task_description="Solve X",
            agent_id="autogen-agent",
        )

        # Wrap agents
        assistant = recorder.wrap_agent(assistant_agent)
        user_proxy = recorder.wrap_agent(user_proxy_agent)

        # Run conversation
        result = assistant.initiate_chat(
            user_proxy,
            message="Solve X",
        )

        trajectory = recorder.finalize()
    """

    def __init__(
        self,
        task_description: str,
        agent_id: str = "autogen-agent",
        environment_type: str = "code-execution",
        parent_trajectory_id: Optional[str] = None,
    ):
        if _import_error:
            raise ImportError(
                f"autogen is required for AutoGenTrajectoryRecorder. "
                f"Install it with: pip install 'pyautogen>=0.2.0'"
            )

        self.task_description = task_description
        self.agent_id = agent_id
        self.environment_type = environment_type
        self.parent_trajectory_id = parent_trajectory_id

        self.trajectory = ATIFTrajectory(
            trajectory_id=self._generate_id(),
            agent_id=agent_id,
            agent_framework="autogen",
            task_description=task_description,
            environment_type=environment_type,
            parent_trajectory_id=parent_trajectory_id,
            start_time=datetime.utcnow(),
        )

        # Track agent hierarchy
        self._agent_hierarchy: Dict[str, str] = {}  # agent_name -> parent_agent
        self._original_generate_replies: Dict[str, Any] = {}

    def _generate_id(self) -> str:
        """Generate unique trajectory ID."""
        import uuid
        return f"autogen-traj-{uuid.uuid4().hex[:16]}"

    def wrap_agent(self, agent: Any) -> Any:
        """
        Wrap AutoGen agent to intercept message generation.

        Preserves original agent behavior while recording trajectory.
        """
        agent_name = getattr(agent, "name", str(id(agent)))

        # Store original generate_reply method
        original_method = getattr(agent, "generate_reply", None)
        if original_method:
            self._original_generate_replies[agent_name] = original_method

            # Define wrapper method
            async def wrapped_generate_reply(*args, **kwargs):
                # Record incoming message
                messages = kwargs.get("messages", [])
                if messages:
                    last_message = messages[-1] if messages else None
                    if last_message:
                        self._record_incoming_message(agent_name, last_message)

                # Call original method
                response = await original_method(*args, **kwargs)

                # Record outgoing response
                if response:
                    self._record_outgoing_message(agent_name, response)

                return response

            # Replace method
            agent.generate_reply = wrapped_generate_reply

        # Store reference to recorder
        agent._trajectory_recorder = self  # type: ignore

        return agent

    def _record_incoming_message(self, agent_name: str, message: Any) -> None:
        """Record incoming message to agent."""
        content = self._extract_message_content(message)

        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.IN_PROGRESS,
                action_type="thought",
                action_content=f"[{agent_name}] Received message",
                action_parameters={"from_agent": getattr(message, "name", "unknown")},
                observation_type="intermediate",
                observation_content=content,
            )
        )

    def _record_outgoing_message(self, agent_name: str, message: Any) -> None:
        """Record outgoing message from agent."""
        content = self._extract_message_content(message)

        # Check if message contains function/tool call
        if self._is_function_call(message):
            self._record_function_call(agent_name, message)
        else:
            # Regular response
            self.trajectory.add_step(
                TrajectoryStep(
                    timestamp=datetime.utcnow(),
                    status=StepStatus.COMPLETED,
                    action_type="thought",
                    action_content=f"[{agent_name}] Response",
                    observation_type="result",
                    observation_content=content,
                )
            )

    def _record_function_call(self, agent_name: str, message: Any) -> None:
        """Record function/tool call from agent."""
        function_call = self._extract_function_call(message)

        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.IN_PROGRESS,
                action_type="tool_use",
                action_content=function_call.get("name", "unknown"),
                action_parameters=function_call.get("arguments", {}),
                observation_type="intermediate",
                observation_content=f"[{agent_name}] Function call",
            )
        )

    def _extract_message_content(self, message: Any) -> str:
        """Extract text content from AutoGen message."""
        if isinstance(message, dict):
            return message.get("content", str(message))
        elif isinstance(message, str):
            return message
        else:
            return str(message)

    def _is_function_call(self, message: Any) -> bool:
        """Check if message contains function call."""
        if isinstance(message, dict):
            return "function_call" in message or "tool_calls" in message
        return False

    def _extract_function_call(self, message: Any) -> Dict[str, Any]:
        """Extract function call details from message."""
        if isinstance(message, dict):
            function_call = message.get("function_call", {})
            if function_call:
                return {
                    "name": function_call.get("name", "unknown"),
                    "arguments": function_call.get("arguments", {}),
                }

            # Check for OpenAI tool_calls format
            tool_calls = message.get("tool_calls", [])
            if tool_calls:
                tool_call = tool_calls[0]
                function = tool_call.get("function", {})
                return {
                    "name": function.get("name", "unknown"),
                    "arguments": function.get("arguments", "{}"),
                }

        return {"name": "unknown", "arguments": {}}

    def record_function_result(
        self,
        agent_name: str,
        function_name: str,
        result: Any,
        success: bool = True,
    ) -> None:
        """
        Record function execution result.

        Call this when function execution completes.
        """
        self.trajectory.add_step(
            TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.COMPLETED if success else StepStatus.FAILED,
                action_type="tool_use",
                action_content=function_name,
                observation_type="result" if success else "error",
                observation_content=str(result),
            )
        )

    def finalize(self) -> ATIFTrajectory:
        """Finalize trajectory and return it."""
        self.trajectory.finalize()
        return self.trajectory


class AutoGenAdapter:
    """
    Adapter for integrating AutoGen agents with trajectory recording.

    Provides transparent recording without agent code modifications.
    """

    def __init__(self):
        self._recorders: Dict[str, AutoGenTrajectoryRecorder] = {}

    def create_recorder(
        self,
        task_description: str,
        agent_id: str = "autogen-agent",
        environment_type: str = "code-execution",
        parent_trajectory_id: Optional[str] = None,
    ) -> AutoGenTrajectoryRecorder:
        """
        Create a new trajectory recorder.

        Returns recorder that can be used to wrap agents.
        """
        recorder = AutoGenTrajectoryRecorder(
            task_description=task_description,
            agent_id=agent_id,
            environment_type=environment_type,
            parent_trajectory_id=parent_trajectory_id,
        )

        recorder_id = f"{agent_id}-{id(recorder)}"
        self._recorders[recorder_id] = recorder

        return recorder

    def wrap_agents(
        self,
        agents: List[Any],
        task_description: str,
        agent_id: str = "autogen-agent",
    ) -> tuple[List[Any], AutoGenTrajectoryRecorder]:
        """
        Wrap multiple AutoGen agents with trajectory recording.

        Returns:
            Tuple of (wrapped_agents, recorder)
        """
        recorder = self.create_recorder(
            task_description=task_description,
            agent_id=agent_id,
        )

        wrapped_agents = [recorder.wrap_agent(agent) for agent in agents]

        return wrapped_agents, recorder

    def extract_trajectory(self, recorder: AutoGenTrajectoryRecorder) -> ATIFTrajectory:
        """Extract recorded trajectory from recorder."""
        return recorder.finalize()


# Convenience functions for quick integration

def record_autogen_conversation(
    assistant: Any,
    user_proxy: Any,
    task_description: str,
    agent_id: str = "autogen-agent",
) -> tuple[Any, Any, AutoGenTrajectoryRecorder]:
    """
    Wrap AutoGen agents for trajectory recording.

    Usage:
        assistant, user_proxy, recorder = record_autogen_conversation(
            assistant_agent,
            user_proxy_agent,
            "Solve this problem"
        )

        result = assistant.initiate_chat(user_proxy, message="Solve this problem")
        trajectory = recorder.finalize()

    Returns:
        Tuple of (wrapped_assistant, wrapped_user_proxy, recorder)
    """
    adapter = AutoGenAdapter()
    wrapped_agents, recorder = adapter.wrap_agents(
        [assistant, user_proxy],
        task_description=task_description,
        agent_id=agent_id,
    )

    return wrapped_agents[0], wrapped_agents[1], recorder

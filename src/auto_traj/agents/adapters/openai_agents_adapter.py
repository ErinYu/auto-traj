"""
OpenAI Agents SDK Adapter for transparent trajectory recording.

Research insights from deepened plan:
- OpenAI Agents SDK uses function calling for tools
- Agents use responses API with tool_calls
- Need to capture function execution and results
- Track streaming responses and tool use
- Compatible with OpenAI API 1.0+ assistants/tools
"""

import asyncio
from typing import Any, Dict, List, Optional, TYPE_CHECKING, Union, Callable
from datetime import datetime

from ...trajectory.schemas.atif_v16 import (
    ATIFTrajectory,
    TrajectoryStep,
    StepStatus,
)


def _import_openai():
    """Lazy import openai to allow testing without it installed."""
    try:
        from openai import OpenAI, AsyncOpenAI
        return OpenAI, AsyncOpenAI, None
    except ImportError:
        return None, None, "openai not installed"


# Try to import openai
_OpenAI, _AsyncOpenAI, _import_error = _import_openai()


# Stub base classes for type checking when openai is not available
if _OpenAI is None:
    class _StubClient:
        """Stub class when openai is not available."""
        pass

    _OpenAI = _StubClient  # type: ignore
    _AsyncOpenAI = _StubClient  # type: ignore


# For type checking
if TYPE_CHECKING:
    from openai import OpenAI, AsyncOpenAI


class OpenAIAgentsTrajectoryRecorder:
    """
    Trajectory recorder for OpenAI Agents SDK execution.

    The OpenAI Agents SDK uses:
    - Assistants with tools/functions
    - Thread-based conversations
    - Run execution with tool calls
    - Streaming responses

    Captures:
    - Assistant messages (as "thought" actions)
    - Tool/function calls (as "tool_use" actions)
    - Function execution results
    - Final assistant responses

    Usage:
        recorder = OpenAIAgentsTrajectoryRecorder(
            task_description="Solve X",
            assistant_id="my-assistant",
        )

        # Wrap OpenAI client
        wrapped_client = recorder.wrap_client(openai_client)

        # Execute assistant
        result = wrapped_client.beta.assistants.run(...)

        trajectory = recorder.finalize()
    """

    def __init__(
        self,
        task_description: str,
        assistant_id: str = "openai-agent",
        environment_type: str = "code-execution",
        parent_trajectory_id: Optional[str] = None,
    ):
        if _import_error:
            raise ImportError(
                f"openai is required for OpenAIAgentsTrajectoryRecorder. "
                f"Install it with: pip install 'openai>=1.0.0'"
            )

        self.task_description = task_description
        self.assistant_id = assistant_id
        self.environment_type = environment_type
        self.parent_trajectory_id = parent_trajectory_id

        self.trajectory = ATIFTrajectory(
            trajectory_id=self._generate_id(),
            agent_id=assistant_id,
            agent_framework="openai",
            task_description=task_description,
            environment_type=environment_type,
            parent_trajectory_id=parent_trajectory_id,
            start_time=datetime.utcnow(),
        )

        # Track function executions
        self._function_results: Dict[str, Any] = {}
        self._tool_calls: List[Dict[str, Any]] = []

    def _generate_id(self) -> str:
        """Generate unique trajectory ID."""
        import uuid
        return f"openai-traj-{uuid.uuid4().hex[:16]}"

    def wrap_client(self, client: Any) -> Any:
        """
        Wrap OpenAI client to intercept API calls.

        Preserves original client behavior while recording trajectory.
        """
        # Store reference to recorder
        client._trajectory_recorder = self  # type: ignore

        # Wrap beta.assistants methods if available
        if hasattr(client, "beta") and hasattr(client.beta, "assistants"):
            self._wrap_assistants_api(client.beta.assistants)

        return client

    def _wrap_assistants_api(self, assistants_api: Any) -> None:
        """Wrap assistants API methods."""
        # Only wrap if the expected API structure exists
        # OpenAI API structure may vary between versions
        runs_api = getattr(assistants_api, "runs", None)
        if runs_api is None:
            return  # Skip wrapping if API structure different

        original_create_run = getattr(runs_api, "create", None)

        if original_create_run and callable(original_create_run):
            async def wrapped_create_run(*args, **kwargs):
                # Record assistant invocation
                assistant_id = kwargs.get("assistant_id", "")
                thread_id = kwargs.get("thread_id", "")

                self._record_assistant_invocation(
                    assistant_id=assistant_id,
                    thread_id=thread_id,
                )

                # Call original method
                result = await original_create_run(*args, **kwargs)

                # Check for tool calls in result
                if hasattr(result, "required_action"):
                    self._handle_required_action(result.required_action)

                return result

            # Replace method
            runs_api.create = wrapped_create_run

    def _record_assistant_invocation(
        self,
        assistant_id: str,
        thread_id: str,
    ) -> None:
        """Record assistant invocation."""
        self.trajectory.add_step(
            TrajectoryStep(
                step_id=1,  # Will be auto-assigned by trajectory.add_step
                timestamp=datetime.utcnow(),
                status=StepStatus.IN_PROGRESS,
                action_type="thought",
                action_content=f"Assistant {assistant_id} invoked",
                action_parameters={
                    "assistant_id": assistant_id,
                    "thread_id": thread_id,
                },
                observation_type="intermediate",
                observation_content="Assistant invocation",
            )
        )

    def _handle_required_action(self, required_action: Any) -> None:
        """Handle required action (tool calls) from assistant."""
        if hasattr(required_action, "submit_tool_outputs"):
            tool_calls = required_action.submit_tool_outputs.get("tool_calls", [])

            for tool_call in tool_calls:
                self._record_tool_call(tool_call)

    def _record_tool_call(self, tool_call: Any) -> None:
        """Record tool/function call from assistant."""
        function = getattr(tool_call, "function", {})
        function_name = getattr(function, "name", "unknown")
        function_args = getattr(function, "arguments", "{}")

        # Parse arguments if JSON string
        try:
            import json
            if isinstance(function_args, str):
                arguments = json.loads(function_args)
            else:
                arguments = function_args
        except json.JSONDecodeError:
            arguments = {"raw": function_args}

        self.trajectory.add_step(
            TrajectoryStep(
                step_id=1,  # Will be auto-assigned by trajectory.add_step
                timestamp=datetime.utcnow(),
                status=StepStatus.IN_PROGRESS,
                action_type="tool_use",
                action_content=function_name,
                action_parameters=arguments,
                observation_type="intermediate",
                observation_content="Function call",
            )
        )

        # Track for result recording
        call_id = getattr(tool_call, "id", "")
        self._tool_calls.append({
            "id": call_id,
            "name": function_name,
            "arguments": arguments,
        })

    def record_message(self, role: str, content: str) -> None:
        """Record assistant/user message."""
        self.trajectory.add_step(
            TrajectoryStep(
                step_id=1,  # Will be auto-assigned by trajectory.add_step
                timestamp=datetime.utcnow(),
                status=StepStatus.IN_PROGRESS,
                action_type="thought",
                action_content=f"[{role}] {content[:100]}...",  # Truncate long messages
                action_parameters={"role": role},
                observation_type="intermediate",
                observation_content="Message",
            )
        )

    def record_function_result(
        self,
        tool_call_id: str,
        function_name: str,
        result: Any,
        success: bool = True,
    ) -> None:
        """Record function execution result."""
        self._function_results[tool_call_id] = result

        self.trajectory.add_step(
            TrajectoryStep(
                step_id=1,  # Will be auto-assigned by trajectory.add_step
                timestamp=datetime.utcnow(),
                status=StepStatus.COMPLETED if success else StepStatus.FAILED,
                action_type="tool_use",
                action_content=function_name,
                observation_type="result" if success else "error",
                observation_content=str(result)[:1000],  # Limit size
            )
        )

    def record_streaming_delta(self, delta_type: str, content: str) -> None:
        """Record streaming response delta."""
        if delta_type == "text":
            self.trajectory.add_step(
                TrajectoryStep(
                    step_id=1,  # Will be auto-assigned by trajectory.add_step
                    timestamp=datetime.utcnow(),
                    status=StepStatus.IN_PROGRESS,
                    action_type="thought",
                    action_content=content[:100],
                    observation_type="intermediate",
                    observation_content="Streaming response",
                )
            )

    def finalize(self) -> ATIFTrajectory:
        """Finalize trajectory and return it."""
        self.trajectory.finalize()
        return self.trajectory


class OpenAIAgentsAdapter:
    """
    Adapter for integrating OpenAI Agents SDK with trajectory recording.

    Provides transparent recording without agent code modifications.
    """

    def __init__(self):
        self._recorders: Dict[str, OpenAIAgentsTrajectoryRecorder] = {}

    def create_recorder(
        self,
        task_description: str,
        assistant_id: str = "openai-agent",
        environment_type: str = "code-execution",
        parent_trajectory_id: Optional[str] = None,
    ) -> OpenAIAgentsTrajectoryRecorder:
        """
        Create a new trajectory recorder.

        Returns recorder that can be used to wrap clients.
        """
        recorder = OpenAIAgentsTrajectoryRecorder(
            task_description=task_description,
            assistant_id=assistant_id,
            environment_type=environment_type,
            parent_trajectory_id=parent_trajectory_id,
        )

        recorder_id = f"{assistant_id}-{id(recorder)}"
        self._recorders[recorder_id] = recorder

        return recorder

    def wrap_client(
        self,
        client: Any,
        task_description: str,
        assistant_id: str = "openai-agent",
    ) -> tuple[Any, OpenAIAgentsTrajectoryRecorder]:
        """
        Wrap OpenAI client with trajectory recording.

        Returns:
            Tuple of (wrapped_client, recorder)
        """
        recorder = self.create_recorder(
            task_description=task_description,
            assistant_id=assistant_id,
        )

        wrapped_client = recorder.wrap_client(client)

        return wrapped_client, recorder

    def extract_trajectory(self, recorder: OpenAIAgentsTrajectoryRecorder) -> ATIFTrajectory:
        """Extract recorded trajectory from recorder."""
        return recorder.finalize()


# Convenience functions for quick integration

def record_openai_assistant(
    client: Any,
    task_description: str,
    assistant_id: str = "openai-agent",
) -> tuple[Any, OpenAIAgentsTrajectoryRecorder]:
    """
    Wrap OpenAI client for trajectory recording.

    Usage:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key="...")
        wrapped_client, recorder = record_openai_assistant(
            client,
            "Solve this problem"
        )

        result = await wrapped_client.beta.assistants.run(...)
        trajectory = recorder.finalize()

    Returns:
        Tuple of (wrapped_client, recorder)
    """
    adapter = OpenAIAgentsAdapter()
    return adapter.wrap_client(
        client,
        task_description=task_description,
        assistant_id=assistant_id,
    )


def wrap_function_calls(
    recorder: OpenAIAgentsTrajectoryRecorder,
    functions: Dict[str, Callable],
) -> Dict[str, Callable]:
    """
    Wrap function calls with automatic result recording.

    Usage:
        def calculator(x: int, y: int) -> int:
            return x + y

        wrapped_functions = wrap_function_calls(recorder, {
            "calculator": calculator,
        })

        # Use wrapped_functions in your tool calls
    """
    wrapped = {}

    for name, func in functions.items():
        async def wrapped_func(*args, tool_call_id: str = "", **kwargs):
            # Execute function
            try:
                result = await func(*args, **kwargs) if asyncio.iscoroutinefunction(func) else func(*args, **kwargs)
                success = True
            except Exception as e:
                result = str(e)
                success = False

            # Record result
            recorder.record_function_result(
                tool_call_id=tool_call_id,
                function_name=name,
                result=result,
                success=success,
            )

            return result

        wrapped[name] = wrapped_func

    return wrapped

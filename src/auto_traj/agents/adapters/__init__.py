"""Framework adapters for agent integration."""

from .langchain_adapter import LangChainAdapter, TrajectoryCallbackHandler
from .autogen_adapter import (
    AutoGenAdapter,
    AutoGenTrajectoryRecorder,
    record_autogen_conversation,
)
from .crewai_adapter import (
    CrewAIAdapter,
    CrewAITrajectoryRecorder,
    record_crew_execution,
)
from .openai_agents_adapter import (
    OpenAIAgentsAdapter,
    OpenAIAgentsTrajectoryRecorder,
    record_openai_assistant,
    wrap_function_calls,
)

__all__ = [
    "LangChainAdapter",
    "TrajectoryCallbackHandler",
    "AutoGenAdapter",
    "AutoGenTrajectoryRecorder",
    "record_autogen_conversation",
    "CrewAIAdapter",
    "CrewAITrajectoryRecorder",
    "record_crew_execution",
    "OpenAIAgentsAdapter",
    "OpenAIAgentsTrajectoryRecorder",
    "record_openai_assistant",
    "wrap_function_calls",
]

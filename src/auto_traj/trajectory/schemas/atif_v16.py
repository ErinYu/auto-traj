"""
ATIF v1.6 Schema Implementation

Pydantic v2 strict mode implementation of the Agent Trajectory Interchange Format v1.6.
This provides type-safe trajectory construction and validation.

Research-backed implementation from:
- https://github.com/laude-institute/harbor/blob/main/docs/rfcs/0001-trajectory-format.md
"""

from enum import Enum
from typing import Literal, Optional
from datetime import datetime
from pydantic import BaseModel, Field, field_validator, ConfigDict


class StepStatus(str, Enum):
    """Trajectory step execution status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"


class ActionType(str, Enum):
    """Types of actions an agent can perform."""
    THOUGHT = "thought"
    TOOL_USE = "tool_use"
    CODE_EXECUTION = "code_execution"
    API_CALL = "api_call"


class ObservationType(str, Enum):
    """Types of observations returned from environments."""
    RESULT = "result"
    ERROR = "error"
    INTERMEDIATE = "intermediate"


class TrajectoryStep(BaseModel):
    """
    A single step in an agent trajectory.

    Research insights:
    - Steps must be numbered sequentially starting from 1
    - Each step has action (what agent did) and observation (what environment returned)
    - Metrics tracked: token_count, cost_usd, duration_ms
    """

    model_config = ConfigDict(
        strict=True,
        validate_assignment=True,
        ser_json_bytes="base64",
        json_encoders={datetime: lambda v: v.isoformat()},
    )

    step_id: int = Field(
        ...,
        ge=1,
        description="Sequential step number starting from 1",
    )
    timestamp: datetime
    status: StepStatus

    # Action (what the agent did)
    action_type: Literal[
        "thought", "tool_use", "code_execution", "api_call"
    ]
    action_content: str
    action_parameters: dict = Field(default_factory=dict)

    # Observation (what the environment returned)
    observation_type: Literal["result", "error", "intermediate"]
    observation_content: str
    observation_metadata: dict = Field(default_factory=dict)

    # Metrics
    token_count: Optional[int] = None
    cost_usd: Optional[float] = None
    duration_ms: Optional[int] = None


class ATIFTrajectory(BaseModel):
    """
    Complete agent trajectory in ATIF v1.6 format.

    Research-backed schema with Pydantic v2 strict mode:
    - Validates sequential step numbering
    - Tracks total tokens and costs
    - Supports multi-agent hierarchy via parent_trajectory_id
    - Agent-native: composable primitives for quality filtering
    """

    model_config = ConfigDict(
        strict=True,
        validate_assignment=True,
        json_encoders={datetime: lambda v: v.isoformat()},
    )

    # Primary identifiers
    trajectory_id: str = Field(
        ...,
        pattern=r"^[a-zA-Z0-9_-]+$",
        description="Unique trajectory identifier",
    )
    agent_id: str
    agent_framework: Literal[
        "langchain", "autogen", "crewai", "openai", "metagpt"
    ]
    parent_trajectory_id: Optional[str] = Field(
        None,
        description="Parent trajectory ID for multi-agent hierarchy",
    )

    # Task context
    task_description: str
    environment_type: str

    # Timing
    start_time: datetime
    end_time: Optional[datetime] = None
    status: StepStatus = StepStatus.PENDING

    # Steps (validated for sequential numbering)
    steps: list[TrajectoryStep] = Field(default_factory=list)

    # Aggregated metrics
    total_tokens: int = 0
    total_cost_usd: float = 0.0
    total_duration_ms: Optional[int] = None

    # Quality scores (added during refinement)
    quality_score: Optional[float] = None
    llm_score: Optional[float] = None
    reward_score: Optional[float] = None

    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    @field_validator("steps")
    @classmethod
    def validate_step_sequence(cls, steps: list[TrajectoryStep]) -> list[TrajectoryStep]:
        """Ensure steps are numbered sequentially starting from 1."""
        for i, step in enumerate(steps, start=1):
            if step.step_id != i:
                raise ValueError(
                    f"Step {i} has step_id {step.step_id}, expected {i}"
                )
        return steps

    def add_step(self, step: TrajectoryStep) -> None:
        """
        Add a step with automatic step_id assignment and metric aggregation.

        Agent-native pattern: This is a primitive operation.
        Quality filtering agents compose add_step with validation.
        """
        # Auto-assign step_id
        step.step_id = len(self.steps) + 1
        self.steps.append(step)

        # Aggregate metrics
        if step.token_count:
            self.total_tokens += step.token_count
        if step.cost_usd:
            self.total_cost_usd += step.cost_usd
        if step.duration_ms:
            if self.total_duration_ms is None:
                self.total_duration_ms = 0
            self.total_duration_ms += step.duration_ms

        self.updated_at = datetime.utcnow()

    def finalize(self, status: StepStatus = StepStatus.COMPLETED) -> None:
        """Mark trajectory as complete and set end_time."""
        self.status = status
        self.end_time = datetime.utcnow()
        self.updated_at = datetime.utcnow()


# Agent-native primitives for quality filtering
# These are NOT composed in a pipeline - agents use them via prompts


def validate_atif_schema(trajectory: ATIFTrajectory) -> dict:
    """
    Validate ATIF v1.6 schema compliance.

    Primitive for: Schema validation stage
    Returns: {"valid": bool, "errors": list}
    """
    try:
        # Re-validate to catch any corruption
        ATIFTrajectory.model_validate(trajectory.model_dump())
        return {"valid": True, "errors": []}
    except Exception as e:
        return {"valid": False, "errors": [str(e)]}


def extract_statistical_features(trajectory: ATIFTrajectory) -> dict:
    """
    Extract statistical features for anomaly detection.

    Primitive for: Statistical filtering stage
    Returns: Feature dict for TrajAD-style analysis
    """
    from . import features

    return features.extract_all_features(trajectory)

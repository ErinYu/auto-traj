"""
Trajectory Query Primitive - Agent-Native Data Access.

Provides flexible trajectory data querying with filtering, sorting, and pagination.
Agent-native: Can be used standalone or composed with check_rate_limit() and calculate_usage_cost().
"""

from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class QualityFilter(str, Enum):
    """Quality filter options."""

    HIGH = "high"  # >= 0.8
    MEDIUM = "medium"  # 0.5 - 0.8
    LOW = "low"  # < 0.5
    ALL = "all"


class SortField(str, Enum):
    """Sortable fields."""

    QUALITY_SCORE = "quality_score"
    TIMESTAMP = "timestamp"
    NUM_STEPS = "num_steps"
    DURATION = "duration"
    COST = "cost"


class SortOrder(str, Enum):
    """Sort order."""

    ASC = "asc"
    DESC = "desc"


@dataclass
class TrajectoryFilter:
    """Filter criteria for trajectory queries."""

    # Quality filters
    min_quality_score: Optional[float] = None
    max_quality_score: Optional[float] = None
    quality_filter: Optional[QualityFilter] = None

    # Status filters
    status: Optional[str] = None  # completed, failed, timeout

    # Framework filters
    agent_framework: Optional[str] = None  # langchain, autogen, crewai, etc.
    agent_id: Optional[str] = None

    # Task filters
    task_description_contains: Optional[str] = None
    environment_type: Optional[str] = None

    # Time range filters
    start_time_after: Optional[datetime] = None
    start_time_before: Optional[datetime] = None

    # Step count filters
    min_steps: Optional[int] = None
    max_steps: Optional[int] = None

    # Cost filters
    max_cost_usd: Optional[float] = None

    # Has specific features
    has_tool_calls: Optional[bool] = None
    has_errors: Optional[bool] = None


@dataclass
class TrajectoryQuery:
    """Trajectory query parameters."""

    # Filter criteria
    filter: Optional[TrajectoryFilter] = None

    # Sorting
    sort_by: SortField = SortField.TIMESTAMP
    sort_order: SortOrder = SortOrder.DESC

    # Pagination
    offset: int = 0
    limit: int = 100

    # Output format
    include_steps: bool = False
    include_metadata: bool = True

    # Quality tier preference
    prefer_high_quality: bool = False


@dataclass
class QueryResult:
    """Result from trajectory query."""

    trajectories: List[Dict[str, Any]]
    total_count: int
    offset: int
    limit: int
    has_more: bool
    metadata: Dict[str, Any] = field(default_factory=dict)


# ============================================================================
# Mock Trajectory Store (for demo/testing)
# ============================================================================

_mock_trajectories: List[Dict[str, Any]] = []


def initialize_mock_trajectories():
    """Initialize mock trajectory data for testing."""
    global _mock_trajectories

    _mock_trajectories = [
        {
            "trajectory_id": "traj_001",
            "agent_id": "agent_1",
            "agent_framework": "langchain",
            "task_description": "Analyze customer data",
            "quality_score": 0.9,
            "status": "completed",
            "timestamp": "2026-03-01T10:00:00Z",
            "num_steps": 5,
            "duration_ms": 5000,
            "cost_usd": 0.02,
            "has_tool_calls": True,
            "has_errors": False,
        },
        {
            "trajectory_id": "traj_002",
            "agent_id": "agent_2",
            "agent_framework": "autogen",
            "task_description": "Generate report",
            "quality_score": 0.7,
            "status": "completed",
            "timestamp": "2026-03-02T14:30:00Z",
            "num_steps": 3,
            "duration_ms": 3000,
            "cost_usd": 0.015,
            "has_tool_calls": True,
            "has_errors": False,
        },
        {
            "trajectory_id": "traj_003",
            "agent_id": "agent_3",
            "agent_framework": "crewai",
            "task_description": "Process data",
            "quality_score": 0.4,
            "status": "failed",
            "timestamp": "2026-03-03T09:15:00Z",
            "num_steps": 2,
            "duration_ms": 2000,
            "cost_usd": 0.01,
            "has_tool_calls": False,
            "has_errors": True,
        },
    ]

    return _mock_trajectories


# Initialize mock data
initialize_mock_trajectories()


# ============================================================================
# Main Query Primitive
# ============================================================================

def query_trajectories(
    query: TrajectoryQuery,
    user_id: Optional[str] = None,
    user_tier: str = "free",
) -> QueryResult:
    """
    Query trajectories with filtering, sorting, and pagination.

    Agent-native primitive: Core data access function that can be composed
    with check_rate_limit() and calculate_usage_cost() for complete API flow.

    Args:
        query: Trajectory query parameters
        user_id: Optional user identifier for access control
        user_tier: User tier affecting data access

    Returns:
        QueryResult with filtered trajectories
    """
    # Start with all trajectories
    results = _mock_trajectories.copy()

    # Apply filters
    if query.filter:
        results = _apply_filters(results, query.filter, user_tier)

    # Apply sorting
    results = _apply_sorting(results, query.sort_by, query.sort_order)

    # Get total count before pagination
    total_count = len(results)

    # Apply pagination
    start_idx = query.offset
    end_idx = start_idx + query.limit
    paginated_results = results[start_idx:end_idx]

    # Format output
    formatted_results = []
    for traj in paginated_results:
        if not query.include_steps:
            # Remove step data if not requested
            traj = traj.copy()

        formatted_results.append(traj)

    # Determine if more results available
    has_more = (query.offset + query.limit) < total_count

    return QueryResult(
        trajectories=formatted_results,
        total_count=total_count,
        offset=query.offset,
        limit=query.limit,
        has_more=has_more,
        metadata={
            "query_time": datetime.utcnow().isoformat(),
            "user_id": user_id,
            "user_tier": user_tier,
        },
    )


def _apply_filters(
    trajectories: List[Dict[str, Any]],
    filter_obj: TrajectoryFilter,
    user_tier: str = "free",
) -> List[Dict[str, Any]]:
    """Apply filter criteria to trajectory list."""
    results = trajectories

    # Apply quality filter
    if filter_obj.quality_filter:
        if filter_obj.quality_filter == QualityFilter.HIGH:
            results = [t for t in results if t["quality_score"] >= 0.8]
        elif filter_obj.quality_filter == QualityFilter.MEDIUM:
            results = [t for t in results if 0.5 <= t["quality_score"] < 0.8]
        elif filter_obj.quality_filter == QualityFilter.LOW:
            results = [t for t in results if t["quality_score"] < 0.5]

    # Apply score range filters
    if filter_obj.min_quality_score is not None:
        results = [t for t in results if t["quality_score"] >= filter_obj.min_quality_score]

    if filter_obj.max_quality_score is not None:
        results = [t for t in results if t["quality_score"] <= filter_obj.max_quality_score]

    # Apply status filter
    if filter_obj.status:
        results = [t for t in results if t["status"] == filter_obj.status]

    # Apply framework filter
    if filter_obj.agent_framework:
        results = [t for t in results if t["agent_framework"] == filter_obj.agent_framework]

    # Apply agent filter
    if filter_obj.agent_id:
        results = [t for t in results if t["agent_id"] == filter_obj.agent_id]

    # Apply task description filter
    if filter_obj.task_description_contains:
        term = filter_obj.task_description_contains.lower()
        results = [t for t in results if term in t["task_description"].lower()]

    # Apply environment filter
    if filter_obj.environment_type:
        results = [t for t in results if t.get("environment_type") == filter_obj.environment_type]

    # Apply step count filters
    if filter_obj.min_steps is not None:
        results = [t for t in results if t["num_steps"] >= filter_obj.min_steps]

    if filter_obj.max_steps is not None:
        results = [t for t in results if t["num_steps"] <= filter_obj.max_steps]

    # Apply cost filter
    if filter_obj.max_cost_usd is not None:
        results = [t for t in results if t["cost_usd"] <= filter_obj.max_cost_usd]

    # Apply feature filters
    if filter_obj.has_tool_calls is not None:
        results = [t for t in results if t["has_tool_calls"] == filter_obj.has_tool_calls]

    if filter_obj.has_errors is not None:
        results = [t for t in results if t["has_errors"] == filter_obj.has_errors]

    # Tier-based access control
    # Free tier only gets high-quality samples
    if user_tier == "free":
        results = [t for t in results if t["quality_score"] >= 0.8]

    return results


def _apply_sorting(
    trajectories: List[Dict[str, Any]],
    sort_by: SortField,
    sort_order: SortOrder,
) -> List[Dict[str, Any]]:
    """Apply sorting to trajectory list."""
    reverse = sort_order == SortOrder.DESC

    if sort_by == SortField.QUALITY_SCORE:
        return sorted(trajectories, key=lambda t: t["quality_score"], reverse=reverse)
    elif sort_by == SortField.TIMESTAMP:
        return sorted(trajectories, key=lambda t: t["timestamp"], reverse=reverse)
    elif sort_by == SortField.NUM_STEPS:
        return sorted(trajectories, key=lambda t: t["num_steps"], reverse=reverse)
    elif sort_by == SortField.DURATION:
        return sorted(trajectories, key=lambda t: t["duration_ms"], reverse=reverse)
    elif sort_by == SortField.COST:
        return sorted(trajectories, key=lambda t: t["cost_usd"], reverse=reverse)
    else:
        return trajectories

"""Statistical feature extraction for trajectory quality assessment."""

from ..schemas.atif_v16 import ATIFTrajectory
from typing import Any, Dict
import numpy as np


def extract_all_features(trajectory: ATIFTrajectory) -> Dict[str, Any]:
    """
    Extract comprehensive statistical features for TrajAD-style analysis.

    Returns features for:
    - Spatial quality (step distribution, action diversity)
    - Temporal quality (duration, timing patterns)
    - Behavioral quality (error rate, token efficiency)
    """
    if not trajectory.steps:
        return {
            "step_count": 0,
            "total_tokens": 0,
            "duration_seconds": 0,
        }

    return {
        # Basic counts
        "step_count": len(trajectory.steps),
        "total_tokens": trajectory.total_tokens,
        "duration_seconds": _calculate_duration(trajectory),

        # Token efficiency
        "avg_tokens_per_step": _mean([s.token_count or 0 for s in trajectory.steps]),
        "token_efficiency": trajectory.total_tokens / len(trajectory.steps),

        # Action diversity (higher is better)
        "action_diversity": len(set(s.action_type for s in trajectory.steps)),

        # Error rate (lower is better)
        "error_rate": _mean([
            1 if s.observation_type == "error" else 0
            for s in trajectory.steps
        ]),

        # Cost efficiency
        "cost_per_step": trajectory.total_cost_usd / len(trajectory.steps),
    }


def _calculate_duration(trajectory: ATIFTrajectory) -> float:
    """Calculate total duration in seconds."""
    if trajectory.end_time and trajectory.start_time:
        return (trajectory.end_time - trajectory.start_time).total_seconds()
    elif trajectory.total_duration_ms:
        return trajectory.total_duration_ms / 1000
    return 0.0


def _mean(values: list[float]) -> float:
    """Calculate mean of values, handling empty lists."""
    return sum(values) / len(values) if values else 0.0

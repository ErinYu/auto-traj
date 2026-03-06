"""
Quality metrics for trajectory assessment.

Research insights:
- Task success rate: Did the agent accomplish its goal?
- Token efficiency: Tokens used per successful outcome
- Anomaly detection: Statistical outliers via TrajAD-style analysis
- NO LLM-as-judge in Phase 1 (add in Phase 3)
"""

from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass
from enum import Enum
import statistics

from ..schemas.atif_v16 import ATIFTrajectory, StepStatus
from ..schemas.features import extract_all_features


class QualityTier(str, Enum):
    """Quality tier classification."""
    HIGH = "high"       # > 75th percentile
    MEDIUM = "medium"   # 25-75th percentile
    LOW = "low"         # < 25th percentile


@dataclass
class QualityScore:
    """Quality assessment for a trajectory."""
    trajectory_id: str
    overall_score: float  # 0-100
    tier: QualityTier
    success: bool
    token_efficiency: float
    error_rate: float
    anomaly_score: float
    metrics: Dict[str, Any]


class TaskSuccessTracker:
    """
    Track task success rates across trajectories.

    Metrics:
    - Total tasks attempted
    - Successful tasks (status == COMPLETED)
    - Failed tasks (status == FAILED or TIMEOUT)
    - Success rate
    """

    def __init__(self):
        self._attempts: int = 0
        self._successes: int = 0
        self._failures: int = 0
        self._trajectory_results: Dict[str, bool] = {}

    def record_result(self, trajectory: ATIFTrajectory) -> None:
        """Record trajectory execution result."""
        self._attempts += 1
        self._trajectory_results[trajectory.trajectory_id] = (
            trajectory.status == StepStatus.COMPLETED
        )

        if trajectory.status == StepStatus.COMPLETED:
            self._successes += 1
        elif trajectory.status in (StepStatus.FAILED, StepStatus.TIMEOUT):
            self._failures += 1

    def get_success_rate(self) -> float:
        """Calculate success rate (0-100)."""
        if self._attempts == 0:
            return 0.0
        return (self._successes / self._attempts) * 100

    def get_stats(self) -> Dict[str, Union[int, float]]:
        """Get complete statistics."""
        return {
            "attempts": self._attempts,
            "successes": self._successes,
            "failures": self._failures,
            "success_rate": self.get_success_rate(),
        }


class TokenEfficiencyAnalyzer:
    """
    Analyze token efficiency of trajectories.

    Metrics:
    - Tokens per step
    - Tokens per successful trajectory
    - Cost efficiency (cost per outcome)
    """

    def __init__(self):
        self._trajectory_tokens: Dict[str, int] = {}
        self._trajectory_costs: Dict[str, float] = {}

    def record_trajectory(self, trajectory: ATIFTrajectory) -> None:
        """Record token usage for a trajectory."""
        self._trajectory_tokens[trajectory.trajectory_id] = trajectory.total_tokens
        self._trajectory_costs[trajectory.trajectory_id] = trajectory.total_cost_usd

    def get_efficiency_stats(self) -> Dict[str, float]:
        """Calculate efficiency statistics."""
        if not self._trajectory_tokens:
            return {
                "avg_tokens_per_trajectory": 0.0,
                "total_tokens": 0,
                "avg_cost_usd": 0.0,
                "total_cost_usd": 0.0,
            }

        tokens = list(self._trajectory_tokens.values())
        costs = list(self._trajectory_costs.values())

        return {
            "avg_tokens_per_trajectory": statistics.mean(tokens),
            "total_tokens": sum(tokens),
            "median_tokens": statistics.median(tokens),
            "avg_cost_usd": statistics.mean(costs),
            "total_cost_usd": sum(costs),
        }

    def get_efficiency_score(self, trajectory: ATIFTrajectory) -> float:
        """
        Calculate efficiency score (0-100).

        Higher is better (fewer tokens/cost for successful outcome).
        """
        if not trajectory.steps:
            return 0.0

        # Baseline: 1000 tokens is considered neutral
        baseline_tokens = 1000
        token_ratio = baseline_tokens / max(trajectory.total_tokens, 1)

        # Success bonus
        success_bonus = 1.5 if trajectory.status == StepStatus.COMPLETED else 1.0

        # Score calculation
        score = min(token_ratio * success_bonus * 50, 100)
        return max(score, 0)


class TrajADAnomalyDetector:
    """
    Trajectory Anomaly Detection (TrajAD-style).

    Detects statistical anomalies using:
    - Z-score analysis on feature distributions
    - Isolation forest concepts (simplified)
    - Error rate outliers
    - Token efficiency outliers

    Phase 1: Simple z-score based detection
    Phase 2+: ML-based anomaly detection
    """

    def __init__(self, window_size: int = 100):
        """
        Initialize anomaly detector.

        Args:
            window_size: Number of trajectories to use for baseline statistics
        """
        self.window_size = window_size
        self._feature_history: List[Dict[str, Any]] = []

    def add_trajectory(self, trajectory: ATIFTrajectory) -> None:
        """Add trajectory to feature history."""
        features = extract_all_features(trajectory)
        self._feature_history.append(features)

        # Keep only recent window
        if len(self._feature_history) > self.window_size:
            self._feature_history = self._feature_history[-self.window_size:]

    def detect_anomaly(self, trajectory: ATIFTrajectory) -> Dict[str, Any]:
        """
        Detect if trajectory is anomalous.

        Returns:
            {
                "is_anomaly": bool,
                "anomaly_score": float (0-1),
                "outlier_features": list of feature names that are outliers
            }
        """
        if len(self._feature_history) < 10:  # Need baseline data
            return {
                "is_anomaly": False,
                "anomaly_score": 0.0,
                "outlier_features": [],
            }

        features = extract_all_features(trajectory)
        outlier_features = []
        anomaly_scores = []

        # Check each feature for outliers (z-score > 3)
        for feature_name in ["step_count", "total_tokens", "error_rate", "cost_per_step"]:
            if feature_name not in features:
                continue

            values = [f.get(feature_name, 0) for f in self._feature_history]
            current_value = features[feature_name]

            if not values or all(v == 0 for v in values):
                continue

            try:
                mean = statistics.mean(values)
                stdev = statistics.stdev(values) if len(values) > 1 else 0

                if stdev > 0:
                    z_score = abs((current_value - mean) / stdev)
                    if z_score > 3:  # Outlier threshold
                        outlier_features.append(feature_name)
                        anomaly_scores.append(z_score)
            except statistics.StatisticsError:
                continue

        # Calculate overall anomaly score
        anomaly_score = 0.0
        if anomaly_scores:
            # Normalize z-scores to 0-1 range (assuming max z-score of 10)
            anomaly_score = min(max(anomaly_scores) / 10, 1.0)

        return {
            "is_anomaly": len(outlier_features) > 0,
            "anomaly_score": anomaly_score,
            "outlier_features": outlier_features,
        }


class QualityMetricsEngine:
    """
    Main quality metrics engine.

    Combines all quality assessment components:
    - Task success tracking
    - Token efficiency analysis
    - Anomaly detection
    """

    def __init__(self):
        self.success_tracker = TaskSuccessTracker()
        self.efficiency_analyzer = TokenEfficiencyAnalyzer()
        self.anomaly_detector = TrajADAnomalyDetector()

    def assess_trajectory(self, trajectory: ATIFTrajectory) -> QualityScore:
        """
        Comprehensive quality assessment.

        Returns QualityScore with:
        - Overall score (0-100)
        - Quality tier (HIGH/MEDIUM/LOW)
        - Component scores
        """
        # Record for tracking
        self.success_tracker.record_result(trajectory)
        self.efficiency_analyzer.record_trajectory(trajectory)
        self.anomaly_detector.add_trajectory(trajectory)

        # Calculate component scores
        features = extract_all_features(trajectory)
        anomaly_result = self.anomaly_detector.detect_anomaly(trajectory)
        efficiency_score = self.efficiency_analyzer.get_efficiency_score(trajectory)

        # Success score (40% of total)
        success_score = 100 if trajectory.status == StepStatus.COMPLETED else 0

        # Efficiency score (30% of total)
        eff_score = efficiency_score

        # Error penalty (20% of total)
        error_penalty = features.get("error_rate", 0) * 100

        # Anomaly penalty (10% of total)
        anomaly_penalty = anomaly_result["anomaly_score"] * 100

        # Overall score
        overall = (
            success_score * 0.4 +
            eff_score * 0.3 +
            (100 - error_penalty) * 0.2 +
            (100 - anomaly_penalty) * 0.1
        )
        overall = max(0, min(100, overall))

        # Determine tier
        if overall >= 75:
            tier = QualityTier.HIGH
        elif overall >= 50:
            tier = QualityTier.MEDIUM
        else:
            tier = QualityTier.LOW

        return QualityScore(
            trajectory_id=trajectory.trajectory_id,
            overall_score=round(overall, 2),
            tier=tier,
            success=trajectory.status == StepStatus.COMPLETED,
            token_efficiency=eff_score,
            error_rate=features.get("error_rate", 0),
            anomaly_score=anomaly_result["anomaly_score"],
            metrics={
                "features": features,
                "anomaly": anomaly_result,
                "efficiency": efficiency_score,
            },
        )

    def get_aggregate_stats(self) -> Dict[str, Any]:
        """Get aggregate statistics across all trajectories."""
        return {
            "success_stats": self.success_tracker.get_stats(),
            "efficiency_stats": self.efficiency_analyzer.get_efficiency_stats(),
            "trajectory_count": len(self.anomaly_detector._feature_history),
        }

"""
Analytics Dashboard - Quality metrics, benchmarking, and ROI tracking.

Provides comprehensive analytics for trajectory data:
- Quality metrics aggregation and visualization
- Agent performance benchmarking
- Trajectory diversity analysis
- Cost tracking and ROI calculation
"""

import json
import math
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum
from collections import defaultdict, Counter
import statistics

from auto_traj.trajectory.schemas.atif_v16 import ATIFTrajectory, StepStatus


class MetricType(str, Enum):
    """Types of analytics metrics."""

    QUALITY = "quality"
    PERFORMANCE = "performance"
    DIVERSITY = "diversity"
    COST = "cost"
    ROI = "roi"


# ============================================================================
# Quality Metrics
# ============================================================================

@dataclass
class QualityMetrics:
    """Aggregate quality metrics for a trajectory dataset."""

    total_trajectories: int = 0
    avg_quality_score: float = 0.0
    median_quality_score: float = 0.0
    min_quality_score: float = 0.0
    max_quality_score: float = 0.0

    # Distribution by quality tiers
    high_quality_count: int = 0  # >= 0.8
    medium_quality_count: int = 0  # 0.5 - 0.8
    low_quality_count: int = 0  # < 0.5

    # Completion metrics
    completion_rate: float = 0.0
    avg_steps_per_trajectory: float = 0.0
    avg_duration_ms: float = 0.0

    # Error metrics
    error_rate: float = 0.0
    timeout_rate: float = 0.0

    # Cost metrics
    avg_cost_usd: float = 0.0
    total_cost_usd: float = 0.0

    # LLM evaluation stats (if applicable)
    llm_evaluated_count: int = 0
    llm_avg_score: float = 0.0

    # Reward model stats (if applicable)
    reward_model_count: int = 0
    reward_model_avg_score: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)

    def to_summary(self) -> str:
        """Generate human-readable summary."""
        return f"""
Quality Metrics Summary:
- Total Trajectories: {self.total_trajectories}
- Average Quality Score: {self.avg_quality_score:.3f}
- Completion Rate: {self.completion_rate:.1%}
- Error Rate: {self.error_rate:.1%}
- Cost per Trajectory: ${self.avg_cost_usd:.4f}
- Quality Distribution: {self.high_quality_count} High / {self.medium_quality_count} Medium / {self.low_quality_count} Low
"""


def calculate_quality_metrics(
    trajectories: List[ATIFTrajectory],
    quality_scores: Optional[Dict[str, float]] = None,
) -> QualityMetrics:
    """
    Calculate quality metrics for a trajectory dataset.

    Args:
        trajectories: List of trajectories
        quality_scores: Optional mapping of trajectory_id -> quality score

    Returns:
        QualityMetrics with aggregate statistics
    """
    if not trajectories:
        return QualityMetrics()

    quality_scores = quality_scores or {}

    # Extract quality scores
    scores = []
    for traj in trajectories:
        score = quality_scores.get(traj.trajectory_id, traj.quality_score or 0.0)
        scores.append(score)

    # Basic statistics
    avg_quality = statistics.mean(scores) if scores else 0.0
    median_quality = statistics.median(scores) if scores else 0.0
    min_quality = min(scores) if scores else 0.0
    max_quality = max(scores) if scores else 0.0

    # Quality tier distribution
    high_quality = sum(1 for s in scores if s >= 0.8)
    medium_quality = sum(1 for s in scores if 0.5 <= s < 0.8)
    low_quality = sum(1 for s in scores if s < 0.5)

    # Completion metrics
    completed = sum(1 for t in trajectories if t.status == StepStatus.COMPLETED)
    completion_rate = completed / len(trajectories) if trajectories else 0.0

    avg_steps = statistics.mean([len(t.steps) for t in trajectories]) if trajectories else 0.0

    durations = [t.total_duration_ms for t in trajectories if t.total_duration_ms]
    avg_duration = statistics.mean(durations) if durations else 0.0

    # Error metrics
    failed = sum(1 for t in trajectories if t.status == StepStatus.FAILED)
    timeout = sum(1 for t in trajectories if t.status == StepStatus.TIMEOUT)
    error_rate = failed / len(trajectories) if trajectories else 0.0
    timeout_rate = timeout / len(trajectories) if trajectories else 0.0

    # Cost metrics
    total_cost = sum(t.total_cost_usd for t in trajectories)
    avg_cost = total_cost / len(trajectories) if trajectories else 0.0

    # LLM evaluation stats
    llm_scores = [t.llm_score for t in trajectories if t.llm_score is not None]
    llm_count = len(llm_scores)
    llm_avg = statistics.mean(llm_scores) if llm_scores else 0.0

    # Reward model stats
    reward_scores = [t.reward_score for t in trajectories if t.reward_score is not None]
    reward_count = len(reward_scores)
    reward_avg = statistics.mean(reward_scores) if reward_scores else 0.0

    return QualityMetrics(
        total_trajectories=len(trajectories),
        avg_quality_score=avg_quality,
        median_quality_score=median_quality,
        min_quality_score=min_quality,
        max_quality_score=max_quality,
        high_quality_count=high_quality,
        medium_quality_count=medium_quality,
        low_quality_count=low_quality,
        completion_rate=completion_rate,
        avg_steps_per_trajectory=avg_steps,
        avg_duration_ms=avg_duration,
        error_rate=error_rate,
        timeout_rate=timeout_rate,
        avg_cost_usd=avg_cost,
        total_cost_usd=total_cost,
        llm_evaluated_count=llm_count,
        llm_avg_score=llm_avg,
        reward_model_count=reward_count,
        reward_model_avg_score=reward_avg,
    )


# ============================================================================
# Agent Performance Metrics
# ============================================================================

@dataclass
class AgentPerformanceMetrics:
    """Performance metrics for a specific agent."""

    agent_id: str
    agent_framework: str

    # Quality metrics
    total_trajectories: int = 0
    avg_quality_score: float = 0.0
    completion_rate: float = 0.0

    # Efficiency metrics
    avg_steps_per_trajectory: float = 0.0
    avg_duration_ms: float = 0.0
    avg_tokens_per_trajectory: float = 0.0

    # Cost metrics
    avg_cost_usd: float = 0.0
    total_cost_usd: float = 0.0

    # Benchmark comparison
    percentile_rank: float = 0.0  # vs other agents
    efficiency_score: float = 0.0  # quality / cost ratio

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


def benchmark_agent_performance(
    trajectories: List[ATIFTrajectory],
    quality_scores: Optional[Dict[str, float]] = None,
) -> Dict[str, AgentPerformanceMetrics]:
    """
    Benchmark performance by agent.

    Args:
        trajectories: List of trajectories
        quality_scores: Optional quality score mapping

    Returns:
        Dict mapping agent_id -> AgentPerformanceMetrics
    """
    quality_scores = quality_scores or {}

    # Group by agent
    agent_trajectories = defaultdict(list)
    for traj in trajectories:
        agent_trajectories[traj.agent_id].append(traj)

    # Calculate metrics for each agent
    agent_metrics = {}
    all_efficiency_scores = []

    for agent_id, agent_trajs in agent_trajectories.items():
        if not agent_trajs:
            continue

        sample_traj = agent_trajs[0]
        agent_framework = sample_traj.agent_framework

        # Quality scores for this agent
        scores = [
            quality_scores.get(t.trajectory_id, t.quality_score or 0.0)
            for t in agent_trajs
        ]
        avg_quality = statistics.mean(scores) if scores else 0.0

        # Completion rate
        completed = sum(1 for t in agent_trajs if t.status == StepStatus.COMPLETED)
        completion_rate = completed / len(agent_trajs) if agent_trajs else 0.0

        # Efficiency
        avg_steps = statistics.mean([len(t.steps) for t in agent_trajs])
        avg_duration = statistics.mean([
            t.total_duration_ms for t in agent_trajs
            if t.total_duration_ms
        ]) or 0.0
        avg_tokens = statistics.mean([
            t.total_tokens for t in agent_trajs if t.total_tokens
        ]) or 0.0

        # Cost
        total_cost = sum(t.total_cost_usd for t in agent_trajs)
        avg_cost = total_cost / len(agent_trajs) if agent_trajs else 0.0

        # Efficiency score (quality / cost)
        efficiency_score = avg_quality / avg_cost if avg_cost > 0 else 0.0
        all_efficiency_scores.append(efficiency_score)

        agent_metrics[agent_id] = AgentPerformanceMetrics(
            agent_id=agent_id,
            agent_framework=agent_framework,
            total_trajectories=len(agent_trajs),
            avg_quality_score=avg_quality,
            completion_rate=completion_rate,
            avg_steps_per_trajectory=avg_steps,
            avg_duration_ms=avg_duration,
            avg_tokens_per_trajectory=avg_tokens,
            avg_cost_usd=avg_cost,
            total_cost_usd=total_cost,
            efficiency_score=efficiency_score,
        )

    # Calculate percentile ranks
    if all_efficiency_scores:
        for metrics in agent_metrics.values():
            percentile = sum(
                1 for s in all_efficiency_scores if s <= metrics.efficiency_score
            ) / len(all_efficiency_scores)
            metrics.percentile_rank = percentile

    return agent_metrics


# ============================================================================
# Trajectory Diversity Metrics
# ============================================================================

@dataclass
class TrajectoryDiversityMetrics:
    """Metrics measuring trajectory diversity."""

    total_trajectories: int = 0

    # Task diversity
    unique_tasks: int = 0
    task_entropy: float = 0.0  # Shannon entropy of task distribution

    # Framework diversity
    framework_distribution: Dict[str, int] = field(default_factory=dict)

    # Path diversity (different approaches to same task)
    avg_unique_paths_per_task: float = 0.0

    # Action type diversity
    action_type_distribution: Dict[str, int] = field(default_factory=dict)

    # Step count distribution
    avg_steps: float = 0.0
    steps_std_dev: float = 0.0

    # Tool usage diversity
    unique_tools_used: int = 0
    avg_tools_per_trajectory: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


def analyze_trajectory_diversity(
    trajectories: List[ATIFTrajectory],
) -> TrajectoryDiversityMetrics:
    """
    Analyze diversity of trajectory dataset.

    Args:
        trajectories: List of trajectories

    Returns:
        TrajectoryDiversityMetrics with diversity statistics
    """
    if not trajectories:
        return TrajectoryDiversityMetrics()

    # Task diversity
    tasks = [t.task_description for t in trajectories]
    unique_tasks = len(set(tasks))

    # Task distribution entropy
    task_counts = Counter(tasks)
    total = len(tasks)
    task_entropy = 0.0
    for count in task_counts.values():
        p = count / total
        if p > 0:
            task_entropy -= p * math.log2(p)

    # Framework distribution
    framework_dist = Counter(t.agent_framework for t in trajectories)

    # Path diversity (unique step sequences per task)
    task_paths = defaultdict(set)
    for traj in trajectories:
        # Create path signature from action types
        path = tuple(step.action_type for step in traj.steps)
        task_paths[traj.task_description].add(path)

    avg_paths = statistics.mean(
        len(paths) for paths in task_paths.values()
    ) if task_paths else 0.0

    # Action type distribution
    action_types = []
    for traj in trajectories:
        action_types.extend(step.action_type for step in traj.steps)
    action_dist = Counter(action_types)

    # Step count distribution
    step_counts = [len(t.steps) for t in trajectories]
    avg_steps = statistics.mean(step_counts) if step_counts else 0.0
    steps_std = statistics.stdev(step_counts) if len(step_counts) > 1 else 0.0

    # Tool usage diversity
    all_tools = set()
    tools_per_traj = []
    for traj in trajectories:
        tools = set()
        for step in traj.steps:
            if step.action_parameters and "tool" in step.action_parameters:
                tools.add(step.action_parameters["tool"])
        all_tools.update(tools)
        tools_per_traj.append(len(tools))

    unique_tools = len(all_tools)
    avg_tools = statistics.mean(tools_per_traj) if tools_per_traj else 0.0

    return TrajectoryDiversityMetrics(
        total_trajectories=len(trajectories),
        unique_tasks=unique_tasks,
        task_entropy=task_entropy,
        framework_distribution=dict(framework_dist),
        avg_unique_paths_per_task=avg_paths,
        action_type_distribution=dict(action_dist),
        avg_steps=avg_steps,
        steps_std_dev=steps_std,
        unique_tools_used=unique_tools,
        avg_tools_per_trajectory=avg_tools,
    )


# ============================================================================
# Cost Tracking
# ============================================================================

@dataclass
class CostTracker:
    """Track costs across trajectories and operations."""

    # Total costs
    total_trajectories: int = 0
    total_cost_usd: float = 0.0

    # Cost breakdown
    inference_cost: float = 0.0
    storage_cost: float = 0.0
    evaluation_cost: float = 0.0
    other_cost: float = 0.0

    # Cost per trajectory statistics
    avg_cost_per_trajectory: float = 0.0
    min_cost: float = 0.0
    max_cost: float = 0.0

    # Time period
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None

    # Budget tracking
    budget_usd: Optional[float] = None
    budget_remaining: Optional[float] = None
    budget_overage: float = 0.0

    def add_trajectories(self, trajectories: List[ATIFTrajectory]) -> None:
        """Add trajectory costs to tracker."""
        self.total_trajectories += len(trajectories)

        for traj in trajectories:
            cost = traj.total_cost_usd
            self.total_cost_usd += cost

        # Recalculate average
        self.avg_cost_per_trajectory = (
            self.total_cost_usd / self.total_trajectories
            if self.total_trajectories > 0
            else 0.0
        )

    def set_budget(self, budget_usd: float) -> None:
        """Set budget and calculate remaining."""
        self.budget_usd = budget_usd
        self.budget_remaining = budget_usd - self.total_cost_usd
        self.budget_overage = max(0, self.total_cost_usd - budget_usd)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


# ============================================================================
# ROI Calculator
# ============================================================================

@dataclass
class ROICalculator:
    """Calculate Return on Investment for trajectory operations."""

    # Investment costs
    data_collection_cost: float = 0.0
    refinement_cost: float = 0.0
    infrastructure_cost: float = 0.0
    total_investment: float = 0.0

    # Returns
    high_quality_trajectories_produced: int = 0
    estimated_value_per_trajectory: float = 0.0
    total_return: float = 0.0

    # ROI metrics
    roi_percentage: float = 0.0
    payback_period_months: float = 0.0
    break_even_trajectories: int = 0

    def calculate_roi(
        self,
        value_per_trajectory: float,
        monthly_operating_cost: float,
    ) -> None:
        """
        Calculate ROI metrics.

        Args:
            value_per_trajectory: Estimated market value per high-quality trajectory
            monthly_operating_cost: Monthly operating cost
        """
        self.total_investment = (
            self.data_collection_cost +
            self.refinement_cost +
            self.infrastructure_cost
        )

        self.estimated_value_per_trajectory = value_per_trajectory
        self.total_return = self.high_quality_trajectories_produced * value_per_trajectory

        if self.total_investment > 0:
            self.roi_percentage = (
                (self.total_return - self.total_investment) / self.total_investment * 100
            )

        if monthly_operating_cost > 0:
            self.payback_period_months = (
                self.total_investment /
                (self.high_quality_trajectories_produced * value_per_trajectory / 12)
                if self.high_quality_trajectories_produced > 0
                else float('inf')
            )

        if value_per_trajectory > 0:
            self.break_even_trajectories = int(
                self.total_investment / value_per_trajectory
            )

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


# ============================================================================
# Analytics Dashboard (Orchestrator)
# ============================================================================

@dataclass
class AnalyticsDashboard:
    """Comprehensive analytics dashboard orchestrator."""

    quality_metrics: Optional[QualityMetrics] = None
    agent_performance: Optional[Dict[str, AgentPerformanceMetrics]] = None
    diversity_metrics: Optional[TrajectoryDiversityMetrics] = None
    cost_tracker: Optional[CostTracker] = None
    roi_calculator: Optional[ROICalculator] = None

    def generate_report(self) -> Dict[str, Any]:
        """Generate comprehensive analytics report."""
        report = {
            "generated_at": datetime.utcnow().isoformat(),
            "quality_metrics": self.quality_metrics.to_dict() if self.quality_metrics else None,
            "diversity_metrics": self.diversity_metrics.to_dict() if self.diversity_metrics else None,
            "cost_tracker": self.cost_tracker.to_dict() if self.cost_tracker else None,
            "roi_calculator": self.roi_calculator.to_dict() if self.roi_calculator else None,
        }

        if self.agent_performance:
            report["agent_performance"] = {
                agent_id: metrics.to_dict()
                for agent_id, metrics in self.agent_performance.items()
            }

        return report

    def save_report(self, filepath: str) -> None:
        """Save report to JSON file."""
        report = self.generate_report()

        with open(filepath, 'w') as f:
            json.dump(report, f, indent=2, default=str)


# Note: The main functions (calculate_quality_metrics, benchmark_agent_performance,
# analyze_trajectory_diversity, calculate_roi) are already defined above and
# exported via __init__.py. No additional convenience functions are needed.


def calculate_roi(
    collection_cost: float,
    refinement_cost: float,
    infrastructure_cost: float,
    high_quality_count: int,
    value_per_trajectory: float,
    monthly_cost: float,
) -> ROICalculator:
    """Calculate ROI for trajectory operations."""
    calculator = ROICalculator(
        data_collection_cost=collection_cost,
        refinement_cost=refinement_cost,
        infrastructure_cost=infrastructure_cost,
        high_quality_trajectories_produced=high_quality_count,
    )
    calculator.calculate_roi(value_per_trajectory, monthly_cost)
    return calculator

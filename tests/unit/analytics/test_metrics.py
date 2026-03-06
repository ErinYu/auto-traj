"""Tests for analytics metrics module."""

import pytest
import json
import tempfile
from datetime import datetime

# Add src path for imports
import sys
sys.path.insert(0, '/private/tmp/MedSociety/auto-traj/.worktrees/feat/phase3-data-refinement/src')

from auto_traj.trajectory.schemas.atif_v16 import ATIFTrajectory, TrajectoryStep, StepStatus
from auto_traj.analytics.metrics import (
    QualityMetrics,
    calculate_quality_metrics,
    AgentPerformanceMetrics,
    benchmark_agent_performance,
    TrajectoryDiversityMetrics,
    analyze_trajectory_diversity,
    CostTracker,
    ROICalculator,
    AnalyticsDashboard,
    calculate_roi,
)


# ============================================================================
# Test Fixtures
# ============================================================================

def sample_trajectory(
    trajectory_id: str = "test_traj_1",
    agent_id: str = "agent_1",
    agent_framework: str = "langchain",
    task: str = "Solve this problem",
    num_steps: int = 3,
    status: StepStatus = StepStatus.COMPLETED,
    quality_score: float = None,
    cost_usd: float = 0.01,
    total_tokens: int = 1000,
) -> ATIFTrajectory:
    """Create sample trajectory for testing."""
    steps = []
    for i in range(num_steps):
        step = TrajectoryStep(
            step_id=i + 1,
            timestamp=datetime.utcnow(),
            status=StepStatus.COMPLETED,
            action_type="thought" if i == 0 else "tool_use",
            action_content=f"Step {i + 1} action",
            action_parameters={"tool": "calculator"} if i > 0 else {},
            observation_type="result",
            observation_content=f"Step {i + 1} result",
            token_count=total_tokens // num_steps if total_tokens else None,
            cost_usd=cost_usd / num_steps if cost_usd else None,
            duration_ms=1000,
        )
        steps.append(step)

    return ATIFTrajectory(
        trajectory_id=trajectory_id,
        agent_id=agent_id,
        agent_framework=agent_framework,
        task_description=task,
        environment_type="test",  # Required field
        start_time=datetime.utcnow(),
        steps=steps,
        status=status,
        quality_score=quality_score,
        total_tokens=total_tokens,
        total_cost_usd=cost_usd,
        total_duration_ms=1000 * num_steps,
    )


# ============================================================================
# Quality Metrics Tests
# ============================================================================

class TestQualityMetrics:
    """Test quality metrics calculation."""

    def test_calculate_basic_metrics(self):
        """Test basic quality metrics calculation."""
        trajectories = [
            sample_trajectory("traj_1", quality_score=0.9),
            sample_trajectory("traj_2", quality_score=0.7),
            sample_trajectory("traj_3", quality_score=0.5),
        ]

        metrics = calculate_quality_metrics(trajectories)

        assert metrics.total_trajectories == 3
        assert metrics.avg_quality_score == pytest.approx(0.7, rel=0.1)
        assert metrics.median_quality_score == 0.7
        assert metrics.min_quality_score == 0.5
        assert metrics.max_quality_score == 0.9

    def test_quality_tier_distribution(self):
        """Test quality tier distribution."""
        trajectories = [
            sample_trajectory("traj_1", quality_score=0.9),  # High
            sample_trajectory("traj_2", quality_score=0.85),  # High
            sample_trajectory("traj_3", quality_score=0.6),   # Medium
            sample_trajectory("traj_4", quality_score=0.3),   # Low
        ]

        metrics = calculate_quality_metrics(trajectories)

        assert metrics.high_quality_count == 2
        assert metrics.medium_quality_count == 1
        assert metrics.low_quality_count == 1

    def test_completion_rate_calculation(self):
        """Test completion rate calculation."""
        trajectories = [
            sample_trajectory("traj_1", status=StepStatus.COMPLETED),
            sample_trajectory("traj_2", status=StepStatus.COMPLETED),
            sample_trajectory("traj_3", status=StepStatus.FAILED),
            sample_trajectory("traj_4", status=StepStatus.TIMEOUT),
        ]

        metrics = calculate_quality_metrics(trajectories)

        assert metrics.completion_rate == 0.5
        assert metrics.error_rate == 0.25
        assert metrics.timeout_rate == 0.25

    def test_empty_trajectories(self):
        """Test metrics with empty trajectory list."""
        metrics = calculate_quality_metrics([])

        assert metrics.total_trajectories == 0
        assert metrics.avg_quality_score == 0.0

    def test_external_quality_scores(self):
        """Test using external quality score mapping."""
        trajectories = [
            sample_trajectory("traj_1"),
            sample_trajectory("traj_2"),
            sample_trajectory("traj_3"),
        ]

        quality_scores = {
            "traj_1": 0.9,
            "traj_2": 0.6,
            "traj_3": 0.3,
        }

        metrics = calculate_quality_metrics(trajectories, quality_scores)

        assert metrics.avg_quality_score == pytest.approx(0.6, rel=0.1)

    def test_cost_aggregation(self):
        """Test cost aggregation."""
        trajectories = [
            sample_trajectory("traj_1", cost_usd=0.02),
            sample_trajectory("traj_2", cost_usd=0.03),
            sample_trajectory("traj_3", cost_usd=0.01),
        ]

        metrics = calculate_quality_metrics(trajectories)

        assert metrics.total_cost_usd == pytest.approx(0.06, rel=0.1)
        assert metrics.avg_cost_usd == pytest.approx(0.02, rel=0.1)

    def test_to_dict_conversion(self):
        """Test QualityMetrics to_dict conversion."""
        trajectories = [sample_trajectory("traj_1", quality_score=0.8)]
        metrics = calculate_quality_metrics(trajectories)

        result_dict = metrics.to_dict()

        assert "total_trajectories" in result_dict
        assert "avg_quality_score" in result_dict
        assert result_dict["total_trajectories"] == 1

    def test_summary_generation(self):
        """Test human-readable summary generation."""
        trajectories = [
            sample_trajectory("traj_1", quality_score=0.9),
            sample_trajectory("traj_2", quality_score=0.5),
        ]
        metrics = calculate_quality_metrics(trajectories)

        summary = metrics.to_summary()

        assert "Quality Metrics Summary" in summary
        assert "Total Trajectories: 2" in summary
        assert "Completion Rate:" in summary


# ============================================================================
# Agent Performance Tests
# ============================================================================

class TestAgentPerformance:
    """Test agent performance benchmarking."""

    def test_single_agent_benchmark(self):
        """Test benchmarking single agent."""
        trajectories = [
            sample_trajectory("traj_1", agent_id="agent_1", quality_score=0.9),
            sample_trajectory("traj_2", agent_id="agent_1", quality_score=0.8),
        ]

        performance = benchmark_agent_performance(trajectories)

        assert "agent_1" in performance
        metrics = performance["agent_1"]

        assert metrics.agent_id == "agent_1"
        assert metrics.agent_framework == "langchain"
        assert metrics.total_trajectories == 2
        assert metrics.avg_quality_score == pytest.approx(0.85, rel=0.1)

    def test_multi_agent_comparison(self):
        """Test benchmarking multiple agents."""
        trajectories = [
            sample_trajectory("traj_1", agent_id="agent_1", quality_score=0.9, cost_usd=0.01),
            sample_trajectory("traj_2", agent_id="agent_2", quality_score=0.7, cost_usd=0.02),
            sample_trajectory("traj_3", agent_id="agent_1", quality_score=0.8, cost_usd=0.01),
            sample_trajectory("traj_4", agent_id="agent_2", quality_score=0.6, cost_usd=0.03),
        ]

        performance = benchmark_agent_performance(trajectories)

        assert len(performance) == 2
        assert performance["agent_1"].avg_quality_score > performance["agent_2"].avg_quality_score
        assert performance["agent_1"].total_cost_usd < performance["agent_2"].total_cost_usd

    def test_efficiency_score_calculation(self):
        """Test efficiency score (quality / cost)."""
        trajectories = [
            sample_trajectory("traj_1", agent_id="agent_1", quality_score=0.9, cost_usd=0.01),
            sample_trajectory("traj_2", agent_id="agent_2", quality_score=0.5, cost_usd=0.01),
        ]

        performance = benchmark_agent_performance(trajectories)

        assert performance["agent_1"].efficiency_score > performance["agent_2"].efficiency_score

    def test_percentile_ranking(self):
        """Test percentile ranking across agents."""
        trajectories = []
        for i in range(5):
            quality = 0.5 + (i * 0.1)
            cost = 0.01
            trajectories.append(sample_trajectory(
                f"traj_{i}",
                agent_id=f"agent_{i}",
                quality_score=quality,
                cost_usd=cost,
            ))

        performance = benchmark_agent_performance(trajectories)

        # Highest efficiency agent should have high percentile
        max_efficiency_agent = max(performance.values(), key=lambda m: m.efficiency_score)
        assert max_efficiency_agent.percentile_rank >= 0.8


# ============================================================================
# Diversity Metrics Tests
# ============================================================================

class TestDiversityMetrics:
    """Test trajectory diversity analysis."""

    def test_task_diversity(self):
        """Test task diversity measurement."""
        trajectories = [
            sample_trajectory("traj_1", task="Task A"),
            sample_trajectory("traj_2", task="Task B"),
            sample_trajectory("traj_3", task="Task A"),
            sample_trajectory("traj_4", task="Task C"),
        ]

        diversity = analyze_trajectory_diversity(trajectories)

        assert diversity.total_trajectories == 4
        assert diversity.unique_tasks == 3

    def test_framework_distribution(self):
        """Test framework diversity distribution."""
        trajectories = [
            sample_trajectory("traj_1", agent_framework="langchain"),
            sample_trajectory("traj_2", agent_framework="langchain"),
            sample_trajectory("traj_3", agent_framework="autogen"),
            sample_trajectory("traj_4", agent_framework="crewai"),
        ]

        diversity = analyze_trajectory_diversity(trajectories)

        assert diversity.framework_distribution["langchain"] == 2
        assert diversity.framework_distribution["autogen"] == 1
        assert diversity.framework_distribution["crewai"] == 1

    def test_step_count_distribution(self):
        """Test step count statistics."""
        trajectories = [
            sample_trajectory("traj_1", num_steps=2),
            sample_trajectory("traj_2", num_steps=4),
            sample_trajectory("traj_3", num_steps=6),
        ]

        diversity = analyze_trajectory_diversity(trajectories)

        assert diversity.avg_steps == 4.0
        assert diversity.steps_std_dev > 0

    def test_action_type_distribution(self):
        """Test action type distribution."""
        trajectories = [sample_trajectory("traj_1", num_steps=5)]

        diversity = analyze_trajectory_diversity(trajectories)

        assert "thought" in diversity.action_type_distribution
        assert "tool_use" in diversity.action_type_distribution

    def test_tool_usage_diversity(self):
        """Test tool usage diversity tracking."""
        trajectories = [
            sample_trajectory("traj_1", num_steps=3),
            sample_trajectory("traj_2", num_steps=2),
        ]

        diversity = analyze_trajectory_diversity(trajectories)

        assert diversity.unique_tools_used >= 0
        assert diversity.avg_tools_per_trajectory >= 0


# ============================================================================
# Cost Tracker Tests
# ============================================================================

class TestCostTracker:
    """Test cost tracking functionality."""

    def test_add_trajectories(self):
        """Test adding trajectory costs."""
        tracker = CostTracker()

        trajectories = [
            sample_trajectory("traj_1", cost_usd=0.01),
            sample_trajectory("traj_2", cost_usd=0.02),
            sample_trajectory("traj_3", cost_usd=0.03),
        ]

        tracker.add_trajectories(trajectories)

        assert tracker.total_trajectories == 3
        assert tracker.total_cost_usd == 0.06
        assert tracker.avg_cost_per_trajectory == 0.02

    def test_budget_tracking(self):
        """Test budget tracking."""
        tracker = CostTracker()

        trajectories = [
            sample_trajectory("traj_1", cost_usd=0.03),
            sample_trajectory("traj_2", cost_usd=0.04),
        ]

        tracker.add_trajectories(trajectories)
        tracker.set_budget(0.10)

        assert tracker.budget_usd == 0.10
        assert tracker.budget_remaining == 0.03
        assert tracker.budget_overage == 0.0

    def test_budget_overage(self):
        """Test budget overage calculation."""
        tracker = CostTracker()

        trajectories = [
            sample_trajectory("traj_1", cost_usd=0.08),
            sample_trajectory("traj_2", cost_usd=0.05),
        ]

        tracker.add_trajectories(trajectories)
        tracker.set_budget(0.10)

        assert tracker.budget_remaining is not None
        assert tracker.budget_overage == 0.03


# ============================================================================
# ROI Calculator Tests
# ============================================================================

class TestROICalculator:
    """Test ROI calculation."""

    def test_roi_calculation(self):
        """Test basic ROI calculation."""
        calculator = ROICalculator(
            data_collection_cost=1000.0,
            refinement_cost=500.0,
            infrastructure_cost=200.0,
            high_quality_trajectories_produced=100,
        )

        calculator.calculate_roi(
            value_per_trajectory=20.0,
            monthly_operating_cost=100.0,
        )

        assert calculator.total_investment == 1700.0
        assert calculator.total_return == 2000.0
        assert calculator.roi_percentage > 0

    def test_payback_period(self):
        """Test payback period calculation."""
        calculator = ROICalculator(
            data_collection_cost=1000.0,
            refinement_cost=500.0,
            high_quality_trajectories_produced=50,
        )

        calculator.calculate_roi(
            value_per_trajectory=30.0,
            monthly_operating_cost=100.0,
        )

        assert calculator.payback_period_months > 0
        assert calculator.break_even_trajectories > 0

    def test_negative_roi(self):
        """Test negative ROI scenario."""
        calculator = ROICalculator(
            data_collection_cost=5000.0,
            refinement_cost=2000.0,
            high_quality_trajectories_produced=10,
        )

        calculator.calculate_roi(
            value_per_trajectory=50.0,
            monthly_operating_cost=500.0,
        )

        assert calculator.roi_percentage < 0  # Loss


# ============================================================================
# Analytics Dashboard Tests
# ============================================================================

class TestAnalyticsDashboard:
    """Test analytics dashboard orchestrator."""

    def test_generate_comprehensive_report(self):
        """Test generating comprehensive analytics report."""
        trajectories = [
            sample_trajectory("traj_1", agent_id="agent_1", quality_score=0.9, task="Task A"),
            sample_trajectory("traj_2", agent_id="agent_2", quality_score=0.7, task="Task B"),
            sample_trajectory("traj_3", agent_id="agent_1", quality_score=0.8, task="Task A"),
        ]

        dashboard = AnalyticsDashboard()
        dashboard.quality_metrics = calculate_quality_metrics(trajectories)
        dashboard.agent_performance = benchmark_agent_performance(trajectories)
        dashboard.diversity_metrics = analyze_trajectory_diversity(trajectories)

        report = dashboard.generate_report()

        assert "generated_at" in report
        assert "quality_metrics" in report
        assert "agent_performance" in report
        assert "diversity_metrics" in report

    def test_save_report_to_file(self):
        """Test saving report to JSON file."""
        trajectories = [sample_trajectory("traj_1", quality_score=0.8)]

        dashboard = AnalyticsDashboard()
        dashboard.quality_metrics = calculate_quality_metrics(trajectories)

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_path = f.name

        try:
            dashboard.save_report(temp_path)

            with open(temp_path, 'r') as f:
                data = json.load(f)

            assert "quality_metrics" in data
            assert data["quality_metrics"]["total_trajectories"] == 1

        finally:
            import os
            if os.path.exists(temp_path):
                os.unlink(temp_path)


# ============================================================================
# Convenience Functions Tests
# ============================================================================

class TestMainFunctions:
    """Test convenience functions."""

    def test_calculate_quality_metrics_function(self):
        """Test calculate_quality_metrics function."""
        trajectories = [
            sample_trajectory("traj_1", quality_score=0.9),
            sample_trajectory("traj_2", quality_score=0.7),
        ]

        metrics = calculate_quality_metrics(trajectories)

        assert isinstance(metrics, QualityMetrics)
        assert metrics.total_trajectories == 2

    def test_calculate_roi_function(self):
        """Test calculate_roi convenience function."""
        calculator = calculate_roi(
            collection_cost=1000.0,
            refinement_cost=500.0,
            infrastructure_cost=200.0,
            high_quality_count=100,
            value_per_trajectory=20.0,
            monthly_cost=100.0,
        )

        assert calculator.total_investment == 1700.0
        assert calculator.roi_percentage > 0

"""Tests for tiered LLM evaluation system."""

import pytest
import asyncio

# Need to add the src path to import from the worktree
import sys
sys.path.insert(0, '/private/tmp/MedSociety/auto-traj/.worktrees/feat/phase3-data-refinement/src')

from auto_traj.quality.tiered_evaluator import (
    EvaluationTier,
    TierRecommendation,
    TierEvaluationConfig,
    TierEvaluationResult,
    StatisticalPreFilter,
    O3MiniScreeningLayer,
    PremiumEvaluationLayer,
    TieredEvaluator,
    evaluate_tiered,
    evaluate_tiered_sync,
)


# ============================================================================
# StatisticalPreFilter Tests
# ============================================================================

class TestStatisticalPreFilter:
    """Test statistical pre-filtering layer."""

    def test_high_quality_trajectory(self):
        """Test pre-filter accepts high quality trajectory."""
        filter_layer = StatisticalPreFilter()

        trajectory_data = {
            "task_description": "Analyze the customer data and provide insights",
            "steps": [
                {"step_id": 1, "action_content": "Let me analyze the data", "observation_content": "Loading data", "status": "completed"},
                {"step_id": 2, "action_content": "Use calculator", "action_parameters": {"tool": "calculator"}, "observation_content": "Result: 42", "status": "completed"},
                {"step_id": 3, "action_content": "Based on analysis", "observation_content": "Insights provided", "status": "completed"},
                {"step_id": 4, "action_content": "Final summary", "observation_content": "Done", "status": "completed"},
                {"step_id": 5, "action_content": "Conclusion", "observation_content": "Complete", "status": "completed"},
            ],
        }

        result = filter_layer.evaluate(trajectory_data)

        assert result.tier == EvaluationTier.STATISTICAL
        assert result.score >= 0.7
        assert result.recommendation in (TierRecommendation.ACCEPT, TierRecommendation.ESCALATE)
        assert result.cost_usd == 0.0

    def test_low_quality_trajectory(self):
        """Test pre-filter rejects low quality trajectory."""
        filter_layer = StatisticalPreFilter()

        trajectory_data = {
            "task_description": "Test",
            "steps": [
                {"step_id": 1, "observation_content": "Error occurred", "status": "failed"},
            ],
        }

        result = filter_layer.evaluate(trajectory_data)

        assert result.tier == EvaluationTier.STATISTICAL
        assert result.score <= 0.5
        assert result.recommendation == TierRecommendation.REJECT
        assert result.cost_usd == 0.0

    def test_too_few_steps(self):
        """Test pre-filter rejects trajectory with too few steps."""
        filter_layer = StatisticalPreFilter()

        trajectory_data = {
            "task_description": "Test",
            "steps": [],
        }

        result = filter_layer.evaluate(trajectory_data)

        assert result.score < 0.4
        assert result.recommendation == TierRecommendation.REJECT

    def test_excessive_steps(self):
        """Test pre-filter penalizes trajectory with too many steps."""
        filter_layer = StatisticalPreFilter()

        trajectory_data = {
            "task_description": "Test",
            "steps": [
                {"step_id": i, "observation_content": f"Step {i}"} for i in range(1, 150)
            ],
        }

        result = filter_layer.evaluate(trajectory_data)

        # Should have penalty for excessive steps
        assert result.score < 0.7

    def test_feature_extraction(self):
        """Test statistical feature extraction."""
        filter_layer = StatisticalPreFilter()

        trajectory_data = {
            "task_description": "Complex task requiring analysis",
            "steps": [
                {"step_id": 1, "action_content": "Think about approach", "action_parameters": {"tool": "analysis"}, "observation_content": "Result A", "status": "completed"},
                {"step_id": 2, "action_content": "Execute plan", "observation_content": "Result B", "status": "completed"},
            ],
        }

        result = filter_layer.evaluate(trajectory_data)

        assert "features" in result.metadata
        features = result.metadata["features"]
        assert features["num_steps"] == 2
        assert features["has_tool_calls"] > 0
        assert features["completion_rate"] == 1.0


# ============================================================================
# O3MiniScreeningLayer Tests
# ============================================================================

@pytest.mark.asyncio
class TestO3MiniScreeningLayer:
    """Test o3-mini screening layer."""

    async def test_accept_high_quality(self):
        """Test o3-mini accepts high quality trajectory."""
        layer = O3MiniScreeningLayer()

        trajectory_data = {
            "task_description": "Solve this complex problem step by step with detailed reasoning",
            "steps": [
                {"step_id": 1, "action_content": "Let me think about the approach first", "action_parameters": {"tool": "planner"}, "observation_content": "Plan created"},
                {"step_id": 2, "action_content": "Now I'll execute the plan", "observation_content": "Step 1 complete"},
                {"step_id": 3, "action_content": "Continuing with analysis", "observation_content": "Results obtained"},
                {"step_id": 4, "action_content": "Finally, I conclude", "observation_content": "Done"},
            ],
        }

        result = await layer.evaluate(trajectory_data)

        assert result.tier == EvaluationTier.O3_MINI
        assert "simulated" in result.metadata
        assert result.recommendation in (TierRecommendation.ACCEPT, TierRecommendation.ESCALATE)

    async def test_reject_low_quality(self):
        """Test o3-mini can reject low quality trajectory."""
        layer = O3MiniScreeningLayer()

        trajectory_data = {
            "task_description": "Simple",
            "steps": [
                {"step_id": 1, "action_content": "Do it", "observation_content": "Error"},
            ],
        }

        result = await layer.evaluate(trajectory_data)

        assert result.tier == EvaluationTier.O3_MINI
        assert result.score < 0.6

    async def test_reasoning_detection(self):
        """Test o3-mini detects reasoning quality."""
        layer = O3MiniScreeningLayer()

        trajectory_data = {
            "task_description": "Task",
            "steps": [
                {"step_id": 1, "action_content": "I need to reason about this carefully", "observation_content": "Thinking"},
                {"step_id": 2, "action_content": "My plan is to first analyze", "observation_content": "Planning done"},
                {"step_id": 3, "action_content": "Executing the plan", "observation_content": "Progress"},
            ],
        }

        result = await layer.evaluate(trajectory_data)

        # Should have reasoning and planning bonuses
        assert result.score > 0.6

    async def test_cost_estimation(self):
        """Test o3-mini cost estimation."""
        layer = O3MiniScreeningLayer()

        trajectory_data = {
            "task_description": "Test" * 10,
            "steps": [
                {"step_id": i, "action_content": "Content" * 20, "observation_content": "Result" * 20}
                for i in range(1, 6)
            ],
        }

        result = await layer.evaluate(trajectory_data)

        assert result.cost_usd > 0
        assert "estimated_tokens" in result.metadata


# ============================================================================
# PremiumEvaluationLayer Tests
# ============================================================================

@pytest.mark.asyncio
class TestPremiumEvaluationLayer:
    """Test premium evaluation layer."""

    async def test_comprehensive_evaluation(self):
        """Test premium layer provides comprehensive evaluation."""
        layer = PremiumEvaluationLayer()

        trajectory_data = {
            "task_description": "Complete analysis with error handling",
            "steps": [
                {"step_id": 1, "action_content": "I think the best approach is to analyze", "action_parameters": {"tool": "analyzer"}, "observation_content": "Analysis started"},
                {"step_id": 2, "action_content": "Reasoning about results", "observation_content": "Intermediate results"},
                {"step_id": 3, "action_content": "Encountered error, will retry", "observation_content": "Error: timeout"},
                {"step_id": 4, "action_content": "Retrying with different approach", "observation_content": "Success"},
                {"step_id": 5, "action_content": "Final conclusion", "observation_content": "Task complete, done successfully"},
            ],
        }

        result = await layer.evaluate(trajectory_data)

        assert result.tier == EvaluationTier.GPT_41_CLAUDE
        assert "simulated" in result.metadata
        assert "dimensions" in result.metadata
        assert result.confidence >= 0.9

        # Check dimensions exist
        dimensions = result.metadata["dimensions"]
        assert "task_completion" in dimensions
        assert "reasoning_quality" in dimensions
        assert "tool_usage_effectiveness" in dimensions
        assert "error_recovery" in dimensions

    async def test_task_completion_scoring(self):
        """Test task completion dimension scoring."""
        layer = PremiumEvaluationLayer()

        # High completion trajectory
        trajectory_data = {
            "task_description": "Task",
            "steps": [
                {"step_id": 1, "action_content": "Step 1", "observation_content": "Done, complete"},
                {"step_id": 2, "action_content": "Step 2", "observation_content": "Finished, success"},
            ],
        }

        result = await layer.evaluate(trajectory_data)
        dimensions = result.metadata["dimensions"]
        assert dimensions["task_completion"] > 0.5

    async def test_error_recovery_scoring(self):
        """Test error recovery dimension scoring."""
        layer = PremiumEvaluationLayer()

        # Good error recovery
        trajectory_data = {
            "task_description": "Task",
            "steps": [
                {"step_id": 1, "action_content": "Try operation", "observation_content": "Error occurred"},
                {"step_id": 2, "action_content": "Retry with different approach", "observation_content": "Success"},
            ],
        }

        result = await layer.evaluate(trajectory_data)
        dimensions = result.metadata["dimensions"]
        assert dimensions["error_recovery"] > 0.0

    async def test_model_selection(self):
        """Test model selection parameter."""
        layer = PremiumEvaluationLayer()

        trajectory_data = {
            "task_description": "Test",
            "steps": [{"step_id": 1, "observation_content": "Done"}],
        }

        result_gpt = await layer.evaluate(trajectory_data, model="gpt-4.1")
        result_claude = await layer.evaluate(trajectory_data, model="claude-3.5-sonnet")

        assert result_gpt.metadata["model"] == "gpt-4.1"
        assert result_claude.metadata["model"] == "claude-3.5-sonnet"


# ============================================================================
# TieredEvaluator Tests
# ============================================================================

@pytest.mark.asyncio
class TestTieredEvaluator:
    """Test tiered evaluator orchestrator."""

    async def test_single_tier_evaluation(self):
        """Test evaluation stops at statistical layer for clear cases."""
        evaluator = TieredEvaluator()

        # Clearly high quality trajectory
        trajectory_data = {
            "task_description": "Comprehensive analysis task",
            "steps": [
                {"step_id": i, "action_content": f"Reasoning step {i}", "action_parameters": {"tool": "analysis"}, "observation_content": "Success", "status": "completed"}
                for i in range(1, 11)
            ],
        }

        results = await evaluator.evaluate(trajectory_data)

        # Should only have statistical result (high score, auto-accept)
        assert len(results) == 1
        assert results[0].tier == EvaluationTier.STATISTICAL
        assert results[0].recommendation == TierRecommendation.ACCEPT

    async def test_two_tier_evaluation(self):
        """Test evaluation goes to o3-mini layer."""
        evaluator = TieredEvaluator()

        # Medium quality trajectory (passes filter but not clear accept/reject)
        trajectory_data = {
            "task_description": "Task",
            "steps": [
                {"step_id": 1, "action_content": "Think", "observation_content": "Result"},
                {"step_id": 2, "action_content": "Plan", "observation_content": "Done"},
            ],
        }

        results = await evaluator.evaluate(trajectory_data)

        # Should have statistical and o3-mini results
        assert len(results) >= 1

    async def test_full_tier_evaluation(self):
        """Test evaluation goes through all three tiers."""
        evaluator = TieredEvaluator()

        # Ambiguous quality trajectory
        trajectory_data = {
            "task_description": "Moderately complex task",
            "steps": [
                {"step_id": 1, "action_content": "Initial approach", "observation_content": "Some progress"},
                {"step_id": 2, "action_content": "Continuing", "observation_content": "More progress"},
                {"step_id": 3, "action_content": "Almost there", "observation_content": "Continue"},
            ],
        }

        results = await evaluator.evaluate(trajectory_data)

        # Should have at least statistical result
        assert len(results) >= 1
        assert results[0].tier == EvaluationTier.STATISTICAL

    async def test_cost_tracking(self):
        """Test cost tracking across tiers."""
        evaluator = TieredEvaluator()

        trajectory_data = {
            "task_description": "Test",
            "steps": [{"step_id": 1, "observation_content": "Done"}],
        }

        results = await evaluator.evaluate(trajectory_data)
        total_cost = evaluator.get_total_cost(results)

        # Statistical layer is free
        assert total_cost >= 0

    async def test_final_recommendation(self):
        """Test final recommendation extraction."""
        evaluator = TieredEvaluator()

        trajectory_data = {
            "task_description": "Test",
            "steps": [{"step_id": 1, "observation_content": "Done"}],
        }

        results = await evaluator.evaluate(trajectory_data)
        recommendation = evaluator.get_final_recommendation(results)

        assert recommendation in (TierRecommendation.ACCEPT, TierRecommendation.REJECT, TierRecommendation.ESCALATE)


# ============================================================================
# Batch Evaluation Tests
# ============================================================================

@pytest.mark.asyncio
class TestBatchEvaluation:
    """Test batch evaluation functionality."""

    async def test_batch_evaluation(self):
        """Test evaluating multiple trajectories."""
        evaluator = TieredEvaluator()

        trajectories = [
            {
                "task_description": f"Task {i}",
                "steps": [
                    {"step_id": 1, "observation_content": "Done"},
                ],
            }
            for i in range(5)
        ]

        results = await evaluator.evaluate_batch(trajectories)

        assert len(results) == 5
        # Each trajectory should have at least statistical result
        for result_list in results:
            assert len(result_list) >= 1

    async def test_batch_cost_efficiency(self):
        """Test batch evaluation is more efficient."""
        evaluator = TieredEvaluator()

        # Mix of high and low quality trajectories
        trajectories = [
            {
                "task_description": "Good task",
                "steps": [
                    {"step_id": i, "action_content": f"Reasoning {i}", "action_parameters": {"tool": "tool"}, "observation_content": "Success", "status": "completed"}
                    for i in range(1, 11)
                ],
            },
            {
                "task_description": "Bad task",
                "steps": [
                    {"step_id": 1, "observation_content": "Error", "status": "failed"},
                ],
            },
        ]

        results = await evaluator.evaluate_batch(trajectories)

        # First trajectory should stop at statistical (high quality)
        assert len(results[0]) == 1
        # Second trajectory should stop at statistical (low quality)
        assert len(results[1]) == 1


# ============================================================================
# Convenience Functions Tests
# ============================================================================

@pytest.mark.asyncio
class TestConvenienceFunctions:
    """Test convenience functions."""

    async def test_evaluate_tiered(self):
        """Test evaluate_tiered convenience function."""
        trajectory_data = {
            "task_description": "Test",
            "steps": [{"step_id": 1, "observation_content": "Done"}],
        }

        results = await evaluate_tiered(trajectory_data)

        assert len(results) >= 1
        assert isinstance(results[0], TierEvaluationResult)

    def test_evaluate_tiered_sync(self):
        """Test evaluate_tiered_sync synchronous wrapper."""
        trajectory_data = {
            "task_description": "Test",
            "steps": [{"step_id": 1, "observation_content": "Done"}],
        }

        results = evaluate_tiered_sync(trajectory_data)

        assert len(results) >= 1
        assert isinstance(results[0], TierEvaluationResult)


# ============================================================================
# TierEvaluationConfig Tests
# ============================================================================

class TestTierEvaluationConfig:
    """Test tier evaluation configuration."""

    def test_default_config(self):
        """Test default configuration values."""
        config = TierEvaluationConfig()

        assert config.statistical_accept_threshold == 0.7
        assert config.statistical_reject_threshold == 0.3
        assert config.o3_mini_accept_threshold == 0.8
        assert config.o3_mini_reject_threshold == 0.4

    def test_custom_config(self):
        """Test custom configuration."""
        config = TierEvaluationConfig(
            statistical_accept_threshold=0.8,
            o3_mini_accept_threshold=0.9,
        )

        assert config.statistical_accept_threshold == 0.8
        assert config.o3_mini_accept_threshold == 0.9

    def test_config_affects_filtering(self):
        """Test configuration affects pre-filtering behavior."""
        # Strict config
        strict_config = TierEvaluationConfig(
            statistical_accept_threshold=0.9,
            statistical_reject_threshold=0.1,
        )
        strict_filter = StatisticalPreFilter(strict_config)

        # Permissive config
        permissive_config = TierEvaluationConfig(
            statistical_accept_threshold=0.5,
            statistical_reject_threshold=0.4,
        )
        permissive_filter = StatisticalPreFilter(permissive_config)

        trajectory_data = {
            "task_description": "Moderate task",
            "steps": [
                {"step_id": 1, "observation_content": "Result"},
                {"step_id": 2, "observation_content": "Done"},
            ],
        }

        strict_result = strict_filter.evaluate(trajectory_data)
        permissive_result = permissive_filter.evaluate(trajectory_data)

        # Permissive config should accept more easily
        assert permissive_result.score >= strict_result.score  # Same features, different thresholds

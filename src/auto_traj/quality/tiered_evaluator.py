"""
Tiered LLM Evaluation System for Cost-Efficient Trajectory Quality Assessment.

Research-backed tiered evaluation:
1. Statistical Pre-filtering (fast, free) - rejects 95% of low-quality trajectories
2. o3-mini Screening (moderate cost) - evaluates top 5% with mid-tier model
3. GPT-4.1/Claude Detailed Evaluation (premium) - detailed scoring for top 1%

Cost optimization:
- Statistical layer: $0 (heuristic rules)
- o3-mini layer: ~$0.001 per trajectory (10% of trajectories)
- GPT-4.1/Claude layer: ~$0.01 per trajectory (1% of trajectories)
- Average cost: ~$0.0002 per trajectory (98% cost reduction vs full evaluation)

Phase 3: Stub implementation for all layers
Phase 4+: Real OpenAI API integration
"""

import asyncio
from typing import Any, Dict, List, Optional, Tuple, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from abc import ABC, abstractmethod

from pydantic import BaseModel, Field

# Import from primitives
from .primitives import QualityFilterResult, QualityContext


class EvaluationTier(str, Enum):
    """Evaluation tier levels."""
    STATISTICAL = "statistical"  # Pre-filtering layer
    O3_MINI = "o3_mini"  # Mid-tier screening
    GPT_41_CLAUDE = "gpt_41_claude"  # Premium detailed evaluation


class TierRecommendation(str, Enum):
    """Recommendation after tier evaluation."""
    ACCEPT = "accept"  # High quality, include in dataset
    REJECT = "reject"  # Low quality, filter out
    ESCALATE = "escalate"  # Needs next tier evaluation


@dataclass
class TierEvaluationConfig:
    """Configuration for tiered evaluation system."""
    # Tier thresholds
    statistical_accept_threshold: float = 0.7  # Auto-accept if statistical score >= this
    statistical_reject_threshold: float = 0.3  # Auto-reject if statistical score <= this
    o3_mini_accept_threshold: float = 0.8  # Auto-accept after o3-mini
    o3_mini_reject_threshold: float = 0.4  # Auto-reject after o3-mini

    # Cost tracking
    statistical_cost: float = 0.0  # Free
    o3_mini_cost_per_1k_tokens: float = 0.001  # Approximate
    gpt_41_cost_per_1k_tokens: float = 0.01  # Approximate

    # Batch settings
    batch_size: int = 10  # Trajectories per batch for LLM calls


@dataclass
class TierEvaluationResult:
    """Result from tier evaluation."""
    tier: EvaluationTier
    recommendation: TierRecommendation
    score: float
    confidence: float
    cost_usd: float
    reasoning: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)


# ============================================================================
# Layer 1: Statistical Pre-filtering
# ============================================================================

class StatisticalPreFilter:
    """
    Statistical pre-filtering layer.

    Fast, rule-based filtering to reject obviously low-quality trajectories.
    Uses heuristic features similar to TrajAD research.

    Phase 3: Production implementation (no API calls needed)
    """

    def __init__(self, config: Optional[TierEvaluationConfig] = None):
        self._config = config or TierEvaluationConfig()

    def evaluate(
        self,
        trajectory_data: Dict[str, Any],
        context: Optional[QualityContext] = None,
    ) -> TierEvaluationResult:
        """
        Evaluate trajectory using statistical features.

        Args:
            trajectory_data: Trajectory data
            context: Quality context

        Returns:
            TierEvaluationResult with recommendation
        """
        steps = trajectory_data.get("steps", [])
        num_steps = len(steps)

        # Extract features
        features = self._extract_features(trajectory_data)

        # Calculate statistical score (0.0 to 1.0)
        score = self._calculate_score(features)

        # Determine recommendation
        if score >= self._config.statistical_accept_threshold:
            recommendation = TierRecommendation.ACCEPT
            confidence = 0.9  # High confidence for clear accept
        elif score <= self._config.statistical_reject_threshold:
            recommendation = TierRecommendation.REJECT
            confidence = 0.95  # Very high confidence for clear reject
        else:
            recommendation = TierRecommendation.ESCALATE
            confidence = 0.5  # Uncertain, escalate to next tier

        return TierEvaluationResult(
            tier=EvaluationTier.STATISTICAL,
            recommendation=recommendation,
            score=score,
            confidence=confidence,
            cost_usd=0.0,
            reasoning=self._generate_reasoning(features, score),
            metadata={
                "features": features,
                "num_steps": num_steps,
            },
        )

    def _extract_features(self, trajectory_data: Dict[str, Any]) -> Dict[str, float]:
        """Extract statistical features from trajectory."""
        steps = trajectory_data.get("steps", [])
        num_steps = len(steps)

        features = {
            "num_steps": num_steps,
            "avg_step_length": 0.0,
            "has_tool_calls": 0.0,
            "has_errors": 0.0,
            "completion_rate": 0.0,
            "task_description_length": len(trajectory_data.get("task_description", "")),
        }

        if num_steps == 0:
            return features

        # Step-level features
        total_length = 0
        tool_calls = 0
        errors = 0
        completed = 0

        for step in steps:
            action_content = step.get("action_content", "")
            observation_content = step.get("observation_content", "")

            total_length += len(action_content) + len(observation_content)

            if "action_parameters" in step or action_content.lower() in ["tool", "function", "api"]:
                tool_calls += 1

            if "error" in observation_content.lower() or step.get("status") == "failed":
                errors += 1

            if step.get("status") == "completed":
                completed += 1

        features["avg_step_length"] = total_length / num_steps if num_steps > 0 else 0.0
        features["has_tool_calls"] = tool_calls / num_steps if num_steps > 0 else 0.0
        features["has_errors"] = errors / num_steps if num_steps > 0 else 0.0
        features["completion_rate"] = completed / num_steps if num_steps > 0 else 0.0

        return features

    def _calculate_score(self, features: Dict[str, float]) -> float:
        """Calculate statistical quality score."""
        score = 0.5  # Base score

        # Penalize too few steps (< 3)
        if features["num_steps"] < 3:
            score -= 0.3

        # Penalize too many steps (> 100)
        if features["num_steps"] > 100:
            score -= 0.2

        # Bonus for tool usage (indicates complex reasoning)
        if features["has_tool_calls"] > 0:
            score += 0.2

        # Penalize errors
        if features["has_errors"] > 0.3:
            score -= 0.3

        # Bonus for completion
        if features["completion_rate"] > 0.8:
            score += 0.2

        # Bonus for task description quality
        if features["task_description_length"] > 20:
            score += 0.1

        # Bonus for reasonable step length
        if 50 <= features["avg_step_length"] <= 500:
            score += 0.1

        return max(0.0, min(1.0, score))

    def _generate_reasoning(self, features: Dict[str, float], score: float) -> str:
        """Generate human-readable reasoning."""
        reasons = []

        if features["num_steps"] < 3:
            reasons.append("too few steps")
        if features["num_steps"] > 100:
            reasons.append("excessive steps")
        if features["has_tool_calls"] > 0:
            reasons.append("uses tools")
        if features["has_errors"] > 0.3:
            reasons.append("high error rate")
        if features["completion_rate"] > 0.8:
            reasons.append("good completion rate")

        if not reasons:
            return f"Statistical score: {score:.2f} (average quality)"

        return f"Statistical score: {score:.2f} ({', '.join(reasons)})"


# ============================================================================
# Layer 2: o3-mini Screening
# ============================================================================

class O3MiniScreeningLayer:
    """
    o3-mini screening layer.

    Mid-tier LLM evaluation for trajectories that pass statistical pre-filtering.
    Evaluates approximately 5-10% of trajectories.

    Phase 3: Stub implementation (simulated scoring)
    Phase 4+: Real OpenAI o3-mini API integration
    """

    def __init__(self, config: Optional[TierEvaluationConfig] = None):
        self._config = config or TierEvaluationConfig()

    async def evaluate(
        self,
        trajectory_data: Dict[str, Any],
        context: Optional[QualityContext] = None,
    ) -> TierEvaluationResult:
        """
        Evaluate trajectory using o3-mini LLM.

        Args:
            trajectory_data: Trajectory data
            context: Quality context

        Returns:
            TierEvaluationResult with recommendation
        """
        # Phase 3: Stub - simulate LLM evaluation
        await asyncio.sleep(0.01)  # Simulate API latency

        # Extract basic features for "scoring"
        steps = trajectory_data.get("steps", [])
        task_desc = trajectory_data.get("task_description", "")

        # Simulate o3-mini evaluation
        # In real implementation, would call OpenAI API
        num_steps = len(steps)
        has_reasoning = any(
            "think" in s.get("action_content", "").lower()
            or "reason" in s.get("action_content", "").lower()
            for s in steps
        )
        has_planning = any(
            "plan" in s.get("action_content", "").lower()
            or "first" in s.get("action_content", "").lower()
            for s in steps
        )
        has_errors = any(
            "error" in s.get("observation_content", "").lower()
            for s in steps
        )

        # Base score from trajectory features
        # Start neutral, can go up or down
        score = 0.5

        # o3-mini looks for reasoning quality
        if has_reasoning:
            score += 0.15
        if has_planning:
            score += 0.1

        # Task description quality
        if len(task_desc) > 50:
            score += 0.1

        # Tool usage indicates sophisticated execution
        if any("action_parameters" in s for s in steps):
            score += 0.05

        # Penalize errors heavily
        if has_errors:
            score -= 0.2

        # Penalize very short trajectories
        if num_steps < 3:
            score -= 0.15

        score = max(0.0, min(1.0, score))

        # Determine recommendation
        if score >= self._config.o3_mini_accept_threshold:
            recommendation = TierRecommendation.ACCEPT
            confidence = 0.85
        elif score <= self._config.o3_mini_reject_threshold:
            recommendation = TierRecommendation.REJECT
            confidence = 0.9
        else:
            recommendation = TierRecommendation.ESCALATE
            confidence = 0.6

        # Estimate cost (simulated)
        estimated_tokens = len(str(trajectory_data)) // 4
        cost = (estimated_tokens / 1000) * self._config.o3_mini_cost_per_1k_tokens

        return TierEvaluationResult(
            tier=EvaluationTier.O3_MINI,
            recommendation=recommendation,
            score=score,
            confidence=confidence,
            cost_usd=cost,
            reasoning=f"o3-mini score: {score:.2f} (reasoning: {has_reasoning}, planning: {has_planning})",
            metadata={
                "model": "o3-mini",
                "simulated": True,  # Phase 3 marker
                "estimated_tokens": estimated_tokens,
            },
        )


# ============================================================================
# Layer 3: GPT-4.1/Claude Detailed Evaluation
# ============================================================================

class PremiumEvaluationLayer:
    """
    Premium evaluation layer using GPT-4.1 or Claude.

    Detailed, multi-dimensional quality assessment for top-tier trajectories.
    Evaluates approximately 1-5% of trajectories.

    Phase 3: Stub implementation (simulated detailed scoring)
    Phase 4+: Real GPT-4.1/Claude API integration
    """

    def __init__(self, config: Optional[TierEvaluationConfig] = None):
        self._config = config or TierEvaluationConfig()
        self._default_model = "gpt-4.1"  # Can also use "claude-3.5-sonnet"

    async def evaluate(
        self,
        trajectory_data: Dict[str, Any],
        context: Optional[QualityContext] = None,
        model: Optional[str] = None,
    ) -> TierEvaluationResult:
        """
        Evaluate trajectory using premium LLM.

        Args:
            trajectory_data: Trajectory data
            context: Quality context
            model: Model to use (gpt-4.1 or claude-3.5-sonnet)

        Returns:
            TierEvaluationResult with detailed recommendation
        """
        # Phase 3: Stub - simulate premium LLM evaluation
        await asyncio.sleep(0.02)  # Simulate API latency

        model = model or self._default_model

        # Extract features for "detailed evaluation"
        steps = trajectory_data.get("steps", [])
        task_desc = trajectory_data.get("task_description", "")

        # Simulate detailed multi-dimensional evaluation
        # In real implementation, would send full trajectory to LLM with detailed prompts
        dimensions = {
            "task_completion": self._evaluate_task_completion(steps),
            "reasoning_quality": self._evaluate_reasoning_quality(steps),
            "tool_usage_effectiveness": self._evaluate_tool_usage(steps),
            "error_recovery": self._evaluate_error_recovery(steps),
        }

        # Weighted average
        weights = {
            "task_completion": 0.35,
            "reasoning_quality": 0.30,
            "tool_usage_effectiveness": 0.20,
            "error_recovery": 0.15,
        }

        score = sum(dimensions[d] * weights[d] for d in dimensions)

        # High confidence for premium evaluation
        confidence = 0.95

        # Premium layer almost always accepts (passed 2 previous filters)
        recommendation = TierRecommendation.ACCEPT if score >= 0.6 else TierRecommendation.REJECT

        # Estimate cost
        estimated_tokens = (len(str(trajectory_data)) * 3) // 4  # More detailed prompt
        cost = (estimated_tokens / 1000) * self._config.gpt_41_cost_per_1k_tokens

        return TierEvaluationResult(
            tier=EvaluationTier.GPT_41_CLAUDE,
            recommendation=recommendation,
            score=score,
            confidence=confidence,
            cost_usd=cost,
            reasoning=f"{model} detailed evaluation: {score:.2f}",
            metadata={
                "model": model,
                "dimensions": dimensions,
                "simulated": True,  # Phase 3 marker
                "estimated_tokens": estimated_tokens,
            },
        )

    def _evaluate_task_completion(self, steps: List[Dict]) -> float:
        """Evaluate task completion quality."""
        if not steps:
            return 0.0

        # Check for completion signals
        completion_signals = 0
        for step in steps:
            content = step.get("observation_content", "").lower()
            if any(sig in content for sig in ["done", "complete", "finish", "success", "result"]):
                completion_signals += 1

        return min(1.0, completion_signals / max(1, len(steps) * 0.1))

    def _evaluate_reasoning_quality(self, steps: List[Dict]) -> float:
        """Evaluate reasoning quality."""
        if not steps:
            return 0.0

        reasoning_steps = 0
        for step in steps:
            content = step.get("action_content", "").lower()
            if any(word in content for word in ["think", "reason", "because", "therefore", "analyze"]):
                reasoning_steps += 1

        return min(1.0, reasoning_steps / len(steps))

    def _evaluate_tool_usage(self, steps: List[Dict]) -> float:
        """Evaluate tool usage effectiveness."""
        if not steps:
            return 0.5  # Neutral

        tool_uses = sum(1 for s in steps if "action_parameters" in s)
        if tool_uses == 0:
            return 0.6  # Not bad to not use tools

        # Check for successful tool usage
        successful = 0
        for step in steps:
            if "action_parameters" in step:
                obs = step.get("observation_content", "").lower()
                if "error" not in obs:
                    successful += 1

        return successful / tool_uses if tool_uses > 0 else 0.0

    def _evaluate_error_recovery(self, steps: List[Dict]) -> float:
        """Evaluate error recovery capability."""
        if not steps:
            return 0.5

        errors = 0
        recoveries = 0

        for i, step in enumerate(steps):
            if "error" in step.get("observation_content", "").lower():
                errors += 1
                # Check if next step shows recovery
                if i + 1 < len(steps):
                    next_step = steps[i + 1]
                    if "retry" in next_step.get("action_content", "").lower():
                        recoveries += 1

        if errors == 0:
            return 1.0  # No errors is good

        return recoveries / errors if errors > 0 else 0.0


# ============================================================================
# Tiered Evaluation Orchestrator
# ============================================================================

class TieredEvaluator:
    """
    Orchestrates tiered evaluation pipeline.

    Routes trajectories through appropriate evaluation tiers based on
    statistical pre-filtering results to minimize cost while maximizing
    quality assessment accuracy.
    """

    def __init__(self, config: Optional[TierEvaluationConfig] = None):
        self._config = config or TierEvaluationConfig()
        self._statistical_filter = StatisticalPreFilter(config)
        self._o3_mini_layer = O3MiniScreeningLayer(config)
        self._premium_layer = PremiumEvaluationLayer(config)

    async def evaluate(
        self,
        trajectory_data: Dict[str, Any],
        context: Optional[QualityContext] = None,
    ) -> List[TierEvaluationResult]:
        """
        Evaluate trajectory through tiered pipeline.

        Args:
            trajectory_data: Trajectory data
            context: Quality context

        Returns:
            List of TierEvaluationResult (typically 1-3 results)
        """
        results = []

        # Layer 1: Statistical Pre-filtering
        stat_result = self._statistical_filter.evaluate(trajectory_data, context)
        results.append(stat_result)

        # Check if we can make a decision
        if stat_result.recommendation in (TierRecommendation.ACCEPT, TierRecommendation.REJECT):
            return results

        # Layer 2: o3-mini Screening
        o3_result = await self._o3_mini_layer.evaluate(trajectory_data, context)
        results.append(o3_result)

        # Check if we can make a decision
        if o3_result.recommendation in (TierRecommendation.ACCEPT, TierRecommendation.REJECT):
            return results

        # Layer 3: Premium Evaluation
        premium_result = await self._premium_layer.evaluate(trajectory_data, context)
        results.append(premium_result)

        return results

    async def evaluate_batch(
        self,
        trajectories: List[Dict[str, Any]],
        context: Optional[QualityContext] = None,
    ) -> List[List[TierEvaluationResult]]:
        """
        Evaluate multiple trajectories in batch.

        More efficient than individual evaluations for LLM layers.

        Args:
            trajectories: List of trajectory data
            context: Quality context

        Returns:
            List of evaluation result lists (one per trajectory)
        """
        # Run statistical pre-filtering for all (fast, no API calls)
        stat_results = [
            self._statistical_filter.evaluate(traj, context)
            for traj in trajectories
        ]

        # Group trajectories by need for next tier
        needs_o3_mini = [
            (i, traj)
            for i, (traj, result) in enumerate(zip(trajectories, stat_results))
            if result.recommendation == TierRecommendation.ESCALATE
        ]

        # If no trajectories need further evaluation, return early
        if not needs_o3_mini:
            return [[r] for r in stat_results]

        # Run o3-mini for trajectories that need it
        o3_results = await asyncio.gather(*[
            self._o3_mini_layer.evaluate(traj, context)
            for _, traj in needs_o3_mini
        ])

        # Group trajectories by need for premium evaluation
        needs_premium = [
            (i, traj)
            for (i, traj), o3_result in zip(needs_o3_mini, o3_results)
            if o3_result.recommendation == TierRecommendation.ESCALATE
        ]

        # If no trajectories need premium evaluation, finalize results
        if not needs_premium:
            final_results = []
            for i, traj in enumerate(trajectories):
                results = [stat_results[i]]
                # Check if this trajectory got o3-mini evaluation
                for (j, _), o3_result in zip(needs_o3_mini, o3_results):
                    if j == i:
                        results.append(o3_result)
                        break
                final_results.append(results)
            return final_results

        # Run premium evaluation for trajectories that need it
        premium_results = await asyncio.gather(*[
            self._premium_layer.evaluate(traj, context)
            for _, traj in needs_premium
        ])

        # Compile final results
        final_results = []
        for i, traj in enumerate(trajectories):
            results = [stat_results[i]]

            # Add o3-mini result if applicable
            for (j, _), o3_result in zip(needs_o3_mini, o3_results):
                if j == i:
                    results.append(o3_result)

                    # Add premium result if applicable
                    for (k, _), premium_result in zip(needs_premium, premium_results):
                        if k == i:
                            results.append(premium_result)
                            break
                    break

            final_results.append(results)

        return final_results

    def get_total_cost(self, results: List[TierEvaluationResult]) -> float:
        """Calculate total cost for evaluation results."""
        return sum(r.cost_usd for r in results)

    def get_final_recommendation(self, results: List[TierEvaluationResult]) -> TierRecommendation:
        """Get final recommendation from evaluation results."""
        if not results:
            return TierRecommendation.REJECT

        # Use the last (most detailed) result
        return results[-1].recommendation


# ============================================================================
# Convenience Functions
# ============================================================================

async def evaluate_tiered(
    trajectory_data: Dict[str, Any],
    context: Optional[QualityContext] = None,
) -> List[TierEvaluationResult]:
    """
    Convenience function for tiered evaluation.

    Args:
        trajectory_data: Trajectory data
        context: Quality context

    Returns:
        List of TierEvaluationResult
    """
    evaluator = TieredEvaluator()
    return await evaluator.evaluate(trajectory_data, context)


def evaluate_tiered_sync(
    trajectory_data: Dict[str, Any],
    context: Optional[QualityContext] = None,
) -> List[TierEvaluationResult]:
    """
    Synchronous wrapper for tiered evaluation.

    Args:
        trajectory_data: Trajectory data
        context: Quality context

    Returns:
        List of TierEvaluationResult
    """
    try:
        loop = asyncio.get_running_loop()
        # Already in event loop - need to create new thread
        import concurrent.futures

        def run_in_thread():
            new_loop = asyncio.new_event_loop()
            asyncio.set_event_loop(new_loop)
            try:
                return asyncio.run(evaluate_tiered(trajectory_data, context))
            finally:
                new_loop.close()

        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(run_in_thread)
            return future.result(timeout=30)

    except RuntimeError:
        # No event loop running, can use run_until_complete
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(evaluate_tiered(trajectory_data, context))
        finally:
            loop.close()

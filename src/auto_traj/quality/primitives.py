"""
Atomic Quality Primitives for Trajectory Filtering.

Agent-native architecture: These primitives are designed to be composed
dynamically via prompts or used in traditional pipelines.

Primitives:
- validate_schema() - ATIF v1.6 validation
- detect_anomalies() - Statistical anomaly detection
- score_with_llm() - LLM-as-judge quality scoring
- apply_reward_model() - Reward model scoring
- redact_pii() - Privacy filtering (from Phase 2)
"""

import asyncio
import json
from typing import Any, Dict, List, Optional, Tuple, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from abc import ABC, abstractmethod

from pydantic import BaseModel, ValidationError

# Import ATIF schema from Phase 1
from auto_traj.trajectory.schemas.atif_v16 import ATIFTrajectory


class QualityFilterResult(BaseModel):
    """Result from applying a quality filter."""
    filter_name: str
    passed: bool
    score: Optional[float] = None  # 0.0 to 1.0
    reason: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)


class PrimitiveType(str, Enum):
    """Types of quality primitives."""
    VALIDATOR = "validator"
    ANOMALY_DETECTOR = "anomaly_detector"
    LLM_SCORER = "llm_scorer"
    REWARD_MODEL = "reward_model"
    PRIVACY_FILTER = "privacy_filter"


@dataclass
class QualityContext:
    """Context shared across quality primitives."""
    trajectory_id: str
    agent_id: str
    environment_type: str
    filtering_mode: str = "standard"  # standard, aggressive, permissive
    cost_budget: Optional[float] = None  # For LLM calls
    metadata: Dict[str, Any] = field(default_factory=dict)


# ============================================================================
# Primitive 1: Schema Validation
# ============================================================================

def validate_schema(
    trajectory_data: Dict[str, Any],
    context: Optional[QualityContext] = None,
) -> QualityFilterResult:
    """
    Validate trajectory against ATIF v1.6 schema.

    Args:
        trajectory_data: Raw trajectory data
        context: Quality context

    Returns:
        QualityFilterResult with validation outcome
    """
    try:
        # Parse with Pydantic for strict validation
        trajectory = ATIFTrajectory.model_validate(trajectory_data)

        return QualityFilterResult(
            filter_name="validate_schema",
            passed=True,
            score=1.0,
            reason="Schema validation passed",
            metadata={
                "trajectory_id": trajectory.trajectory_id,
                "total_steps": len(trajectory.steps),
                "validation_errors": [],
            },
        )

    except ValidationError as e:
        # Extract error details
        errors = []
        for error in e.errors():
            loc = " -> ".join(str(part) for part in error["loc"])
            errors.append(f"{loc}: {error['msg']}")

        return QualityFilterResult(
            filter_name="validate_schema",
            passed=False,
            score=0.0,
            reason=f"Schema validation failed: {len(errors)} errors",
            metadata={
                "validation_errors": errors,
                "error_count": len(errors),
            },
        )
    except Exception as e:
        return QualityFilterResult(
            filter_name="validate_schema",
            passed=False,
            score=0.0,
            reason=f"Unexpected error: {str(e)}",
            metadata={"error_type": type(e).__name__},
        )


# ============================================================================
# Primitive 2: Anomaly Detection
# ============================================================================

@dataclass
class AnomalyDetectionConfig:
    """Configuration for anomaly detection."""
    min_steps: int = 3  # Minimum expected steps
    max_steps: int = 1000  # Maximum expected steps
    min_duration_seconds: float = 1.0  # Minimum trajectory duration
    max_duration_seconds: float = 3600.0  # Maximum trajectory duration
    max_empty_steps_ratio: float = 0.5  # Max ratio of empty observations


class StatisticalAnomalyDetector:
    """
    Detect statistical anomalies in trajectory data.

    Uses heuristic rules to flag suspicious trajectories.
    """

    def __init__(self, config: Optional[AnomalyDetectionConfig] = None):
        self._config = config or AnomalyDetectionConfig()

    def detect(
        self,
        trajectory_data: Dict[str, Any],
        context: Optional[QualityContext] = None,
    ) -> QualityFilterResult:
        """
        Detect anomalies in trajectory.

        Args:
            trajectory_data: Trajectory data
            context: Quality context

        Returns:
            QualityFilterResult with anomaly detection outcome
        """
        anomalies = []
        score = 1.0

        # Extract trajectory info
        steps = trajectory_data.get("steps", [])
        num_steps = len(steps)

        # Check 1: Too few steps
        if num_steps < self._config.min_steps:
            anomalies.append(f"Too few steps: {num_steps} < {self._config.min_steps}")
            score -= 0.3

        # Check 2: Too many steps
        if num_steps >= self._config.max_steps:
            anomalies.append(f"Too many steps: {num_steps} >= {self._config.max_steps}")
            score -= 0.2

        # Check 3: Empty observations
        empty_steps = 0
        for step in steps:
            obs_content = step.get("observation_content", "")
            if not obs_content or obs_content.strip() == "":
                empty_steps += 1

        empty_ratio = empty_steps / num_steps if num_steps > 0 else 0
        if empty_ratio > self._config.max_empty_steps_ratio:
            anomalies.append(f"High empty observation ratio: {empty_ratio:.1%}")
            score -= 0.3

        # Check 4: Duration (if timestamps available)
        # This would require parsing step timestamps
        # For now, skip as not all trajectories have timestamps

        # Normalize score
        score = max(0.0, min(1.0, score))

        return QualityFilterResult(
            filter_name="detect_anomalies",
            passed=len(anomalies) == 0,
            score=score,
            reason=f"Found {len(anomalies)} anomalies" if anomalies else "No anomalies detected",
            metadata={
                "anomalies": anomalies,
                "num_steps": num_steps,
                "empty_ratio": empty_ratio,
            },
        )


def detect_anomalies(
    trajectory_data: Dict[str, Any],
    context: Optional[QualityContext] = None,
) -> QualityFilterResult:
    """
    Convenience function for anomaly detection.

    Args:
        trajectory_data: Trajectory data
        context: Quality context

    Returns:
        QualityFilterResult with anomaly detection outcome
    """
    detector = StatisticalAnomalyDetector()
    return detector.detect(trajectory_data, context)


# ============================================================================
# Primitive 3: LLM-as-Judge Scoring
# ============================================================================

@dataclass
class LLMScoringConfig:
    """Configuration for LLM-based quality scoring."""
    model: str = "gpt-4o-mini"  # Default model for scoring
    max_tokens: int = 500  # Max tokens for explanation
    temperature: float = 0.0  # Low temperature for consistent scoring
    quality_criteria: List[str] = field(default_factory=lambda: [
        "task_completion",
        "reasoning_quality",
        "tool_usage_effectiveness",
        "error_recovery",
    ])
    cost_per_1k_tokens: float = 0.00015  # Approximate cost


class LLMQualityJudge:
    """
    LLM-as-judge for trajectory quality assessment.

    Phase 3: Stub implementation
    Phase 4+: Real OpenAI API integration
    """

    def __init__(self, config: Optional[LLMScoringConfig] = None):
        self._config = config or LLMScoringConfig()

    async def score(
        self,
        trajectory_data: Dict[str, Any],
        context: Optional[QualityContext] = None,
    ) -> QualityFilterResult:
        """
        Score trajectory quality using LLM.

        Args:
            trajectory_data: Trajectory data
            context: Quality context

        Returns:
            QualityFilterResult with LLM score
        """
        # Phase 3: Stub - simulate LLM evaluation
        await asyncio.sleep(0.01)  # Simulate API call

        # Extract basic info for "scoring"
        steps = trajectory_data.get("steps", [])
        task_desc = trajectory_data.get("task_description", "")

        # Simulate scoring based on heuristics
        # In real implementation, would call LLM API
        num_steps = len(steps)
        has_tool_calls = any(
            "action_parameters" in s
            or "action_content" in s
            for s in steps
        )

        # Base score from step count and tool usage
        score = 0.5

        # More steps typically indicate more complex reasoning
        if 5 <= num_steps <= 20:
            score += 0.2
        elif num_steps > 20:
            score -= 0.1  # Too many steps might indicate inefficiency

        # Tool usage is good sign
        if has_tool_calls:
            score += 0.2

        # Task description quality
        if len(task_desc) > 20:
            score += 0.1

        # Normalize
        score = max(0.0, min(1.0, score))

        return QualityFilterResult(
            filter_name="score_with_llm",
            passed=score >= 0.5,  # Pass threshold
            score=score,
            reason=f"LLM quality score: {score:.2f}",
            metadata={
                "model": self._config.model,
                "criteria": self._config.quality_criteria,
                "simulated": True,  # Phase 3 marker
            },
        )


def score_with_llm(
    trajectory_data: Dict[str, Any],
    context: Optional[QualityContext] = None,
) -> QualityFilterResult:
    """
    Convenience function for LLM scoring.

    Note: This is async in real implementation.
    Uses synchronous wrapper for compatibility.

    Args:
        trajectory_data: Trajectory data
        context: Quality context

    Returns:
        QualityFilterResult with LLM score (sync wrapper)
    """
    judge = LLMQualityJudge()

    # Check if we're already in an event loop (pytest-asyncio)
    try:
        loop = asyncio.get_running_loop()
        # Already in event loop - need to create new thread
        import concurrent.futures
        import threading

        def run_in_thread():
            new_loop = asyncio.new_event_loop()
            asyncio.set_event_loop(new_loop)
            try:
                return asyncio.run(judge.score(trajectory_data, context))
            finally:
                new_loop.close()

        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(run_in_thread)
            return future.result(timeout=10)

    except RuntimeError:
        # No event loop running, can use run_until_complete
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(judge.score(trajectory_data, context))
        finally:
            loop.close()


# ============================================================================
# Primitive 4: Reward Model Scoring
# ============================================================================

@dataclass
class RewardModelConfig:
    """Configuration for reward model scoring."""
    model_path: str = "models/reward_model.pt"
    input_features: List[str] = field(default_factory=lambda: [
        "task_success",
        "step_efficiency",
        "tool_accuracy",
        "error_rate",
    ])


class RewardModelScorer:
    """
    Reward model for trajectory quality prediction.

    Phase 3: Stub implementation
    Phase 4+: Real PyTorch model integration
    """

    def __init__(self, config: Optional[RewardModelConfig] = None):
        self._config = config or RewardModelConfig()
        self._model_loaded = False

    def load_model(self) -> None:
        """Load reward model from disk."""
        # Phase 3: Stub - model loading
        self._model_loaded = True

    def score(
        self,
        trajectory_data: Dict[str, Any],
        context: Optional[QualityContext] = None,
    ) -> QualityFilterResult:
        """
        Score trajectory using reward model.

        Args:
            trajectory_data: Trajectory data
            context: Quality context

        Returns:
            QualityFilterResult with reward model score
        """
        if not self._model_loaded:
            self.load_model()

        # Phase 3: Stub - simulate reward model scoring
        # Extract features for "prediction"
        steps = trajectory_data.get("steps", [])

        # Feature: task success (no failures)
        has_failures = any(
            s.get("status") == "failed"
            or "error" in s.get("observation_content", "").lower()
            for s in steps
        )

        # Feature: step efficiency (more steps = lower efficiency)
        num_steps = len(steps)
        efficiency_score = max(0.0, 1.0 - (num_steps - 5) / 50.0)

        # Feature: completion (has final result)
        has_final_result = any(
            "done" in s.get("observation_content", "").lower()
            or "completed" in s.get("observation_content", "").lower()
            for s in steps
        )

        # Simple linear combination
        # Base score depends on failures
        if has_failures:
            # Heavy penalty for failures
            score = 0.2 + 0.2 * efficiency_score
        else:
            # Full scoring for successful trajectories
            score = 0.4 + 0.3 * efficiency_score

        if has_final_result:
            score += 0.2

        score = max(0.0, min(1.0, score))

        return QualityFilterResult(
            filter_name="apply_reward_model",
            passed=score >= 0.5,
            score=score,
            reason=f"Reward model score: {score:.2f}",
            metadata={
                "model_features": self._config.input_features,
                "has_failures": has_failures,
                "efficiency_score": efficiency_score,
                "has_final_result": has_final_result,
                "simulated": True,  # Phase 3 marker
            },
        )


def apply_reward_model(
    trajectory_data: Dict[str, Any],
    context: Optional[QualityContext] = None,
) -> QualityFilterResult:
    """
    Convenience function for reward model scoring.

    Args:
        trajectory_data: Trajectory data
        context: Quality context

    Returns:
        QualityFilterResult with reward model score
    """
    scorer = RewardModelScorer()
    return scorer.score(trajectory_data, context)


# ============================================================================
# Primitive 5: Privacy Filtering (reuses Phase 2)
# ============================================================================

def redact_pii(
    trajectory_data: Dict[str, Any],
    context: Optional[QualityContext] = None,
) -> QualityFilterResult:
    """
    Redact PII from trajectory data.

    This primitive wraps the Phase 2 PII scanner.

    Args:
        trajectory_data: Trajectory data (dict)
        context: Quality context

    Returns:
        QualityFilterResult with redaction outcome
    """
    try:
        # Import from Phase 2
        from auto_traj.security.pii_scanner import TrajectoryDataScanner
        from auto_traj.security.pii_scanner import SensitivityLevel

        scanner = TrajectoryDataScanner()
        scan_result = scanner.scan_trajectory_dict(trajectory_data)

        # Check for HIGH or CRITICAL sensitivity leaks
        has_sensitive_leaks = any(
            leak.sensitivity in (SensitivityLevel.HIGH, SensitivityLevel.CRITICAL)
            for leak in scan_result.leaks
        )

        if has_sensitive_leaks:
            # Redact the data
            redacted = scanner.redact_trajectory_dict(trajectory_data.copy())

            return QualityFilterResult(
                filter_name="redact_pii",
                passed=True,  # Redaction successful
                score=1.0,
                reason=f"Redacted {len(scan_result.leaks)} PII/secrets",
                metadata={
                    "leaks_found": len(scan_result.leaks),
                    "leak_summary": scan_result.get_summary(),
                    "redacted": redacted,
                },
            )
        else:
            return QualityFilterResult(
                filter_name="redact_pii",
                passed=True,
                score=1.0,
                reason="No PII/secrets found",
                metadata={
                    "leaks_found": 0,
                },
            )

    except Exception as e:
        return QualityFilterResult(
            filter_name="redact_pii",
            passed=False,
            score=0.0,
            reason=f"Redaction error: {str(e)}",
            metadata={
                "error_type": type(e).__name__,
            },
        )


# ============================================================================
# Pipeline Composition
# ============================================================================

class QualityPipeline:
    """
    Composable quality pipeline.

    Can be constructed dynamically by agents or used traditionally.
    """

    def __init__(self, primitives: Optional[List[Callable]] = None):
        self._primitives = primitives or []
        self._results: List[QualityFilterResult] = []

    def add_primitive(self, primitive: Callable) -> "QualityPipeline":
        """Add a primitive to the pipeline."""
        self._primitives.append(primitive)
        return self

    def remove_primitive(self, filter_name: str) -> "QualityPipeline":
        """Remove a primitive by name."""
        self._primitives = [
            p for p in self._primitives
            if getattr(p, "__name__", p.__class__.__name__) != filter_name
        ]
        return self

    async def execute(
        self,
        trajectory_data: Dict[str, Any],
        context: Optional[QualityContext] = None,
    ) -> List[QualityFilterResult]:
        """
        Execute all primitives in sequence.

        Args:
            trajectory_data: Trajectory data
            context: Quality context

        Returns:
            List of results from each primitive
        """
        self._results.clear()

        for primitive in self._primitives:
            try:
                result = primitive(trajectory_data, context)
                self._results.append(result)

                # Early stop if critical failure
                if not result.passed and result.filter_name == "validate_schema":
                    # Schema validation is critical
                    break

            except Exception as e:
                # Log error and continue
                self._results.append(
                    QualityFilterResult(
                        filter_name=getattr(primitive, "__name__", "unknown"),
                        passed=False,
                        score=0.0,
                        reason=f"Primitive error: {str(e)}",
                        metadata={"error_type": type(e).__name__},
                    )
                )

        return self._results

    def get_summary(self) -> Dict[str, Any]:
        """Get summary of pipeline execution."""
        if not self._results:
            return {"status": "not_executed"}

        passed = sum(1 for r in self._results if r.passed)
        total = len(self._results)

        avg_score = sum(r.score for r in self._results if r.score is not None) / total

        return {
            "total_primitives": total,
            "passed": passed,
            "failed": total - passed,
            "pass_rate": passed / total if total > 0 else 0,
            "average_score": avg_score,
            "overall_passed": all(r.passed for r in self._results if r.filter_name != "redact_pii"),
        }


# ============================================================================
# Preset Pipelines
# ============================================================================

def create_standard_pipeline() -> QualityPipeline:
    """Create standard quality pipeline."""
    return QualityPipeline([
        validate_schema,
        detect_anomalies,
        # LLM scoring is expensive, skip for standard
        apply_reward_model,
        redact_pii,
    ])


def create_rigorous_pipeline() -> QualityPipeline:
    """Create rigorous pipeline with LLM evaluation."""
    return QualityPipeline([
        validate_schema,
        detect_anomalies,
        score_with_llm,
        apply_reward_model,
        redact_pii,
    ])


def create_fast_pipeline() -> QualityPipeline:
    """Create fast pipeline for pre-filtering."""
    return QualityPipeline([
        validate_schema,
        detect_anomalies,
        # Skip expensive operations
    ])

"""Tests for quality filtering primitives."""

import pytest
from datetime import datetime

# Need to add the src path to import from the worktree
import sys
sys.path.insert(0, '/private/tmp/MedSociety/auto-traj/.worktrees/feat/phase3-data-refinement/src')

from auto_traj.quality.primitives import (
    QualityFilterResult,
    QualityContext,
    AnomalyDetectionConfig,
    StatisticalAnomalyDetector,
    LLMScoringConfig,
    LLMQualityJudge,
    RewardModelConfig,
    RewardModelScorer,
    validate_schema,
    detect_anomalies,
    score_with_llm,
    apply_reward_model,
    redact_pii,
    QualityPipeline,
    create_standard_pipeline,
    create_rigorous_pipeline,
    create_fast_pipeline,
)


# ============================================================================
# validate_schema Tests
# ============================================================================

class TestValidateSchema:
    """Test schema validation primitive."""

    def test_valid_trajectory(self):
        """Test validation with valid trajectory."""
        from datetime import datetime
        from auto_traj.trajectory.schemas.atif_v16 import StepStatus

        now = datetime.utcnow()
        trajectory_data = {
            "schema_version": "1.6",
            "trajectory_id": "test-traj-1",
            "agent_id": "test-agent",
            "agent_framework": "langchain",
            "task_description": "Test task",
            "environment_type": "local",
            "start_time": now,  # Use datetime object, not ISO string
            "steps": [
                {
                    "step_id": 1,
                    "timestamp": now,  # Use datetime object
                    "status": StepStatus.COMPLETED,  # Use enum value
                    "action_type": "thought",
                    "action_content": "Thinking",
                    "observation_type": "result",
                    "observation_content": "Done",
                }
            ],
        }

        result = validate_schema(trajectory_data)

        assert result.passed is True
        assert result.score == 1.0
        assert "Schema validation passed" in result.reason

    def test_missing_required_field(self):
        """Test validation with missing required field."""
        trajectory_data = {
            "schema_version": "1.6",
            "trajectory_id": "test-traj-1",
            # Missing agent_id (required)
            "environment_type": "local",
            "task_description": "Test",
            "steps": [],
        }

        result = validate_schema(trajectory_data)

        assert result.passed is False
        assert result.score == 0.0
        assert "validation_errors" in result.metadata

    def test_invalid_step_status(self):
        """Test validation with invalid step status."""
        trajectory_data = {
            "schema_version": "1.6",
            "trajectory_id": "test-traj-1",
            "agent_id": "test-agent",
            "environment_type": "local",
            "task_description": "Test",
            "steps": [
                {
                    "step_id": 1,
                    "timestamp": "2026-03-07T00:00:00Z",
                    "action_type": "thought",
                    "action_content": "Thinking",
                    "observation_type": "text",
                    "observation_content": "Done",
                    "status": "invalid_status",  # Invalid enum
                }
            ],
        }

        result = validate_schema(trajectory_data)

        assert result.passed is False


# ============================================================================
# detect_anomalies Tests
# ============================================================================

class TestDetectAnomalies:
    """Test anomaly detection primitive."""

    def test_normal_trajectory(self):
        """Test anomaly detection with normal trajectory."""
        trajectory_data = {
            "steps": [
                {"step_id": 1, "observation_content": "Result A"},
                {"step_id": 2, "observation_content": "Result B"},
                {"step_id": 3, "observation_content": "Result C"},
                {"step_id": 4, "observation_content": "Result D"},
                {"step_id": 5, "observation_content": "Done"},
            ]
        }

        result = detect_anomalies(trajectory_data)

        assert result.passed is True
        assert result.score >= 0.5
        assert "No anomalies detected" in result.reason

    def test_too_few_steps(self):
        """Test detection of too few steps."""
        trajectory_data = {
            "steps": [
                {"step_id": 1, "observation_content": "Done"},
            ]
        }

        result = detect_anomalies(trajectory_data)

        assert result.passed is False
        assert "Too few steps" in result.metadata["anomalies"][0]

    def test_too_many_steps(self):
        """Test detection of too many steps."""
        trajectory_data = {
            "steps": [
                {"step_id": i, "observation_content": f"Step {i}"}
                for i in range(1, 1001)  # 1000 steps
            ]
        }

        result = detect_anomalies(trajectory_data)

        assert result.passed is False
        assert "Too many steps" in result.metadata["anomalies"][0]

    def test_high_empty_ratio(self):
        """Test detection of high empty observation ratio."""
        trajectory_data = {
            "steps": [
                {"step_id": 1, "observation_content": "Result"},
                {"step_id": 2, "observation_content": ""},  # Empty
                {"step_id": 3, "observation_content": ""},  # Empty
                {"step_id": 4, "observation_content": ""},  # Empty
            ]
        }

        result = detect_anomalies(trajectory_data)

        assert result.passed is False
        assert "High empty observation ratio" in result.metadata["anomalies"][0]

    def test_custom_config(self):
        """Test with custom anomaly detection config."""
        config = AnomalyDetectionConfig(min_steps=10, max_steps=50)
        detector = StatisticalAnomalyDetector(config)

        trajectory_data = {
            "steps": [{"step_id": i} for i in range(1, 8)]  # 8 steps
        }

        result = detector.detect(trajectory_data)

        assert result.passed is False  # 8 < 10
        assert "Too few steps" in result.metadata["anomalies"][0]


# ============================================================================
# score_with_llm Tests
# ============================================================================

@pytest.mark.asyncio
class TestScoreWithLLM:
    """Test LLM scoring primitive."""

    async def test_llm_scoring_stub(self):
        """Test LLM scoring (Phase 3 stub)."""
        trajectory_data = {
            "task_description": "Solve this problem step by step",
            "steps": [
                {"step_id": 1, "action_content": "Let me think...", "action_parameters": {"tool": "calculator"}},
                {"step_id": 2, "observation_content": "The answer is 42"},
            ]
        }

        # score_with_llm is a synchronous wrapper (handles async internally)
        result = score_with_llm(trajectory_data)

        # Phase 3 uses stub scoring
        assert result.score >= 0.0
        assert result.score <= 1.0
        assert "simulated" in result.metadata

    def test_sync_wrapper(self):
        """Test synchronous wrapper convenience function."""
        trajectory_data = {
            "task_description": "Simple task",
            "steps": [
                {"step_id": 1, "observation_content": "Done"},
            ]
        }

        result = score_with_llm(trajectory_data)

        assert isinstance(result, QualityFilterResult)
        assert result.filter_name == "score_with_llm"


# ============================================================================
# apply_reward_model Tests
# ============================================================================

class TestApplyRewardModel:
    """Test reward model scoring primitive."""

    def test_successful_trajectory(self):
        """Test reward model scoring for successful trajectory."""
        trajectory_data = {
            "steps": [
                {"step_id": 1, "observation_content": "Working..."},
                {"step_id": 2, "observation_content": "Almost there..."},
                {"step_id": 3, "observation_content": "Task completed successfully!"},
            ]
        }

        result = apply_reward_model(trajectory_data)

        assert result.passed is True
        assert result.score >= 0.5
        assert "simulated" in result.metadata

    def test_trajectory_with_failures(self):
        """Test reward model scoring for trajectory with failures."""
        trajectory_data = {
            "steps": [
                {"step_id": 1, "observation_content": "Trying..."},
                {"step_id": 2, "status": "failed", "observation_content": "Error occurred"},
            ]
        }

        result = apply_reward_model(trajectory_data)

        assert result.score < 0.5  # Failures lower score
        assert result.metadata["has_failures"] is True

    def test_long_trajectory(self):
        """Test reward model scoring for long trajectory."""
        trajectory_data = {
            "steps": [
                {"step_id": i, "observation_content": f"Step {i}"}
                for i in range(1, 50)  # 49 steps
            ]
        }

        result = apply_reward_model(trajectory_data)

        # Long trajectories get efficiency penalty
        assert "efficiency_score" in result.metadata
        assert result.metadata["efficiency_score"] < 1.0


# ============================================================================
# redact_pii Tests
# ============================================================================

class TestRedactPII:
    """Test PII redaction primitive."""

    def test_trajectory_with_pii(self):
        """Test redaction with PII present."""
        trajectory_data = {
            "trajectory_id": "test-traj",
            "agent_id": "test-agent",
            "task_description": "Email user@example.com for support",
            "steps": [
                {
                    "step_id": 1,
                    "action_content": "Contact user@example.com",
                    "observation_content": "Key: AKIAIOSFODNN7EXAMPLE",
                }
            ],
        }

        result = redact_pii(trajectory_data)

        # Should pass (redaction successful)
        assert result.passed is True
        assert result.metadata["leaks_found"] > 0
        assert "redacted" in result.metadata

    def test_clean_trajectory(self):
        """Test redaction with clean trajectory."""
        trajectory_data = {
            "trajectory_id": "test-traj",
            "agent_id": "test-agent",
            "task_description": "Simple task",
            "steps": [
                {
                    "step_id": 1,
                    "action_content": "Think",
                    "observation_content": "Result",
                }
            ],
        }

        result = redact_pii(trajectory_data)

        assert result.passed is True
        assert result.metadata["leaks_found"] == 0


# ============================================================================
# QualityPipeline Tests
# ============================================================================

class TestQualityPipeline:
    """Test composable quality pipeline."""

    def test_empty_pipeline(self):
        """Test empty pipeline."""
        pipeline = QualityPipeline()

        trajectory_data = {"steps": []}

        # Execute synchronously (no async primitives in default pipeline)
        import asyncio

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        results = loop.run_until_complete(pipeline.execute(trajectory_data))

        assert len(results) == 0

    def test_add_primitive(self):
        """Test adding primitives."""
        pipeline = QualityPipeline()

        pipeline.add_primitive(validate_schema)
        pipeline.add_primitive(detect_anomalies)

        assert len(pipeline._primitives) == 2

    def test_remove_primitive(self):
        """Test removing primitives."""
        pipeline = QualityPipeline([validate_schema, detect_anomalies])

        pipeline.remove_primitive("validate_schema")

        assert len(pipeline._primitives) == 1

    def test_pipeline_execution(self):
        """Test executing pipeline."""
        from datetime import datetime
        from auto_traj.trajectory.schemas.atif_v16 import StepStatus

        pipeline = QualityPipeline([validate_schema, detect_anomalies])

        now = datetime.utcnow()
        trajectory_data = {
            "schema_version": "1.6",
            "trajectory_id": "test-traj",
            "agent_id": "test-agent",
            "agent_framework": "langchain",
            "environment_type": "local",
            "task_description": "Test",
            "start_time": now,
            "steps": [
                {
                    "step_id": 1,
                    "timestamp": now,
                    "status": StepStatus.COMPLETED,
                    "action_type": "thought",
                    "action_content": "Thinking",
                    "observation_type": "result",
                    "observation_content": "Result A",
                },
                {
                    "step_id": 2,
                    "timestamp": now,
                    "status": StepStatus.COMPLETED,
                    "action_type": "thought",
                    "action_content": "More thinking",
                    "observation_type": "result",
                    "observation_content": "Result B",
                },
            ],
        }

        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        results = loop.run_until_complete(pipeline.execute(trajectory_data))

        assert len(results) == 2

    def test_get_summary(self):
        """Test getting pipeline summary."""
        from datetime import datetime

        pipeline = QualityPipeline([validate_schema])

        now = datetime.utcnow()
        trajectory_data = {
            "schema_version": "1.6",
            "trajectory_id": "test",
            "agent_id": "test",
            "agent_framework": "langchain",
            "environment_type": "local",
            "task_description": "Test",
            "start_time": now,
            "steps": [],
        }

        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        loop.run_until_complete(pipeline.execute(trajectory_data))

        summary = pipeline.get_summary()

        assert summary["total_primitives"] == 1
        assert summary["passed"] == 1
        assert summary["average_score"] == 1.0


# ============================================================================
# Preset Pipeline Tests
# ============================================================================

class TestPresetPipelines:
    """Test preset pipeline factories."""

    def test_standard_pipeline(self):
        """Test standard pipeline preset."""
        pipeline = create_standard_pipeline()

        primitives = pipeline._primitives
        assert len(primitives) == 4
        # Standard pipeline skips LLM (expensive)
        primitive_names = [p.__name__ for p in primitives]
        assert "validate_schema" in primitive_names
        assert "detect_anomalies" in primitive_names
        assert "apply_reward_model" in primitive_names
        assert "redact_pii" in primitive_names

    def test_rigorous_pipeline(self):
        """Test rigorous pipeline preset."""
        pipeline = create_rigorous_pipeline()

        primitives = pipeline._primitives
        assert len(primitives) == 5
        primitive_names = [p.__name__ for p in primitives]
        # Rigorous includes LLM
        assert "score_with_llm" in primitive_names

    def test_fast_pipeline(self):
        """Test fast pipeline preset."""
        pipeline = create_fast_pipeline()

        primitives = pipeline._primitives
        assert len(primitives) == 2
        # Fast pipeline only has basic checks
        primitive_names = [p.__name__ for p in primitives]
        assert "validate_schema" in primitive_names
        assert "detect_anomalies" in primitive_names


# ============================================================================
# QualityContext Tests
# ============================================================================

class TestQualityContext:
    """Test quality context."""

    def test_create_context(self):
        """Test creating quality context."""
        context = QualityContext(
            trajectory_id="traj-1",
            agent_id="agent-1",
            environment_type="local",
        )

        assert context.trajectory_id == "traj-1"
        assert context.agent_id == "agent-1"
        assert context.filtering_mode == "standard"

    def test_context_with_metadata(self):
        """Test context with metadata."""
        context = QualityContext(
            trajectory_id="traj-1",
            agent_id="agent-1",
            environment_type="local",
            metadata={"custom_field": "value"},
        )

        assert context.metadata["custom_field"] == "value"

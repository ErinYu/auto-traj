"""Tests for trajectory data export converters."""

import pytest
import json
import tempfile
import os
from pathlib import Path
from datetime import datetime

# Add src path for imports
import sys
sys.path.insert(0, '/private/tmp/MedSociety/auto-traj/.worktrees/feat/phase3-data-refinement/src')

from auto_traj.trajectory.schemas.atif_v16 import ATIFTrajectory, TrajectoryStep, StepStatus
from auto_traj.trajectory.export.converters import (
    DatasetFormat,
    OutputFormat,
    ExportConfig,
    SFTConverter,
    RLHFConverter,
    EvaluationConverter,
    DatasetBuilder,
    export_trajectories,
    export_rlhf_pairs,
    SFTExample,
    RLHFExample,
    EvaluationExample,
)


# ============================================================================
# Test Fixtures
# ============================================================================

def sample_trajectory(
    trajectory_id: str = "test_traj_1",
    agent_id: str = "agent_1",
    task: str = "Solve this problem",
    num_steps: int = 3,
    final_status: StepStatus = StepStatus.COMPLETED,
) -> ATIFTrajectory:
    """Create a sample trajectory for testing."""
    steps = []
    for i in range(num_steps):
        step = TrajectoryStep(
            step_id=i + 1,
            timestamp=datetime.utcnow(),
            status=final_status if i == num_steps - 1 else StepStatus.COMPLETED,
            action_type="thought" if i == 0 else "tool_use",
            action_content=f"Step {i + 1} action",
            observation_type="intermediate" if i < num_steps - 1 else "result",
            observation_content=f"Step {i + 1} result" if i < num_steps - 1 else "Final answer",
        )
        steps.append(step)

    return ATIFTrajectory(
        trajectory_id=trajectory_id,
        agent_id=agent_id,
        agent_framework="langchain",  # Required field
        task_description=task,
        start_time=datetime.utcnow(),  # Required field
        environment_type="test",
        steps=steps,
    )


def sample_trajectory_pair() -> tuple[ATIFTrajectory, ATIFTrajectory]:
    """Create a pair of trajectories for RLHF testing."""
    # High quality trajectory
    good_traj = sample_trajectory(
        trajectory_id="good_traj",
        task="Complex problem",
        num_steps=5,
    )

    # Low quality trajectory
    bad_steps = []
    for i in range(2):
        step = TrajectoryStep(
            step_id=i + 1,
            timestamp=datetime.utcnow(),
            status=StepStatus.COMPLETED,
            action_type="thought",
            action_content=f"Quick step {i + 1}",
            observation_type="result",
            observation_content="Shallow result",
        )
        bad_steps.append(step)

    bad_traj = ATIFTrajectory(
        trajectory_id="bad_traj",
        agent_id="agent_2",
        agent_framework="autogen",  # Required field
        task_description="Complex problem",
        start_time=datetime.utcnow(),  # Required field
        environment_type="test",
        steps=bad_steps,
    )

    return good_traj, bad_traj


# ============================================================================
# SFT Converter Tests
# ============================================================================

class TestSFTConverter:
    """Test SFT format converter."""

    def test_convert_basic_trajectory(self):
        """Test converting basic trajectory to SFT format."""
        config = ExportConfig(format=DatasetFormat.SFT)
        converter = SFTConverter(config)

        trajectory = sample_trajectory()
        example = converter.convert(trajectory, quality_score=0.9)

        assert example is not None
        assert isinstance(example, SFTExample)
        assert example.prompt == "Solve this problem"
        assert "Step 1 action" in example.completion
        assert "Final answer" in example.completion
        assert example.trajectory_id == "test_traj_1"

    def test_convert_with_low_quality_score(self):
        """Test filtering by quality score."""
        config = ExportConfig(format=DatasetFormat.SFT, min_quality_score=0.5)
        converter = SFTConverter(config)

        trajectory = sample_trajectory()
        example = converter.convert(trajectory, quality_score=0.3)

        assert example is None  # Filtered out

    def test_convert_failed_trajectory_filtered(self):
        """Test filtering failed trajectories."""
        config = ExportConfig(format=DatasetFormat.SFT, filter_successful_only=True)
        converter = SFTConverter(config)

        trajectory = sample_trajectory(final_status=StepStatus.FAILED)
        example = converter.convert(trajectory, quality_score=0.9)

        assert example is None  # Filtered out

    def test_convert_without_step_details(self):
        """Test conversion without detailed steps."""
        config = ExportConfig(format=DatasetFormat.SFT, include_step_details=False)
        converter = SFTConverter(config)

        trajectory = sample_trajectory(num_steps=3)
        example = converter.convert(trajectory, quality_score=0.9)

        assert example is not None
        assert "Final answer" in example.completion
        # Should only have final result, not intermediate steps

    def test_metadata_inclusion(self):
        """Test metadata is included when enabled."""
        config = ExportConfig(format=DatasetFormat.SFT, include_metadata=True)
        converter = SFTConverter(config)

        trajectory = sample_trajectory()
        example = converter.convert(trajectory, quality_score=0.8)

        assert example is not None
        assert "trajectory_id" in example.metadata
        assert "num_steps" in example.metadata
        assert "quality_score" in example.metadata
        assert example.metadata["quality_score"] == 0.8


# ============================================================================
# RLHF Converter Tests
# ============================================================================

class TestRLHFConverter:
    """Test RLHF format converter."""

    def test_convert_trajectory_pair(self):
        """Test converting trajectory pair to RLHF format."""
        config = ExportConfig(format=DatasetFormat.RLHF)
        converter = RLHFConverter(config)

        chosen, rejected = sample_trajectory_pair()
        example = converter.convert_pair(
            chosen,
            rejected,
            chosen_score=0.9,
            rejected_score=0.3,
        )

        assert example is not None
        assert isinstance(example, RLHFExample)
        assert example.prompt == "Complex problem"
        assert len(example.chosen) > len(example.rejected)  # Good trajectory has more content
        assert example.chosen_trajectory_id == "good_traj"
        assert example.rejected_trajectory_id == "bad_traj"

    def test_convert_with_low_chosen_score(self):
        """Test filtering when chosen has low quality."""
        config = ExportConfig(format=DatasetFormat.RLHF, min_quality_score=0.5)
        converter = RLHFConverter(config)

        chosen, rejected = sample_trajectory_pair()
        example = converter.convert_pair(
            chosen,
            rejected,
            chosen_score=0.3,  # Below threshold
            rejected_score=0.1,
        )

        assert example is None  # Filtered out

    def test_metadata_includes_scores(self):
        """Test metadata includes quality scores."""
        config = ExportConfig(format=DatasetFormat.RLHF, include_metadata=True)
        converter = RLHFConverter(config)

        chosen, rejected = sample_trajectory_pair()
        example = converter.convert_pair(
            chosen,
            rejected,
            chosen_score=0.9,
            rejected_score=0.3,
        )

        assert example is not None
        assert "chosen_quality_score" in example.metadata
        assert "rejected_quality_score" in example.metadata
        assert example.metadata["chosen_quality_score"] == 0.9
        assert example.metadata["rejected_quality_score"] == 0.3


# ============================================================================
# Evaluation Converter Tests
# ============================================================================

class TestEvaluationConverter:
    """Test evaluation format converter."""

    def test_convert_to_evaluation_format(self):
        """Test converting trajectory to evaluation format."""
        config = ExportConfig(format=DatasetFormat.EVALUATION)
        converter = EvaluationConverter(config)

        trajectory = sample_trajectory(num_steps=4)
        example = converter.convert(trajectory, quality_score=0.85)

        assert example is not None
        assert isinstance(example, EvaluationExample)
        assert example.question == "Solve this problem"
        assert example.context != ""  # Should have reasoning context
        assert example.answer == "Final answer"
        assert example.trajectory_id == "test_traj_1"

    def test_context_excludes_final_answer(self):
        """Test context doesn't include final answer."""
        config = ExportConfig(format=DatasetFormat.EVALUATION)
        converter = EvaluationConverter(config)

        trajectory = sample_trajectory(num_steps=3)
        example = converter.convert(trajectory, quality_score=0.9)

        assert example is not None
        assert "Final answer" not in example.context
        assert "Final answer" == example.answer

    def test_single_step_trajectory(self):
        """Test trajectory with single step."""
        config = ExportConfig(format=DatasetFormat.EVALUATION)
        converter = EvaluationConverter(config)

        trajectory = sample_trajectory(num_steps=1)
        example = converter.convert(trajectory, quality_score=0.8)

        assert example is not None
        # Single step means no separate context
        assert example.context == ""


# ============================================================================
# Dataset Builder Tests
# ============================================================================

class TestDatasetBuilder:
    """Test dataset builder orchestrator."""

    def test_build_sft_dataset(self):
        """Test building SFT dataset from trajectories."""
        config = ExportConfig(format=DatasetFormat.SFT, min_quality_score=0.5)
        builder = DatasetBuilder(config)

        trajectories = [
            (sample_trajectory("traj_1"), 0.9),
            (sample_trajectory("traj_2"), 0.7),
            (sample_trajectory("traj_3"), 0.2),  # Below threshold
        ]

        examples = builder.build_from_trajectories(trajectories)

        assert len(examples) == 2  # Third filtered out
        assert all(isinstance(ex, SFTExample) for ex in examples)

    def test_build_with_max_limit(self):
        """Test max_trajectories limit."""
        config = ExportConfig(format=DatasetFormat.SFT, max_trajectories=2)
        builder = DatasetBuilder(config)

        trajectories = [
            (sample_trajectory(f"traj_{i}"), 0.9)
            for i in range(5)
        ]

        examples = builder.build_from_trajectories(trajectories)

        assert len(examples) == 2

    def test_build_evaluation_dataset(self):
        """Test building evaluation dataset."""
        config = ExportConfig(format=DatasetFormat.EVALUATION)
        builder = DatasetBuilder(config)

        trajectories = [
            (sample_trajectory("traj_1", num_steps=3), 0.9),
            (sample_trajectory("traj_2", num_steps=2), 0.8),
        ]

        examples = builder.build_from_trajectories(trajectories)

        assert len(examples) == 2
        assert all(isinstance(ex, EvaluationExample) for ex in examples)

    def test_build_rlhf_dataset_from_pairs(self):
        """Test building RLHF dataset from pairs."""
        config = ExportConfig(format=DatasetFormat.RLHF)
        builder = DatasetBuilder(config)

        pairs = [
            sample_trajectory_pair() + (0.9, 0.3),  # chosen, rejected, scores
            sample_trajectory_pair() + (0.8, 0.2),
        ]

        examples = builder.build_from_pairs(pairs)

        assert len(examples) == 2
        assert all(isinstance(ex, RLHFExample) for ex in examples)


# ============================================================================
# File Export Tests
# ============================================================================

class TestFileExport:
    """Test file export functionality."""

    def test_export_to_json(self):
        """Test exporting to JSON format."""
        config = ExportConfig(format=DatasetFormat.SFT, output_format=OutputFormat.JSON)
        builder = DatasetBuilder(config)

        trajectories = [
            (sample_trajectory("traj_1"), 0.9),
            (sample_trajectory("traj_2"), 0.8),
        ]

        examples = builder.build_from_trajectories(trajectories)

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_path = f.name

        try:
            builder.export_to_file(examples, temp_path)

            # Verify file was created and has valid JSON
            assert os.path.exists(temp_path)

            with open(temp_path, 'r') as f:
                data = json.load(f)

            assert len(data) == 2
            assert "prompt" in data[0]
            assert "completion" in data[0]

        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_export_to_csv(self):
        """Test exporting to CSV format."""
        config = ExportConfig(format=DatasetFormat.SFT, output_format=OutputFormat.CSV)
        builder = DatasetBuilder(config)

        trajectories = [
            (sample_trajectory("traj_1"), 0.9),
            (sample_trajectory("traj_2"), 0.8),
        ]

        examples = builder.build_from_trajectories(trajectories)

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            temp_path = f.name

        try:
            builder.export_to_file(examples, temp_path)

            # Verify file was created
            assert os.path.exists(temp_path)

            # Read and verify CSV content
            with open(temp_path, 'r') as f:
                content = f.read()

            assert "prompt" in content
            assert "completion" in content

        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_export_evaluation_to_csv(self):
        """Test exporting evaluation format to CSV."""
        config = ExportConfig(format=DatasetFormat.EVALUATION, output_format=OutputFormat.CSV)
        builder = DatasetBuilder(config)

        trajectories = [(sample_trajectory("traj_1"), 0.9)]
        examples = builder.build_from_trajectories(trajectories)

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            temp_path = f.name

        try:
            builder.export_to_file(examples, temp_path)

            with open(temp_path, 'r') as f:
                content = f.read()

            assert "question" in content
            assert "context" in content
            assert "answer" in content

        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)


# ============================================================================
# Convenience Functions Tests
# ============================================================================

class TestConvenienceFunctions:
    """Test convenience functions."""

    def test_export_trajectories_function(self):
        """Test export_trajectories convenience function."""
        trajectories = [
            (sample_trajectory("traj_1"), 0.9),
            (sample_trajectory("traj_2"), 0.8),
        ]

        with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as f:
            temp_path = f.name

        try:
            count = export_trajectories(
                trajectories,
                temp_path,
                format=DatasetFormat.SFT,
                output_format=OutputFormat.JSON,
            )

            assert count == 2
            assert os.path.exists(temp_path)

        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_export_with_config_options(self):
        """Test export with custom config options."""
        trajectories = [
            (sample_trajectory("traj_1"), 0.3),  # Below default threshold
            (sample_trajectory("traj_2"), 0.9),
        ]

        with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as f:
            temp_path = f.name

        try:
            count = export_trajectories(
                trajectories,
                temp_path,
                format=DatasetFormat.SFT,
                min_quality_score=0.5,  # Filter out low quality
            )

            assert count == 1  # Only high quality trajectory

        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_export_rlhf_pairs_function(self):
        """Test export_rlhf_pairs convenience function."""
        pairs = [
            sample_trajectory_pair() + (0.9, 0.3),
        ]

        with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as f:
            temp_path = f.name

        try:
            count = export_rlhf_pairs(
                pairs,
                temp_path,
                output_format=OutputFormat.JSON,
            )

            assert count == 1
            assert os.path.exists(temp_path)

            with open(temp_path, 'r') as f:
                data = json.load(f)

            assert "chosen" in data[0]
            assert "rejected" in data[0]

        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)


# ============================================================================
# Integration Tests
# ============================================================================

class TestExportIntegration:
    """Integration tests for export functionality."""

    def test_full_sft_export_workflow(self):
        """Test complete SFT export workflow."""
        # Create sample data
        trajectories = [
            (
                sample_trajectory(f"traj_{i}", task=f"Problem {i}"),
                0.5 + (i * 0.1),  # Varying quality scores
            )
            for i in range(1, 6)
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "sft_dataset.json"

            # Export
            count = export_trajectories(
                trajectories,
                output_path,
                format=DatasetFormat.SFT,
                output_format=OutputFormat.JSON,
                min_quality_score=0.7,
                include_metadata=True,
            )

            # Verify
            assert count == 4  # traj_1 (0.6) filtered out
            assert output_path.exists()

            with open(output_path, 'r') as f:
                data = json.load(f)

            assert len(data) == 4
            assert all("metadata" in ex for ex in data)

    def test_full_rlhf_export_workflow(self):
        """Test complete RLHF export workflow."""
        pairs = [
            sample_trajectory_pair() + (0.9, 0.3),
            sample_trajectory_pair() + (0.8, 0.2),
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "rlhf_dataset.json"

            # Export
            count = export_rlhf_pairs(
                pairs,
                output_path,
                output_format=OutputFormat.JSON,
                anonymize_agents=True,
            )

            # Verify
            assert count == 2
            assert output_path.exists()

            with open(output_path, 'r') as f:
                data = json.load(f)

            assert len(data) == 2
            # Check anonymization
            assert all(
                "agent_redacted" in ex.get("metadata", {}).get("chosen_agent_id", "")
                for ex in data
            )

"""
Trajectory Data Export Converters.

Convert ATIF v1.6 trajectories to various ML training formats:
- SFT (Supervised Fine-Tuning): prompt-completion pairs
- RLHF (Reinforcement Learning from Human Feedback): preference pairs
- Evaluation: question-context-answer triples

Supports output formats: JSON, CSV, Parquet
"""

import json
import csv
from typing import Any, Dict, List, Optional, Union, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from enum import Enum
from datetime import datetime
import io

try:
    import pyarrow as pa
    import pyarrow.parquet as pq
    PYARROW_AVAILABLE = True
except ImportError:
    PYARROW_AVAILABLE = False

from auto_traj.trajectory.schemas.atif_v16 import ATIFTrajectory, TrajectoryStep, StepStatus
from auto_traj.quality.primitives import redact_pii, QualityContext


class DatasetFormat(str, Enum):
    """Training dataset formats."""

    SFT = "sft"  # Supervised Fine-Tuning: prompt-completion pairs
    RLHF = "rlhf"  # RLHF: preference pairs (chosen, rejected)
    EVALUATION = "evaluation"  # Evaluation: question-context-answer


class OutputFormat(str, Enum):
    """Output file formats."""

    JSON = "json"
    CSV = "csv"
    PARQUET = "parquet"  # Requires pyarrow


@dataclass
class ExportConfig:
    """Configuration for trajectory export."""

    format: DatasetFormat
    output_format: OutputFormat = OutputFormat.JSON
    include_metadata: bool = True
    privacy_filter: bool = True
    min_quality_score: float = 0.0
    max_trajectories: Optional[int] = None
    anonymize_agents: bool = True
    include_step_details: bool = True
    filter_successful_only: bool = False


@dataclass
class SFTExample:
    """Supervised Fine-Tuning example."""

    prompt: str
    completion: str
    trajectory_id: str
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RLHFExample:
    """RLHF preference example."""

    prompt: str
    chosen: str  # Better trajectory
    rejected: str  # Worse trajectory
    chosen_trajectory_id: str
    rejected_trajectory_id: str
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EvaluationExample:
    """Evaluation dataset example."""

    question: str
    context: str
    answer: str
    trajectory_id: str
    metadata: Dict[str, Any] = field(default_factory=dict)


# ============================================================================
# Base Converter
# ============================================================================

class BaseConverter:
    """Base class for trajectory converters."""

    def __init__(self, config: ExportConfig):
        self.config = config

    def _extract_prompt(self, trajectory: ATIFTrajectory) -> str:
        """Extract prompt from trajectory task description."""
        return trajectory.task_description or ""

    def _should_filter_trajectory(self, trajectory: ATIFTrajectory) -> bool:
        """Check if trajectory should be filtered out."""
        if self.config.filter_successful_only:
            # Check if final step was successful
            if trajectory.steps:
                final_step = trajectory.steps[-1]
                if final_step.status != StepStatus.COMPLETED:
                    return True
        return False

    def _apply_privacy_filter(self, text: str) -> str:
        """Apply PII redaction if enabled."""
        if not self.config.privacy_filter:
            return text

        # Create minimal context for redaction
        context = QualityContext(
            trajectory_id="export",
            agent_id="export",
            environment_type="export",
        )

        # Create dummy trajectory data for redaction
        result = redact_pii(
            trajectory_data={"text": text},
            context=context,
        )

        # Return redacted text or original if redaction failed
        return result.metadata.get("redacted_text", text)


# ============================================================================
# SFT Converter
# ============================================================================

class SFTConverter(BaseConverter):
    """Convert trajectories to SFT format (prompt-completion pairs)."""

    def convert(
        self,
        trajectory: ATIFTrajectory,
        quality_score: float = 1.0,
    ) -> Optional[SFTExample]:
        """
        Convert trajectory to SFT example.

        Args:
            trajectory: ATIF trajectory
            quality_score: Quality score (0-1) for filtering

        Returns:
            SFTExample or None if filtered
        """
        if quality_score < self.config.min_quality_score:
            return None

        if self._should_filter_trajectory(trajectory):
            return None

        # Build prompt from task description
        prompt = self._extract_prompt(trajectory)

        # Build completion from trajectory actions
        completion = self._build_completion(trajectory)

        # Apply privacy filtering
        if self.config.privacy_filter:
            prompt = self._apply_privacy_filter(prompt)
            completion = self._apply_privacy_filter(completion)

        # Build metadata
        metadata = {}
        if self.config.include_metadata:
            metadata = {
                "trajectory_id": trajectory.trajectory_id,
                "agent_id": trajectory.agent_id if not self.config.anonymize_agents else "agent_redacted",
                "num_steps": len(trajectory.steps),
                "quality_score": quality_score,
                "start_time": trajectory.start_time.isoformat() if trajectory.start_time else None,
            }

        return SFTExample(
            prompt=prompt,
            completion=completion,
            trajectory_id=trajectory.trajectory_id,
            metadata=metadata,
        )

    def _build_completion(self, trajectory: ATIFTrajectory) -> str:
        """Build completion text from trajectory steps."""
        if not self.config.include_step_details:
            # Return only final result
            if trajectory.steps:
                final_step = trajectory.steps[-1]
                return final_step.observation_content or ""
            return ""

        # Build detailed completion with step-by-step reasoning
        steps_text = []
        for step in trajectory.steps:
            if step.action_content:
                steps_text.append(f"Action: {step.action_content}")
            if step.observation_content and step.status == StepStatus.COMPLETED:
                steps_text.append(f"Result: {step.observation_content}")

        return "\n".join(steps_text)


# ============================================================================
# RLHF Converter
# ============================================================================

class RLHFConverter(BaseConverter):
    """Convert trajectory pairs to RLHF preference format."""

    def convert_pair(
        self,
        chosen_trajectory: ATIFTrajectory,
        rejected_trajectory: ATIFTrajectory,
        chosen_score: float = 1.0,
        rejected_score: float = 0.0,
    ) -> Optional[RLHFExample]:
        """
        Convert trajectory pair to RLHF preference example.

        Args:
            chosen_trajectory: Better quality trajectory
            rejected_trajectory: Worse quality trajectory
            chosen_score: Quality score for chosen
            rejected_score: Quality score for rejected

        Returns:
            RLHFExample or None if filtered
        """
        # Filter by minimum quality
        if chosen_score < self.config.min_quality_score:
            return None

        # Extract prompt (should be same for both trajectories)
        prompt = self._extract_prompt(chosen_trajectory)

        # Build chosen and rejected completions
        chosen = self._build_completion(chosen_trajectory)
        rejected = self._build_completion(rejected_trajectory)

        # Apply privacy filtering
        if self.config.privacy_filter:
            prompt = self._apply_privacy_filter(prompt)
            chosen = self._apply_privacy_filter(chosen)
            rejected = self._apply_privacy_filter(rejected)

        # Build metadata
        metadata = {}
        if self.config.include_metadata:
            metadata = {
                "chosen_trajectory_id": chosen_trajectory.trajectory_id,
                "rejected_trajectory_id": rejected_trajectory.trajectory_id,
                "chosen_agent_id": chosen_trajectory.agent_id if not self.config.anonymize_agents else "agent_redacted",
                "rejected_agent_id": rejected_trajectory.agent_id if not self.config.anonymize_agents else "agent_redacted",
                "chosen_num_steps": len(chosen_trajectory.steps),
                "rejected_num_steps": len(rejected_trajectory.steps),
                "chosen_quality_score": chosen_score,
                "rejected_quality_score": rejected_score,
            }

        return RLHFExample(
            prompt=prompt,
            chosen=chosen,
            rejected=rejected,
            chosen_trajectory_id=chosen_trajectory.trajectory_id,
            rejected_trajectory_id=rejected_trajectory.trajectory_id,
            metadata=metadata,
        )

    def _build_completion(self, trajectory: ATIFTrajectory) -> str:
        """Build completion text from trajectory steps."""
        if not self.config.include_step_details:
            if trajectory.steps:
                final_step = trajectory.steps[-1]
                return final_step.observation_content or ""
            return ""

        steps_text = []
        for step in trajectory.steps:
            if step.action_content:
                steps_text.append(f"Action: {step.action_content}")
            if step.observation_content and step.status == StepStatus.COMPLETED:
                steps_text.append(f"Result: {step.observation_content}")

        return "\n".join(steps_text)


# ============================================================================
# Evaluation Converter
# ============================================================================

class EvaluationConverter(BaseConverter):
    """Convert trajectories to evaluation format (question-context-answer)."""

    def convert(
        self,
        trajectory: ATIFTrajectory,
        quality_score: float = 1.0,
    ) -> Optional[EvaluationExample]:
        """
        Convert trajectory to evaluation example.

        Args:
            trajectory: ATIF trajectory
            quality_score: Quality score (0-1) for filtering

        Returns:
            EvaluationExample or None if filtered
        """
        if quality_score < self.config.min_quality_score:
            return None

        if self._should_filter_trajectory(trajectory):
            return None

        # Extract question from task description
        question = self._extract_prompt(trajectory)

        # Build context from initial steps (reasoning process)
        context = self._build_context(trajectory)

        # Extract answer from final result
        answer = self._extract_answer(trajectory)

        # Apply privacy filtering
        if self.config.privacy_filter:
            question = self._apply_privacy_filter(question)
            context = self._apply_privacy_filter(context)
            answer = self._apply_privacy_filter(answer)

        # Build metadata
        metadata = {}
        if self.config.include_metadata:
            metadata = {
                "trajectory_id": trajectory.trajectory_id,
                "agent_id": trajectory.agent_id if not self.config.anonymize_agents else "agent_redacted",
                "num_steps": len(trajectory.steps),
                "quality_score": quality_score,
                "start_time": trajectory.start_time.isoformat() if trajectory.start_time else None,
            }

        return EvaluationExample(
            question=question,
            context=context,
            answer=answer,
            trajectory_id=trajectory.trajectory_id,
            metadata=metadata,
        )

    def _build_context(self, trajectory: ATIFTrajectory) -> str:
        """Build context from trajectory steps (excluding final result)."""
        if not trajectory.steps:
            return ""

        # Use all steps except the final one for context
        context_steps = trajectory.steps[:-1] if len(trajectory.steps) > 1 else []

        context_parts = []
        for step in context_steps:
            if step.action_content:
                context_parts.append(step.action_content)
            if step.observation_content:
                context_parts.append(step.observation_content)

        return "\n".join(context_parts)

    def _extract_answer(self, trajectory: ATIFTrajectory) -> str:
        """Extract final answer from trajectory."""
        if not trajectory.steps:
            return ""

        # Return final step's observation
        final_step = trajectory.steps[-1]
        return final_step.observation_content or ""


# ============================================================================
# Dataset Builder (Orchestrator)
# ============================================================================

class DatasetBuilder:
    """Build datasets from trajectories with configurable format."""

    def __init__(self, config: ExportConfig):
        self.config = config
        self.converter = self._create_converter()

    def _create_converter(self) -> BaseConverter:
        """Create appropriate converter for format."""
        if self.config.format == DatasetFormat.SFT:
            return SFTConverter(self.config)
        elif self.config.format == DatasetFormat.RLHF:
            return RLHFConverter(self.config)
        elif self.config.format == DatasetFormat.EVALUATION:
            return EvaluationConverter(self.config)
        else:
            raise ValueError(f"Unsupported format: {self.config.format}")

    def build_from_trajectories(
        self,
        trajectories: List[tuple[ATIFTrajectory, float]],
    ) -> List[Union[SFTExample, RLHFExample, EvaluationExample]]:
        """
        Build dataset from trajectory list.

        Args:
            trajectories: List of (trajectory, quality_score) tuples

        Returns:
            List of converted examples
        """
        examples = []
        for trajectory, score in trajectories:
            if self.config.format == DatasetFormat.SFT:
                example = self.converter.convert(trajectory, score)
            elif self.config.format == DatasetFormat.EVALUATION:
                example = self.converter.convert(trajectory, score)
            else:
                continue  # RLHF requires pairs

            if example:
                examples.append(example)

            # Apply max limit
            if self.config.max_trajectories and len(examples) >= self.config.max_trajectories:
                break

        return examples

    def build_from_pairs(
        self,
        trajectory_pairs: List[tuple[ATIFTrajectory, ATIFTrajectory, float, float]],
    ) -> List[RLHFExample]:
        """
        Build RLHF dataset from trajectory pairs.

        Args:
            trajectory_pairs: List of (chosen, rejected, chosen_score, rejected_score) tuples

        Returns:
            List of RLHF examples
        """
        if self.config.format != DatasetFormat.RLHF:
            raise ValueError("Pairs only supported for RLHF format")

        examples = []
        for chosen, rejected, chosen_score, rejected_score in trajectory_pairs:
            example = self.converter.convert_pair(chosen, rejected, chosen_score, rejected_score)
            if example:
                examples.append(example)

            # Apply max limit
            if self.config.max_trajectories and len(examples) >= self.config.max_trajectories:
                break

        return examples

    def export_to_file(
        self,
        examples: List[Union[SFTExample, RLHFExample, EvaluationExample]],
        output_path: Union[str, Path],
    ) -> None:
        """
        Export examples to file.

        Args:
            examples: List of examples to export
            output_path: Output file path
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if self.config.output_format == OutputFormat.JSON:
            self._export_json(examples, output_path)
        elif self.config.output_format == OutputFormat.CSV:
            self._export_csv(examples, output_path)
        elif self.config.output_format == OutputFormat.PARQUET:
            self._export_parquet(examples, output_path)
        else:
            raise ValueError(f"Unsupported output format: {self.config.output_format}")

    def _export_json(
        self,
        examples: List[Union[SFTExample, RLHFExample, EvaluationExample]],
        output_path: Path,
    ) -> None:
        """Export to JSON format."""
        # Convert dataclasses to dicts
        data = []
        for example in examples:
            if isinstance(example, (SFTExample, RLHFExample, EvaluationExample)):
                data.append(example.__dict__)

        with open(output_path, 'w') as f:
            json.dump(data, f, indent=2, default=str)

    def _export_csv(
        self,
        examples: List[Union[SFTExample, RLHFExample, EvaluationExample]],
        output_path: Path,
    ) -> None:
        """Export to CSV format."""
        if not examples:
            return

        # Determine columns based on first example
        first_example = examples[0]
        if isinstance(first_example, SFTExample):
            fieldnames = ["prompt", "completion", "trajectory_id"]
        elif isinstance(first_example, RLHFExample):
            fieldnames = ["prompt", "chosen", "rejected", "chosen_trajectory_id", "rejected_trajectory_id"]
        elif isinstance(first_example, EvaluationExample):
            fieldnames = ["question", "context", "answer", "trajectory_id"]
        else:
            raise ValueError(f"Unknown example type: {type(first_example)}")

        with open(output_path, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()

            for example in examples:
                # Extract only the main fields (exclude metadata)
                row = {k: v for k, v in example.__dict__.items() if k in fieldnames}
                writer.writerow(row)

    def _export_parquet(
        self,
        examples: List[Union[SFTExample, RLHFExample, EvaluationExample]],
        output_path: Path,
    ) -> None:
        """Export to Parquet format."""
        if not PYARROW_AVAILABLE:
            raise ImportError(
                "PyArrow is required for Parquet export. "
                "Install with: pip install pyarrow"
            )

        # Convert to list of dicts
        data = []
        for example in examples:
            row = example.__dict__.copy()
            # Handle metadata serialization
            if "metadata" in row:
                row["metadata"] = json.dumps(row["metadata"])
            data.append(row)

        # Create PyArrow table
        table = pa.table(data)

        # Write to Parquet
        pq.write_table(table, output_path)


# ============================================================================
# Convenience Functions
# ============================================================================

def export_trajectories(
    trajectories: List[tuple[ATIFTrajectory, float]],
    output_path: Union[str, Path],
    format: DatasetFormat = DatasetFormat.SFT,
    output_format: OutputFormat = OutputFormat.JSON,
    **config_kwargs,
) -> int:
    """
    Export trajectories to training dataset file.

    Args:
        trajectories: List of (trajectory, quality_score) tuples
        output_path: Output file path
        format: Dataset format (SFT, RLHF, EVALUATION)
        output_format: Output file format (JSON, CSV, PARQUET)
        **config_kwargs: Additional ExportConfig parameters

    Returns:
        Number of examples exported
    """
    # Create config
    config = ExportConfig(format=format, output_format=output_format, **config_kwargs)

    # Build dataset
    builder = DatasetBuilder(config)
    examples = builder.build_from_trajectories(trajectories)

    # Export to file
    builder.export_to_file(examples, output_path)

    return len(examples)


def export_rlhf_pairs(
    trajectory_pairs: List[tuple[ATIFTrajectory, ATIFTrajectory, float, float]],
    output_path: Union[str, Path],
    output_format: OutputFormat = OutputFormat.JSON,
    **config_kwargs,
) -> int:
    """
    Export trajectory pairs to RLHF dataset file.

    Args:
        trajectory_pairs: List of (chosen, rejected, chosen_score, rejected_score) tuples
        output_path: Output file path
        output_format: Output file format (JSON, CSV, PARQUET)
        **config_kwargs: Additional ExportConfig parameters

    Returns:
        Number of examples exported
    """
    # Create config
    config = ExportConfig(
        format=DatasetFormat.RLHF,
        output_format=output_format,
        **config_kwargs,
    )

    # Build dataset
    builder = DatasetBuilder(config)
    examples = builder.build_from_pairs(trajectory_pairs)

    # Export to file
    builder.export_to_file(examples, output_path)

    return len(examples)

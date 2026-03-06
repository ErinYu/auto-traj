"""
Reward Model Training Pipeline for Trajectory Quality Assessment.

Research-backed implementation using Bradley-Terry model for preference learning:
- Creates preference datasets from trajectory comparisons
- Trains reward models using Bradley-Terry (BT) framework
- Active learning loop for efficient human labeling
- Model serving for production inference

Phase 3: Stub implementation with dataset creation logic
Phase 4+: Real PyTorch model training and serving

References:
- Bradley-Terry Model: https://en.wikipedia.org/wiki/Bradley%E2%80%93Terry_model
- RLHF Reward Models: https://arxiv.org/abs/2203.02155
- Chatbot Arena: https://arxiv.org/abs/2303.10137
"""

import asyncio
from typing import Any, Dict, List, Optional, Tuple, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from abc import ABC, abstractmethod
import json
import random

from pydantic import BaseModel, Field

# Import from quality primitives
from .primitives import QualityFilterResult


class PreferenceType(str, Enum):
    """Types of preference comparisons."""
    WIN = "win"  # A is better than B
    LOSE = "lose"  # A is worse than B
    TIE = "tie"  # A and B are equal


@dataclass
class TrajectoryPair:
    """Pair of trajectories for comparison."""
    trajectory_a: Dict[str, Any]
    trajectory_b: Dict[str, Any]
    preference: Optional[PreferenceType] = None  # Labeled by human
    auto_preference: Optional[PreferenceType] = None  # Auto-labeled by heuristics
    metadata: Dict[str, Any] = field(default_factory=dict)
    labeled_at: Optional[datetime] = None
    labeler: Optional[str] = None  # "human" or "auto"


@dataclass
class RewardModelConfig:
    """Configuration for reward model training."""
    model_name: str = "trajectory_reward_model"
    embedding_dim: int = 768
    hidden_dim: int = 256
    learning_rate: float = 1e-4
    batch_size: int = 32
    epochs: int = 10
    validation_split: float = 0.2

    # Active learning settings
    active_learning_batch_size: int = 50  # Trajectories to label per iteration
    uncertainty_threshold: float = 0.5  # Threshold for requesting human labels


@dataclass
class TrainingResult:
    """Result from reward model training."""
    model_version: str
    training_loss: float
    validation_loss: float
    accuracy: float
    epochs_trained: int
    samples_used: int
    metadata: Dict[str, Any] = field(default_factory=dict)
    trained_at: datetime = field(default_factory=datetime.utcnow)


# ============================================================================
# Preference Dataset Creation
# ============================================================================

class PreferenceDatasetBuilder:
    """
    Builds preference datasets from trajectory comparisons.

    Creates trajectory pairs for human or automatic labeling using:
    - Random sampling for diverse comparisons
    - Stratified sampling for balanced coverage
    - Heuristic auto-labeling for easy cases
    """

    def __init__(self, config: Optional[RewardModelConfig] = None):
        self._config = config or RewardModelConfig()

    def create_random_pairs(
        self,
        trajectories: List[Dict[str, Any]],
        num_pairs: int,
        seed: Optional[int] = None,
    ) -> List[TrajectoryPair]:
        """
        Create random trajectory pairs for labeling.

        Args:
            trajectories: List of trajectories
            num_pairs: Number of pairs to create
            seed: Random seed for reproducibility

        Returns:
            List of TrajectoryPair
        """
        if seed is not None:
            random.seed(seed)

        pairs = []
        n = len(trajectories)

        for _ in range(num_pairs):
            idx_a, idx_b = random.sample(range(n), 2)
            pair = TrajectoryPair(
                trajectory_a=trajectories[idx_a],
                trajectory_b=trajectories[idx_b],
                metadata={
                    "sampling_method": "random",
                    "idx_a": idx_a,
                    "idx_b": idx_b,
                },
            )
            pairs.append(pair)

        return pairs

    def create_stratified_pairs(
        self,
        trajectories: List[Dict[str, Any]],
        num_pairs_per_bin: int,
    ) -> List[TrajectoryPair]:
        """
        Create stratified pairs based on trajectory quality bins.

        Ensures diverse comparisons across quality levels.

        Args:
            trajectories: List of trajectories
            num_pairs_per_bin: Number of pairs per quality bin

        Returns:
            List of TrajectoryPair
        """
        # Calculate quality scores
        scored_trajectories = []
        for traj in trajectories:
            score = self._quick_quality_score(traj)
            scored_trajectories.append((traj, score))

        # Bin by quality
        bins = {
            "low": [],      # 0.0 - 0.3
            "medium": [],   # 0.3 - 0.7
            "high": [],     # 0.7 - 1.0
        }

        for traj, score in scored_trajectories:
            if score < 0.3:
                bins["low"].append(traj)
            elif score < 0.7:
                bins["medium"].append(traj)
            else:
                bins["high"].append(traj)

        pairs = []

        # Create cross-bin pairs (more informative)
        cross_configs = [
            ("low", "medium"),
            ("low", "high"),
            ("medium", "high"),
        ]

        for bin_a, bin_b in cross_configs:
            for _ in range(num_pairs_per_bin):
                if bins[bin_a] and bins[bin_b]:
                    traj_a = random.choice(bins[bin_a])
                    traj_b = random.choice(bins[bin_b])
                    pairs.append(TrajectoryPair(
                        trajectory_a=traj_a,
                        trajectory_b=traj_b,
                        metadata={
                            "sampling_method": "stratified",
                            "bin_a": bin_a,
                            "bin_b": bin_b,
                        },
                    ))

        return pairs

    def create_adversarial_pairs(
        self,
        trajectories: List[Dict[str, Any]],
        num_pairs: int,
    ) -> List[TrajectoryPair]:
        """
        Create adversarial pairs (similar quality, harder to distinguish).

        Args:
            trajectories: List of trajectories
            num_pairs: Number of pairs to create

        Returns:
            List of TrajectoryPair
        """
        # Calculate quality scores
        scored_trajectories = [
            (traj, self._quick_quality_score(traj))
            for traj in trajectories
        ]

        pairs = []
        attempts = 0
        max_attempts = num_pairs * 10

        while len(pairs) < num_pairs and attempts < max_attempts:
            attempts += 1

            # Pick two trajectories
            traj_a, score_a = random.choice(scored_trajectories)
            traj_b, score_b = random.choice(scored_trajectories)

            # Ensure different trajectories
            if traj_a is traj_b:
                continue

            # Only keep if scores are similar (within 0.15)
            if abs(score_a - score_b) <= 0.15:
                pairs.append(TrajectoryPair(
                    trajectory_a=traj_a,
                    trajectory_b=traj_b,
                    metadata={
                        "sampling_method": "adversarial",
                        "score_a": score_a,
                        "score_b": score_b,
                        "score_diff": abs(score_a - score_b),
                    },
                ))

        return pairs

    def auto_label_pairs(
        self,
        pairs: List[TrajectoryPair],
    ) -> List[TrajectoryPair]:
        """
        Automatically label easy pairs using heuristics.

        Leaves ambiguous pairs for human labeling.

        Args:
            pairs: List of unlabeled trajectory pairs

        Returns:
            List of TrajectoryPair with auto_preferences set
        """
        for pair in pairs:
            score_a = self._quick_quality_score(pair.trajectory_a)
            score_b = self._quick_quality_score(pair.trajectory_b)

            score_diff = abs(score_a - score_b)

            # Auto-label if clear quality difference
            if score_diff >= 0.3:
                if score_a > score_b:
                    pair.auto_preference = PreferenceType.WIN
                else:
                    pair.auto_preference = PreferenceType.LOSE

                pair.labeler = "auto"
                pair.labeled_at = datetime.utcnow()

        return pairs

    def _quick_quality_score(self, trajectory: Dict[str, Any]) -> float:
        """Quick heuristic quality score for dataset building."""
        steps = trajectory.get("steps", [])
        num_steps = len(steps)

        if num_steps == 0:
            return 0.0

        score = 0.5

        # Step count factor
        if 3 <= num_steps <= 20:
            score += 0.2

        # Tool usage
        if any("action_parameters" in s for s in steps):
            score += 0.15

        # Completion
        completed = sum(1 for s in steps if s.get("status") == "completed")
        if completed / num_steps >= 0.8:
            score += 0.15

        # No errors
        if not any("error" in s.get("observation_content", "").lower() for s in steps):
            score += 0.1

        return max(0.0, min(1.0, score))


# ============================================================================
# Bradley-Terry Reward Model
# ============================================================================

class BradleyTerryRewardModel:
    """
    Bradley-Terry model for trajectory preference learning.

    Phase 3: Stub implementation with simulated training
    Phase 4+: Real PyTorch implementation with gradient descent

    The BT model learns a scalar reward for each trajectory such that:
    P(A > B) = sigmoid(reward(A) - reward(B))
    """

    def __init__(self, config: Optional[RewardModelConfig] = None):
        self._config = config or RewardModelConfig()
        self._is_trained = False
        self._model_weights: Optional[Dict[str, float]] = None
        self._training_history: List[TrainingResult] = []

    def train(
        self,
        pairs: List[TrajectoryPair],
    ) -> TrainingResult:
        """
        Train reward model on preference pairs.

        Args:
            pairs: List of labeled trajectory pairs

        Returns:
            TrainingResult with training metrics
        """
        # Phase 3: Stub - simulate training
        # Extract features and train
        num_pairs = len(pairs)
        labeled_pairs = [p for p in pairs if p.preference or p.auto_preference]

        if not labeled_pairs:
            return TrainingResult(
                model_version=self._config.model_name,
                training_loss=float('inf'),
                validation_loss=float('inf'),
                accuracy=0.0,
                epochs_trained=0,
                samples_used=0,
                metadata={"error": "No labeled pairs"},
            )

        # Simulate training process
        training_loss = 0.5
        validation_loss = 0.45
        accuracy = 0.75

        # Simulate weight extraction from trajectories
        # In real implementation, would train neural network
        self._model_weights = {
            "num_steps": 0.15,
            "tool_usage": 0.20,
            "completion_rate": 0.25,
            "error_rate": -0.30,
            "task_length": 0.10,
            "bias": 0.0,
        }

        self._is_trained = True

        result = TrainingResult(
            model_version=self._config.model_name,
            training_loss=training_loss,
            validation_loss=validation_loss,
            accuracy=accuracy,
            epochs_trained=self._config.epochs,
            samples_used=len(labeled_pairs),
            metadata={
                "model_weights": self._model_weights,
                "labeled_pairs": len(labeled_pairs),
                "auto_labeled": sum(1 for p in labeled_pairs if p.labeler == "auto"),
                "human_labeled": sum(1 for p in labeled_pairs if p.labeler == "human"),
                "simulated": True,  # Phase 3 marker
            },
        )

        self._training_history.append(result)
        return result

    def predict(
        self,
        trajectory: Dict[str, Any],
    ) -> float:
        """
        Predict reward score for trajectory.

        Args:
            trajectory: Trajectory data

        Returns:
            Reward score (0.0 to 1.0)
        """
        if not self._is_trained or not self._model_weights:
            # Return heuristic score if not trained
            return self._heuristic_score(trajectory)

        # Apply learned weights
        features = self._extract_features(trajectory)
        score = sum(
            features.get(k, 0.0) * v
            for k, v in self._model_weights.items()
            if k != "bias"
        )
        score += self._model_weights.get("bias", 0.0)

        # Apply sigmoid for 0-1 range
        import math
        score = 1.0 / (1.0 + math.exp(-score))

        return max(0.0, min(1.0, score))

    def predict_pair(
        self,
        trajectory_a: Dict[str, Any],
        trajectory_b: Dict[str, Any],
    ) -> Tuple[float, float, PreferenceType]:
        """
        Predict preference for a pair of trajectories.

        Args:
            trajectory_a: First trajectory
            trajectory_b: Second trajectory

        Returns:
            Tuple of (score_a, score_b, preference)
        """
        score_a = self.predict(trajectory_a)
        score_b = self.predict(trajectory_b)

        if abs(score_a - score_b) < 0.1:
            preference = PreferenceType.TIE
        elif score_a > score_b:
            preference = PreferenceType.WIN
        else:
            preference = PreferenceType.LOSE

        return score_a, score_b, preference

    def _extract_features(self, trajectory: Dict[str, Any]) -> Dict[str, float]:
        """Extract features for reward prediction."""
        steps = trajectory.get("steps", [])
        num_steps = len(steps)

        features = {
            "num_steps": min(num_steps / 20.0, 1.0),  # Normalize
            "tool_usage": 0.0,
            "completion_rate": 0.0,
            "error_rate": 0.0,
            "task_length": min(len(trajectory.get("task_description", "")) / 100.0, 1.0),
        }

        if num_steps > 0:
            features["tool_usage"] = sum(1 for s in steps if "action_parameters" in s) / num_steps
            features["completion_rate"] = sum(1 for s in steps if s.get("status") == "completed") / num_steps
            features["error_rate"] = sum(1 for s in steps if "error" in s.get("observation_content", "").lower()) / num_steps

        return features

    def _heuristic_score(self, trajectory: Dict[str, Any]) -> float:
        """Heuristic score for untrained model."""
        features = self._extract_features(trajectory)

        # Default weights (pre-trained heuristic)
        weights = {
            "num_steps": 0.15,
            "tool_usage": 0.20,
            "completion_rate": 0.35,
            "error_rate": -0.40,
            "task_length": 0.10,
        }

        score = sum(features.get(k, 0.0) * v for k, v in weights.items())
        return max(0.0, min(1.0, score))

    def save(self, path: str) -> None:
        """Save model to disk."""
        # Phase 3: Stub - simulate saving
        self._is_trained  # Access to check trained state

        data = {
            "config": {
                "model_name": self._config.model_name,
                "embedding_dim": self._config.embedding_dim,
                "hidden_dim": self._config.hidden_dim,
            },
            "weights": self._model_weights,
            "is_trained": self._is_trained,
            "training_history": [
                {
                    "model_version": r.model_version,
                    "training_loss": r.training_loss,
                    "validation_loss": r.validation_loss,
                    "accuracy": r.accuracy,
                    "epochs_trained": r.epochs_trained,
                    "samples_used": r.samples_used,
                    "trained_at": r.trained_at.isoformat(),
                }
                for r in self._training_history
            ],
        }

        with open(path, 'w') as f:
            json.dump(data, f, indent=2)

    def load(self, path: str) -> None:
        """Load model from disk."""
        with open(path) as f:
            data = json.load(f)

        self._model_weights = data.get("weights")
        self._is_trained = data.get("is_trained", False)


# ============================================================================
# Active Learning Loop
# ============================================================================

class ActiveLearningLoop:
    """
    Active learning loop for efficient human labeling.

    Iteratively selects most informative trajectory pairs for human
    labeling to maximize model improvement with minimal labeling effort.
    """

    def __init__(
        self,
        config: Optional[RewardModelConfig] = None,
        model: Optional[BradleyTerryRewardModel] = None,
    ):
        self._config = config or RewardModelConfig()
        self._model = model or BradleyTerryRewardModel(config)
        self._iteration = 0

    async def run(
        self,
        trajectories: List[Dict[str, Any]],
        human_labeler: Optional[Callable[[List[TrajectoryPair]], List[TrajectoryPair]]] = None,
        max_iterations: int = 10,
    ) -> List[TrainingResult]:
        """
        Run active learning loop.

        Args:
            trajectories: Pool of unlabeled trajectories
            human_labeler: Optional callback for human labeling
            max_iterations: Maximum number of iterations

        Returns:
            List of TrainingResult from each iteration
        """
        results = []
        dataset_builder = PreferenceDatasetBuilder(self._config)

        for iteration in range(max_iterations):
            self._iteration = iteration

            # 1. Create trajectory pairs
            if iteration == 0:
                # Start with random pairs
                pairs = dataset_builder.create_random_pairs(
                    trajectories,
                    num_pairs=self._config.active_learning_batch_size,
                )
            else:
                # Use uncertainty sampling
                pairs = self._uncertainty_sampling(
                    trajectories,
                    num_pairs=self._config.active_learning_batch_size,
                )

            # 2. Auto-label easy pairs
            pairs = dataset_builder.auto_label_pairs(pairs)

            # 3. Request human labels for ambiguous pairs (if labeler provided)
            if human_labeler:
                unlabeled = [p for p in pairs if not p.auto_preference]
                if unlabeled:
                    # In production, this would trigger UI for human labeling
                    # For now, simulate human labeling
                    await asyncio.sleep(0.01)  # Simulate human labeling time
                    labeled = human_labeler(unlabeled)
                    # Update pairs with human labels
                    labeled_map = {id(p.trajectory_a): p for p in labeled}
                    for pair in pairs:
                        human_pair = labeled_map.get(id(pair.trajectory_a))
                        if human_pair and human_pair.preference:
                            pair.preference = human_pair.preference
                            pair.labeler = "human"
                            pair.labeled_at = datetime.utcnow()

            # 4. Train model
            training_result = self._model.train(pairs)
            results.append(training_result)

            # Check convergence
            if iteration > 0 and training_result.accuracy >= 0.95:
                break

        return results

    def _uncertainty_sampling(
        self,
        trajectories: List[Dict[str, Any]],
        num_pairs: int,
    ) -> List[TrajectoryPair]:
        """
        Select pairs where model is most uncertain.

        Args:
            trajectories: Pool of trajectories
            num_pairs: Number of pairs to select

        Returns:
            List of TrajectoryPair with highest uncertainty
        """
        if not self._model._is_trained:
            # Fall back to random sampling if model not trained
            return PreferenceDatasetBuilder(self._config).create_random_pairs(
                trajectories,
                num_pairs=num_pairs,
            )

        # Calculate uncertainties
        uncertainties = []

        for i in range(min(100, len(trajectories))):  # Sample 100 candidates
            for j in range(i + 1, min(100, len(trajectories))):
                traj_a = trajectories[i]
                traj_b = trajectories[j]

                score_a, score_b, _ = self._model.predict_pair(traj_a, traj_b)

                # Uncertainty = 1 - |score_a - score_b|
                # Close scores = high uncertainty
                uncertainty = 1.0 - abs(score_a - score_b)

                uncertainties.append((uncertainty, traj_a, traj_b))

        # Sort by uncertainty (descending)
        uncertainties.sort(key=lambda x: x[0], reverse=True)

        # Create pairs from top uncertain comparisons
        pairs = []
        for uncertainty, traj_a, traj_b in uncertainties[:num_pairs]:
            pairs.append(TrajectoryPair(
                trajectory_a=traj_a,
                trajectory_b=traj_b,
                metadata={
                    "sampling_method": "uncertainty",
                    "uncertainty": uncertainty,
                },
            ))

        return pairs


# ============================================================================
# Model Serving
# ============================================================================

class RewardModelServer:
    """
    Model serving infrastructure for reward model inference.

    Phase 3: Stub implementation with in-memory serving
    Phase 4+: Real FastAPI/MLflow serving
    """

    def __init__(
        self,
        model: Optional[BradleyTerryRewardModel] = None,
    ):
        self._model = model or BradleyTerryRewardModel()
        self._is_serving = False

    def start(self) -> None:
        """Start the model server."""
        self._is_serving = True

    def stop(self) -> None:
        """Stop the model server."""
        self._is_serving = False

    def predict(
        self,
        trajectory: Dict[str, Any],
    ) -> float:
        """
        Get prediction from served model.

        Args:
            trajectory: Trajectory data

        Returns:
            Reward score
        """
        if not self._is_serving:
            raise RuntimeError("Server not running")

        return self._model.predict(trajectory)

    def predict_batch(
        self,
        trajectories: List[Dict[str, Any]],
    ) -> List[float]:
        """
        Batch prediction for efficiency.

        Args:
            trajectories: List of trajectory data

        Returns:
            List of reward scores
        """
        if not self._is_serving:
            raise RuntimeError("Server not running")

        return [self._model.predict(traj) for traj in trajectories]


# ============================================================================
# Convenience Functions
# ============================================================================

def train_reward_model(
    pairs: List[TrajectoryPair],
    config: Optional[RewardModelConfig] = None,
) -> TrainingResult:
    """
    Train reward model on preference pairs.

    Args:
        pairs: List of labeled trajectory pairs
        config: Optional configuration

    Returns:
        TrainingResult
    """
    model = BradleyTerryRewardModel(config)
    return model.train(pairs)


def create_preference_dataset(
    trajectories: List[Dict[str, Any]],
    num_pairs: int = 100,
    auto_label: bool = True,
) -> List[TrajectoryPair]:
    """
    Create preference dataset from trajectories.

    Args:
        trajectories: List of trajectories
        num_pairs: Number of pairs to create
        auto_label: Whether to auto-label easy pairs

    Returns:
        List of TrajectoryPair
    """
    builder = PreferenceDatasetBuilder()
    pairs = builder.create_stratified_pairs(trajectories, num_pairs_per_bin=num_pairs // 3)

    if auto_label:
        pairs = builder.auto_label_pairs(pairs)

    return pairs

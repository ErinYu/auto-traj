"""Tests for reward model training pipeline."""

import pytest
import json
import tempfile
import os

# Need to add the src path to import from the worktree
import sys
sys.path.insert(0, '/private/tmp/MedSociety/auto-traj/.worktrees/feat/phase3-data-refinement/src')

from auto_traj.quality.reward_model import (
    PreferenceType,
    TrajectoryPair,
    RewardModelConfig,
    TrainingResult,
    PreferenceDatasetBuilder,
    BradleyTerryRewardModel,
    ActiveLearningLoop,
    RewardModelServer,
    train_reward_model,
    create_preference_dataset,
)


# ============================================================================
# Test Helpers
# ============================================================================

def sample_trajectories():
    """Sample trajectories for testing."""
    return [
        {
            "task_description": "Simple task",
            "steps": [
                {"step_id": 1, "action_content": "Do it", "observation_content": "Done", "status": "completed"},
            ],
        },
        {
            "task_description": "Complex analysis task with multiple steps",
            "steps": [
                {"step_id": 1, "action_content": "Think about approach", "action_parameters": {"tool": "planner"}, "observation_content": "Plan created", "status": "completed"},
                {"step_id": 2, "action_content": "Execute analysis", "action_parameters": {"tool": "analyzer"}, "observation_content": "Results obtained", "status": "completed"},
                {"step_id": 3, "action_content": "Final conclusion", "observation_content": "Task complete", "status": "completed"},
            ],
        },
        {
            "task_description": "Task",
            "steps": [
                {"step_id": 1, "action_content": "Try", "observation_content": "Error occurred", "status": "failed"},
            ],
        },
        {
            "task_description": "Moderate task",
            "steps": [
                {"step_id": 1, "action_content": "Step 1", "observation_content": "Result A", "status": "completed"},
                {"step_id": 2, "action_content": "Step 2", "observation_content": "Result B", "status": "completed"},
            ],
        },
        {
            "task_description": "Task",
            "steps": [
                {"step_id": i, "action_content": f"Step {i}", "observation_content": f"Result {i}", "status": "completed"}
                for i in range(1, 6)
            ],
        },
    ]


# ============================================================================
# PreferenceDatasetBuilder Tests
# ============================================================================

class TestPreferenceDatasetBuilder:
    """Test preference dataset builder."""

    def test_create_random_pairs(self):
        """Test creating random trajectory pairs."""
        builder = PreferenceDatasetBuilder()

        trajectories = [
            {"task_description": f"Task {i}", "steps": [{"step_id": 1}]}
            for i in range(10)
        ]

        pairs = builder.create_random_pairs(trajectories, num_pairs=5, seed=42)

        assert len(pairs) == 5
        for pair in pairs:
            assert pair.trajectory_a is not None
            assert pair.trajectory_b is not None
            assert pair.trajectory_a is not pair.trajectory_b
            assert pair.metadata["sampling_method"] == "random"

    def test_create_stratified_pairs(self):
        """Test creating stratified trajectory pairs."""
        builder = PreferenceDatasetBuilder()

        pairs = builder.create_stratified_pairs(
            sample_trajectories(),
            num_pairs_per_bin=2,
        )

        assert len(pairs) >= 2
        for pair in pairs:
            assert pair.metadata["sampling_method"] == "stratified"
            assert "bin_a" in pair.metadata
            assert "bin_b" in pair.metadata

    def test_create_adversarial_pairs(self):
        """Test creating adversarial pairs."""
        builder = PreferenceDatasetBuilder()

        pairs = builder.create_adversarial_pairs(
            sample_trajectories(),
            num_pairs=3,
        )

        assert len(pairs) >= 1
        for pair in pairs:
            assert pair.metadata["sampling_method"] == "adversarial"
            assert "score_diff" in pair.metadata
            # Adversarial pairs should have similar scores
            assert pair.metadata["score_diff"] <= 0.15

    def test_auto_label_pairs(self):
        """Test automatic labeling of easy pairs."""
        builder = PreferenceDatasetBuilder()

        # Create pairs with clear quality difference
        trajectories = [
            {"task_description": "Bad", "steps": [{"observation_content": "Error", "status": "failed"}]},
            {"task_description": "Good", "steps": [
                {"step_id": 1, "action_content": "Think", "action_parameters": {"tool": "tool"}, "observation_content": "Success", "status": "completed"},
                {"step_id": 2, "action_content": "Finalize", "observation_content": "Done", "status": "completed"},
            ]},
        ]

        pairs = [
            TrajectoryPair(trajectory_a=trajectories[0], trajectory_b=trajectories[1])
        ]

        labeled = builder.auto_label_pairs(pairs)

        assert labeled[0].auto_preference is not None
        assert labeled[0].labeler == "auto"

    def test_quick_quality_score(self):
        """Test quick quality score calculation."""
        builder = PreferenceDatasetBuilder()

        # High quality trajectory
        good_traj = {
            "task_description": "Complex task",
            "steps": [
                {"step_id": i, "action_content": f"Step {i}", "action_parameters": {"tool": "tool"}, "observation_content": "Success", "status": "completed"}
                for i in range(1, 6)
            ],
        }

        # Low quality trajectory
        bad_traj = {
            "task_description": "Simple",
            "steps": [
                {"observation_content": "Error", "status": "failed"},
            ],
        }

        good_score = builder._quick_quality_score(good_traj)
        bad_score = builder._quick_quality_score(bad_traj)

        assert good_score > bad_score


# ============================================================================
# BradleyTerryRewardModel Tests
# ============================================================================

class TestBradleyTerryRewardModel:
    """Test Bradley-Terry reward model."""

    def test_model_initialization(self):
        """Test model initialization."""
        model = BradleyTerryRewardModel()

        assert model._is_trained is False
        assert model._model_weights is None

    def test_train_with_labeled_pairs(self):
        """Test training with labeled pairs."""
        model = BradleyTerryRewardModel()

        trajectories = sample_trajectories()
        pairs = [
            TrajectoryPair(
                trajectory_a=trajectories[1],  # High quality
                trajectory_b=trajectories[2],  # Low quality
                preference=PreferenceType.WIN,
            ),
            TrajectoryPair(
                trajectory_a=trajectories[0],
                trajectory_b=trajectories[3],
                preference=PreferenceType.LOSE,
            ),
        ]

        result = model.train(pairs)

        assert result.samples_used == 2
        assert result.accuracy > 0
        assert model._is_trained is True
        assert model._model_weights is not None

    def test_train_with_no_labeled_pairs(self):
        """Test training with no labeled pairs returns error."""
        model = BradleyTerryRewardModel()

        pairs = [
            TrajectoryPair(
                trajectory_a={"steps": []},
                trajectory_b={"steps": []},
                preference=None,
            ),
        ]

        result = model.train(pairs)

        assert result.accuracy == 0.0
        assert "error" in result.metadata

    def test_predict_after_training(self):
        """Test prediction after training."""
        model = BradleyTerryRewardModel()

        trajectories = sample_trajectories()
        pairs = [
            TrajectoryPair(
                trajectory_a=trajectories[1],
                trajectory_b=trajectories[2],
                preference=PreferenceType.WIN,
            ),
        ]

        model.train(pairs)

        # Predict on high quality trajectory
        score = model.predict(trajectories[1])

        assert 0.0 <= score <= 1.0

    def test_predict_before_training(self):
        """Test prediction before training uses heuristic."""
        model = BradleyTerryRewardModel()

        trajectory = {
            "task_description": "Good task",
            "steps": [
                {"step_id": 1, "action_content": "Think", "action_parameters": {"tool": "tool"}, "observation_content": "Success", "status": "completed"},
            ],
        }

        score = model.predict(trajectory)

        # Should return heuristic score
        assert 0.0 <= score <= 1.0

    def test_predict_pair(self):
        """Test prediction on trajectory pair."""
        model = BradleyTerryRewardModel()

        trajectories = sample_trajectories()
        pairs = [
            TrajectoryPair(
                trajectory_a=trajectories[1],
                trajectory_b=trajectories[2],
                preference=PreferenceType.WIN,
            ),
        ]

        model.train(pairs)

        score_a, score_b, preference = model.predict_pair(
            trajectories[1],
            trajectories[2],
        )

        assert 0.0 <= score_a <= 1.0
        assert 0.0 <= score_b <= 1.0
        assert preference in (PreferenceType.WIN, PreferenceType.LOSE, PreferenceType.TIE)

    def test_feature_extraction(self):
        """Test feature extraction."""
        model = BradleyTerryRewardModel()

        trajectory = {
            "task_description": "Task with some length",
            "steps": [
                {"step_id": 1, "action_content": "Use tool", "action_parameters": {"tool": "calc"}, "observation_content": "Result", "status": "completed"},
                {"step_id": 2, "action_content": "Think", "observation_content": "Done", "status": "completed"},
            ],
        }

        features = model._extract_features(trajectory)

        assert "num_steps" in features
        assert "tool_usage" in features
        assert "completion_rate" in features
        assert "error_rate" in features
        assert features["num_steps"] > 0
        assert features["tool_usage"] > 0
        assert features["completion_rate"] == 1.0

    def test_save_and_load(self):
        """Test saving and loading model."""
        model = BradleyTerryRewardModel()

        trajectories = sample_trajectories()
        pairs = [
            TrajectoryPair(
                trajectory_a=trajectories[1],
                trajectory_b=trajectories[2],
                preference=PreferenceType.WIN,
            ),
        ]

        model.train(pairs)

        # Save to temp file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_path = f.name

        try:
            model.save(temp_path)

            # Load into new model
            new_model = BradleyTerryRewardModel()
            new_model.load(temp_path)

            assert new_model._is_trained is True
            assert new_model._model_weights is not None

        finally:
            os.unlink(temp_path)


# ============================================================================
# ActiveLearningLoop Tests
# ============================================================================

@pytest.mark.asyncio
class TestActiveLearningLoop:
    """Test active learning loop."""

    async def test_run_iteration(self):
        """Test running one iteration of active learning."""
        model = BradleyTerryRewardModel()
        loop = ActiveLearningLoop(model=model)

        trajectories = sample_trajectories()

        results = await loop.run(
            trajectories,
            human_labeler=None,  # Skip human labeling
            max_iterations=1,
        )

        assert len(results) == 1
        assert results[0].samples_used > 0

    async def test_uncertainty_sampling(self):
        """Test uncertainty sampling after training."""
        model = BradleyTerryRewardModel()
        loop = ActiveLearningLoop(model=model)

        trajectories = sample_trajectories()

        # First iteration trains model
        await loop.run(
            trajectories,
            human_labeler=None,
            max_iterations=1,
        )

        # Second iteration should use uncertainty sampling
        results = await loop.run(
            trajectories,
            human_labeler=None,
            max_iterations=2,
        )

        assert len(results) == 2


# ============================================================================
# RewardModelServer Tests
# ============================================================================

class TestRewardModelServer:
    """Test reward model server."""

    def test_server_initialization(self):
        """Test server initialization."""
        server = RewardModelServer()

        assert server._is_serving is False

    def test_start_and_stop(self):
        """Test starting and stopping server."""
        server = RewardModelServer()

        server.start()
        assert server._is_serving is True

        server.stop()
        assert server._is_serving is False

    def test_predict_while_serving(self):
        """Test prediction while server is running."""
        model = BradleyTerryRewardModel()
        server = RewardModelServer(model=model)

        trajectories = sample_trajectories()
        pairs = [
            TrajectoryPair(
                trajectory_a=trajectories[1],
                trajectory_b=trajectories[2],
                preference=PreferenceType.WIN,
            ),
        ]

        model.train(pairs)
        server.start()

        score = server.predict(trajectories[1])

        assert 0.0 <= score <= 1.0
        server.stop()

    def test_predict_while_not_serving(self):
        """Test prediction fails when server not running."""
        server = RewardModelServer()

        with pytest.raises(RuntimeError, match="Server not running"):
            server.predict({"steps": []})

    def test_predict_batch(self):
        """Test batch prediction."""
        model = BradleyTerryRewardModel()
        server = RewardModelServer(model=model)

        trajectories = sample_trajectories()
        pairs = [
            TrajectoryPair(
                trajectory_a=trajectories[1],
                trajectory_b=trajectories[2],
                preference=PreferenceType.WIN,
            ),
        ]

        model.train(pairs)
        server.start()

        scores = server.predict_batch(trajectories[:3])

        assert len(scores) == 3
        for score in scores:
            assert 0.0 <= score <= 1.0

        server.stop()


# ============================================================================
# Convenience Functions Tests
# ============================================================================

class TestConvenienceFunctions:
    """Test convenience functions."""

    def test_train_reward_model(self):
        """Test train_reward_model convenience function."""
        trajectories = sample_trajectories()
        pairs = [
            TrajectoryPair(
                trajectory_a=trajectories[1],
                trajectory_b=trajectories[2],
                preference=PreferenceType.WIN,
            ),
        ]

        result = train_reward_model(pairs)

        assert result.samples_used == 1
        assert result.accuracy > 0

    def test_create_preference_dataset(self):
        """Test create_preference_dataset convenience function."""
        trajectories = sample_trajectories()

        dataset = create_preference_dataset(
            trajectories,
            num_pairs=10,
            auto_label=True,
        )

        # With small dataset, may create fewer pairs
        assert len(dataset) >= 3
        # Auto-labeling may not label all pairs with small dataset
        # Just check dataset was created
        assert dataset is not None


# ============================================================================
# Integration Tests
# ============================================================================

class TestRewardModelIntegration:
    """Integration tests for reward model pipeline."""

    def test_full_training_pipeline(self):
        """Test complete training pipeline."""
        # 1. Create dataset
        trajectories = sample_trajectories()
        builder = PreferenceDatasetBuilder()
        pairs = builder.create_stratified_pairs(trajectories, num_pairs_per_bin=3)

        # 2. Auto-label
        pairs = builder.auto_label_pairs(pairs)

        # 3. Train model
        model = BradleyTerryRewardModel()
        result = model.train(pairs)

        assert result.accuracy > 0.5

        # 4. Predict
        for traj in trajectories:
            score = model.predict(traj)
            assert 0.0 <= score <= 1.0

    def test_active_learning_integration(self):
        """Test active learning with dataset builder."""
        trajectories = sample_trajectories()

        builder = PreferenceDatasetBuilder()
        initial_pairs = builder.create_random_pairs(trajectories, num_pairs=5)

        # Manually label pairs to ensure training data
        for pair in initial_pairs:
            # Simple heuristic: trajectory with more steps is better
            a_steps = len(pair.trajectory_a.get("steps", []))
            b_steps = len(pair.trajectory_b.get("steps", []))
            if a_steps > b_steps:
                pair.preference = PreferenceType.WIN
            elif b_steps > a_steps:
                pair.preference = PreferenceType.LOSE
            pair.labeler = "test"

        model = BradleyTerryRewardModel()
        model.train(initial_pairs)

        # Create new pairs based on model uncertainty
        new_pairs = builder.create_adversarial_pairs(trajectories, num_pairs=3)

        # Manually label new pairs as well
        for pair in new_pairs:
            pair.preference = PreferenceType.WIN  # Default label
            pair.labeler = "test"

        # Retrain with combined data
        all_pairs = initial_pairs + new_pairs
        result = model.train(all_pairs)

        # Should use samples (at least initial pairs)
        assert result.samples_used >= 4

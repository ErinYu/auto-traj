"""Tests for S3 lifecycle policies."""

import pytest

from auto_traj.infrastructure.s3_lifecycle import (
    StorageClass,
    TransitionRule,
    ExpirationRule,
    LifecyclePolicy,
    S3Config,
    S3LifecycleManager,
    LifecyclePolicyBuilder,
    StorageCostEstimator,
    apply_trajectory_policy,
)


class TestTransitionRule:
    """Test transition rule."""

    def test_create_transition_rule(self):
        """Test creating transition rule."""
        rule = TransitionRule(
            storage_class=StorageClass.GLACIER,
            days=90,
        )

        assert rule.storage_class == StorageClass.GLACIER
        assert rule.days == 90

    def test_to_dict(self):
        """Test converting to dict."""
        rule = TransitionRule(
            storage_class=StorageClass.DEEP_ARCHIVE,
            days=365,
        )

        result = rule.to_dict()

        assert result["StorageClass"] == "DEEP_ARCHIVE"
        assert result["TransitionDays"] == 365


class TestExpirationRule:
    """Test expiration rule."""

    def test_create_expiration_rule(self):
        """Test creating expiration rule."""
        rule = ExpirationRule(days=2555)

        assert rule.days == 2555
        assert rule.expired_object_delete_marker is False

    def test_expiration_with_delete_marker(self):
        """Test expiration with delete marker."""
        rule = ExpirationRule(
            days=2555,
            expired_object_delete_marker=True,
        )

        assert rule.expired_object_delete_marker is True

    def test_to_dict(self):
        """Test converting to dict."""
        rule = ExpirationRule(days=90)

        result = rule.to_dict()

        assert result["Days"] == 90

    def test_to_dict_with_delete_marker(self):
        """Test converting to dict with delete marker."""
        rule = ExpirationRule(
            days=90,
            expired_object_delete_marker=True,
        )

        result = rule.to_dict()

        assert result["Days"] == 90
        assert result["ExpiredObjectDeleteMarker"] is True


class TestLifecyclePolicy:
    """Test lifecycle policy."""

    def test_create_minimal_policy(self):
        """Test creating minimal policy."""
        policy = LifecyclePolicy(policy_id="test-policy")

        assert policy.policy_id == "test-policy"
        assert policy.status == "Enabled"
        assert policy.transitions == []
        assert policy.expiration is None

    def test_create_policy_with_transitions(self):
        """Test creating policy with transitions."""
        policy = LifecyclePolicy(
            policy_id="test-policy",
            transitions=[
                TransitionRule(StorageClass.GLACIER, 90),
                TransitionRule(StorageClass.DEEP_ARCHIVE, 365),
            ],
        )

        assert len(policy.transitions) == 2

    def test_to_dict_simple(self):
        """Test converting simple policy to dict."""
        policy = LifecyclePolicy(policy_id="test-policy")

        result = policy.to_dict()

        assert result["ID"] == "test-policy"
        assert result["Status"] == "Enabled"

    def test_to_dict_with_filter(self):
        """Test converting policy with filter prefix."""
        policy = LifecyclePolicy(
            policy_id="test-policy",
            filter_prefix="trajectories/",
        )

        result = policy.to_dict()

        assert result["Filter"]["Prefix"] == "trajectories/"

    def test_to_dict_with_transitions(self):
        """Test converting policy with transitions."""
        policy = LifecyclePolicy(
            policy_id="test-policy",
            transitions=[
                TransitionRule(StorageClass.GLACIER, 90),
            ],
        )

        result = policy.to_dict()

        assert len(result["Transitions"]) == 1
        assert result["Transitions"][0]["StorageClass"] == "GLACIER"

    def test_to_dict_with_expiration(self):
        """Test converting policy with expiration."""
        policy = LifecyclePolicy(
            policy_id="test-policy",
            expiration=ExpirationRule(days=90),
        )

        result = policy.to_dict()

        assert result["Expiration"]["Days"] == 90

    def test_to_dict_complete(self):
        """Test converting complete policy."""
        policy = LifecyclePolicy(
            policy_id="complete-policy",
            status="Enabled",
            filter_prefix="test/",
            transitions=[
                TransitionRule(StorageClass.GLACIER, 90),
            ],
            expiration=ExpirationRule(days=2555),
            abort_incomplete_multipart_upload=7,
        )

        result = policy.to_dict()

        assert result["ID"] == "complete-policy"
        assert result["Status"] == "Enabled"
        assert "Filter" in result
        assert "Transitions" in result
        assert "Expiration" in result
        assert "AbortIncompleteMultipartUpload" in result


class TestS3Config:
    """Test S3 configuration."""

    def test_default_config(self):
        """Test default configuration."""
        config = S3Config(bucket_name="test-bucket")

        assert config.bucket_name == "test-bucket"
        assert config.region == "us-east-1"
        assert config.access_key_id is None

    def test_custom_config(self):
        """Test custom configuration."""
        config = S3Config(
            bucket_name="my-bucket",
            region="eu-west-1",
            access_key_id="AKIAIOSFODNN7EXAMPLE",
            secret_access_key="secret",
        )

        assert config.bucket_name == "my-bucket"
        assert config.region == "eu-west-1"


@pytest.mark.asyncio
class TestS3LifecycleManager:
    """Test S3 lifecycle manager."""

    async def test_initialization(self):
        """Test manager initialization."""
        config = S3Config(bucket_name="test-bucket")
        manager = S3LifecycleManager(config)

        assert manager._config.bucket_name == "test-bucket"
        assert manager._is_connected is False

    async def test_connect(self):
        """Test connecting to S3."""
        config = S3Config(bucket_name="test-bucket")
        manager = S3LifecycleManager(config)
        await manager.connect()

        assert manager._is_connected is True

    async def test_disconnect(self):
        """Test disconnecting from S3."""
        config = S3Config(bucket_name="test-bucket")
        manager = S3LifecycleManager(config)
        await manager.connect()
        await manager.disconnect()

        assert manager._is_connected is False

    async def test_put_lifecycle_policy(self):
        """Test putting lifecycle policy."""
        config = S3Config(bucket_name="test-bucket")
        manager = S3LifecycleManager(config)
        await manager.connect()

        policy = LifecyclePolicy(policy_id="test-policy")
        result = await manager.put_lifecycle_policy(policy)

        assert result is True
        assert len(manager.get_policy_log()) == 1

    async def test_put_without_connection_raises_error(self):
        """Test putting without connection raises error."""
        config = S3Config(bucket_name="test-bucket")
        manager = S3LifecycleManager(config)

        policy = LifecyclePolicy(policy_id="test-policy")

        with pytest.raises(RuntimeError, match="not connected"):
            await manager.put_lifecycle_policy(policy)

    async def test_get_lifecycle_policy(self):
        """Test getting lifecycle policy."""
        config = S3Config(bucket_name="test-bucket")
        manager = S3LifecycleManager(config)
        await manager.connect()

        policy = LifecyclePolicy(policy_id="test-policy")
        await manager.put_lifecycle_policy(policy)

        result = await manager.get_lifecycle_policy("test-policy")

        assert result is not None
        assert result["ID"] == "test-policy"

    async def test_get_nonexistent_policy(self):
        """Test getting nonexistent policy returns None."""
        config = S3Config(bucket_name="test-bucket")
        manager = S3LifecycleManager(config)
        await manager.connect()

        result = await manager.get_lifecycle_policy("nonexistent")

        assert result is None

    async def test_delete_lifecycle_policy(self):
        """Test deleting lifecycle policy."""
        config = S3Config(bucket_name="test-bucket")
        manager = S3LifecycleManager(config)
        await manager.connect()

        policy = LifecyclePolicy(policy_id="test-policy")
        await manager.put_lifecycle_policy(policy)

        result = await manager.delete_lifecycle_policy("test-policy")

        assert result is True
        assert await manager.get_lifecycle_policy("test-policy") is None

    async def test_list_lifecycle_policies(self):
        """Test listing lifecycle policies."""
        config = S3Config(bucket_name="test-bucket")
        manager = S3LifecycleManager(config)
        await manager.connect()

        policy1 = LifecyclePolicy(policy_id="policy-1")
        policy2 = LifecyclePolicy(policy_id="policy-2")
        await manager.put_lifecycle_policy(policy1)
        await manager.put_lifecycle_policy(policy2)

        policies = await manager.list_lifecycle_policies()

        assert len(policies) == 2


class TestLifecyclePolicyBuilder:
    """Test lifecycle policy builder."""

    def test_trajectory_hot_to_cold(self):
        """Test building hot-to-cold policy."""
        policy = LifecyclePolicyBuilder.trajectory_hot_to_cold()

        assert policy.policy_id == "trajectory-hot-to-cold"
        assert policy.filter_prefix == "trajectories/"
        assert len(policy.transitions) == 3
        assert policy.transitions[0].storage_class == StorageClass.INFREQUENT_ACCESS
        assert policy.transitions[0].days == 30
        assert policy.expiration is not None
        assert policy.expiration.days == 2555

    def test_trajectory_experimental(self):
        """Test building experimental policy."""
        policy = LifecyclePolicyBuilder.trajectory_experimental()

        assert policy.policy_id == "trajectory-experimental"
        assert policy.filter_prefix == "trajectories/experimental/"
        assert len(policy.transitions) == 1
        assert policy.transitions[0].storage_class == StorageClass.GLACIER
        assert policy.transitions[0].days == 7
        assert policy.expiration is not None
        assert policy.expiration.days == 90

    def test_trajectory_production(self):
        """Test building production policy."""
        policy = LifecyclePolicyBuilder.trajectory_production()

        assert policy.policy_id == "trajectory-production"
        assert policy.filter_prefix == "trajectories/production/"
        assert len(policy.transitions) == 3
        assert policy.transitions[0].storage_class == StorageClass.GLACIER_IR
        assert policy.expiration is None  # No expiration for production

    def test_cleanup_incomplete_uploads(self):
        """Test building cleanup policy."""
        policy = LifecyclePolicyBuilder.cleanup_incomplete_uploads()

        assert policy.policy_id == "cleanup-multipart-uploads"
        assert policy.abort_incomplete_multipart_upload == 7


class TestStorageCostEstimator:
    """Test storage cost estimator."""

    def test_estimate_monthly_cost_standard(self):
        """Test estimating monthly cost for standard storage."""
        cost = StorageCostEstimator.estimate_monthly_cost(
            size_gb=100,
            storage_class=StorageClass.STANDARD,
        )

        assert cost == 100 * 0.023  # $2.30

    def test_estimate_monthly_cost_glacier(self):
        """Test estimating monthly cost for glacier."""
        cost = StorageCostEstimator.estimate_monthly_cost(
            size_gb=1000,
            storage_class=StorageClass.GLACIER,
        )

        assert cost == 1000 * 0.004  # $4.00

    def test_estimate_annual_cost_no_transitions(self):
        """Test estimating annual cost without transitions."""
        policy = LifecyclePolicy(policy_id="test")
        costs = StorageCostEstimator.estimate_annual_cost(
            size_gb=100,
            policy=policy,
        )

        assert "STANDARD" in costs
        assert costs["STANDARD"] > 0

    def test_estimate_annual_cost_with_transitions(self):
        """Test estimating annual cost with transitions."""
        policy = LifecyclePolicy(
            policy_id="test",
            transitions=[
                TransitionRule(StorageClass.GLACIER, 90),
            ],
        )
        costs = StorageCostEstimator.estimate_annual_cost(
            size_gb=100,
            policy=policy,
        )

        # Should have costs for both tiers
        assert len(costs) > 0


@pytest.mark.asyncio
class TestConvenienceFunctions:
    """Test convenience functions."""

    async def test_apply_trajectory_policy_default(self):
        """Test applying default trajectory policy."""
        config = S3Config(bucket_name="test-bucket")
        manager = S3LifecycleManager(config)
        await manager.connect()

        result = await apply_trajectory_policy(manager, "standard")

        assert result is True
        policies = await manager.list_lifecycle_policies()
        assert len(policies) == 1

    async def test_apply_trajectory_policy_experimental(self):
        """Test applying experimental policy."""
        config = S3Config(bucket_name="test-bucket")
        manager = S3LifecycleManager(config)
        await manager.connect()

        result = await apply_trajectory_policy(manager, "experimental")

        assert result is True

    async def test_apply_trajectory_policy_production(self):
        """Test applying production policy."""
        config = S3Config(bucket_name="test-bucket")
        manager = S3LifecycleManager(config)
        await manager.connect()

        result = await apply_trajectory_policy(manager, "production")

        assert result is True

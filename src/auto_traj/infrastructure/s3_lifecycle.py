"""
S3 Lifecycle Policies for trajectory data archiving.

Research insights from deepened plan:
- S3 for long-term trajectory storage
- Lifecycle policies for cost optimization
- Glacier/Deep Archive for cold data
- Automatic transitions based on age

Phase 2 capabilities:
- Stub S3 client
- Lifecycle policy configuration
- Archive transition rules
- Cost estimation utilities
"""

import asyncio
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum


class StorageClass(str, Enum):
    """S3 storage classes."""
    STANDARD = "STANDARD"
    INFREQUENT_ACCESS = "STANDARD_IA"
    INTELLIGENT_TIERING = "INTELLIGENT_TIERING"
    GLACIER = "GLACIER"
    DEEP_ARCHIVE = "DEEP_ARCHIVE"
    GLACIER_IR = "GLACIER_IR"


class TransitionAction(str, Enum):
    """Lifecycle transition actions."""
    TRANSITION = "transition"
    EXPIRATION = "expiration"


@dataclass
class TransitionRule:
    """S3 lifecycle transition rule."""
    storage_class: StorageClass
    days: int

    def to_dict(self) -> Dict[str, Any]:
        """Convert to AWS SDK format."""
        return {
            "StorageClass": self.storage_class.value,
            "TransitionDays": self.days,
        }


@dataclass
class ExpirationRule:
    """S3 lifecycle expiration rule."""
    days: int
    expired_object_delete_marker: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convert to AWS SDK format."""
        result = {"Days": self.days}
        if self.expired_object_delete_marker:
            result["ExpiredObjectDeleteMarker"] = True
        return result


@dataclass
class LifecyclePolicy:
    """S3 lifecycle policy configuration."""
    policy_id: str
    status: str = "Enabled"  # Enabled or Suspended
    filter_prefix: Optional[str] = None
    transitions: List[TransitionRule] = field(default_factory=list)
    expiration: Optional[ExpirationRule] = None
    noncurrent_version_transitions: List[TransitionRule] = field(default_factory=list)
    noncurrent_version_expiration: Optional[ExpirationRule] = None
    abort_incomplete_multipart_upload: Optional[int] = None  # days

    def to_dict(self) -> Dict[str, Any]:
        """Convert to AWS SDK format."""
        rule = {
            "ID": self.policy_id,
            "Status": self.status,
        }

        if self.filter_prefix:
            rule["Filter"] = {"Prefix": self.filter_prefix}

        if self.transitions:
            rule["Transitions"] = [t.to_dict() for t in self.transitions]

        if self.expiration:
            rule["Expiration"] = self.expiration.to_dict()

        if self.noncurrent_version_transitions:
            rule["NoncurrentVersionTransitions"] = [
                t.to_dict() for t in self.noncurrent_version_transitions
            ]

        if self.noncurrent_version_expiration:
            rule["NoncurrentVersionExpiration"] = self.noncurrent_version_expiration.to_dict()

        if self.abort_incomplete_multipart_upload:
            rule["AbortIncompleteMultipartUpload"] = {
                "DaysAfterInitiation": self.abort_incomplete_multipart_upload
            }

        return rule


@dataclass
class S3Config:
    """S3 connection configuration."""
    bucket_name: str
    region: str = "us-east-1"
    access_key_id: Optional[str] = None
    secret_access_key: Optional[str] = None
    endpoint_url: Optional[str] = None  # For S3-compatible services


class S3LifecycleManager:
    """
    Manage S3 lifecycle policies for trajectory data.

    Phase 2: Stub implementation
    Phase 3+: Real boto3 library integration
    """

    def __init__(self, config: S3Config):
        self._config = config
        self._is_connected = False
        self._policy_log: List[Dict[str, Any]] = []

    async def connect(self) -> None:
        """Connect to S3."""
        # Phase 2: Stub
        await asyncio.sleep(0.01)
        self._is_connected = True

    async def disconnect(self) -> None:
        """Disconnect from S3."""
        self._is_connected = False

    async def put_lifecycle_policy(
        self,
        policy: LifecyclePolicy,
    ) -> bool:
        """
        Apply lifecycle policy to bucket.

        Args:
            policy: Lifecycle policy to apply

        Returns:
            True if applied successfully
        """
        if not self._is_connected:
            raise RuntimeError("S3 client not connected")

        # Phase 2: Stub - log policy
        self._policy_log.append(policy.to_dict())
        return True

    async def get_lifecycle_policy(
        self,
        policy_id: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Get lifecycle policy by ID.

        Args:
            policy_id: Policy ID

        Returns:
            Policy configuration or None if not found
        """
        if not self._is_connected:
            raise RuntimeError("S3 client not connected")

        # Phase 2: Stub - check log
        for policy in self._policy_log:
            if policy.get("ID") == policy_id:
                return policy
        return None

    async def delete_lifecycle_policy(self, policy_id: str) -> bool:
        """
        Delete lifecycle policy.

        Args:
            policy_id: Policy ID to delete

        Returns:
            True if deleted successfully
        """
        if not self._is_connected:
            raise RuntimeError("S3 client not connected")

        # Phase 2: Stub - remove from log
        self._policy_log = [p for p in self._policy_log if p.get("ID") != policy_id]
        return True

    async def list_lifecycle_policies(self) -> List[Dict[str, Any]]:
        """List all lifecycle policies."""
        if not self._is_connected:
            raise RuntimeError("S3 client not connected")

        return self._policy_log.copy()

    def get_policy_log(self) -> List[Dict[str, Any]]:
        """Get policy log (for testing)."""
        return self._policy_log.copy()


class LifecyclePolicyBuilder:
    """Build lifecycle policies for trajectory data."""

    @staticmethod
    def trajectory_hot_to_cold(
        policy_id: str = "trajectory-hot-to-cold",
    ) -> LifecyclePolicy:
        """
        Create policy for transitioning trajectory data from hot to cold storage.

        Timeline:
        - 0 days: STANDARD
        - 30 days: STANDARD_IA (infrequent access)
        - 90 days: GLACIER
        - 365 days: DEEP_ARCHIVE
        - 2555 days (7 years): EXPIRE

        Returns:
            Lifecycle policy
        """
        return LifecyclePolicy(
            policy_id=policy_id,
            status="Enabled",
            filter_prefix="trajectories/",
            transitions=[
                TransitionRule(StorageClass.INFREQUENT_ACCESS, 30),
                TransitionRule(StorageClass.GLACIER, 90),
                TransitionRule(StorageClass.DEEP_ARCHIVE, 365),
            ],
            expiration=ExpirationRule(days=2555),  # 7 years
        )

    @staticmethod
    def trajectory_experimental(
        policy_id: str = "trajectory-experimental",
    ) -> LifecyclePolicy:
        """
        Create policy for experimental trajectory data (shorter retention).

        Timeline:
        - 0 days: STANDARD
        - 7 days: GLACIER
        - 90 days: EXPIRE

        Returns:
            Lifecycle policy
        """
        return LifecyclePolicy(
            policy_id=policy_id,
            status="Enabled",
            filter_prefix="trajectories/experimental/",
            transitions=[
                TransitionRule(StorageClass.GLACIER, 7),
            ],
            expiration=ExpirationRule(days=90),
        )

    @staticmethod
    def trajectory_production(
        policy_id: str = "trajectory-production",
    ) -> LifecyclePolicy:
        """
        Create policy for production trajectory data (longer retention).

        Timeline:
        - 0 days: STANDARD
        - 90 days: GLACIER_IR (instant retrieval)
        - 180 days: GLACIER
        - 365 days: DEEP_ARCHIVE
        - No expiration (keep forever)

        Returns:
            Lifecycle policy
        """
        return LifecyclePolicy(
            policy_id=policy_id,
            status="Enabled",
            filter_prefix="trajectories/production/",
            transitions=[
                TransitionRule(StorageClass.GLACIER_IR, 90),
                TransitionRule(StorageClass.GLACIER, 180),
                TransitionRule(StorageClass.DEEP_ARCHIVE, 365),
            ],
            expiration=None,  # No expiration
        )

    @staticmethod
    def cleanup_incomplete_uploads(
        policy_id: str = "cleanup-multipart-uploads",
    ) -> LifecyclePolicy:
        """
        Create policy to abort incomplete multipart uploads.

        Returns:
            Lifecycle policy
        """
        return LifecyclePolicy(
            policy_id=policy_id,
            status="Enabled",
            abort_incomplete_multipart_upload=7,  # 7 days
        )


class StorageCostEstimator:
    """Estimate S3 storage costs."""

    # Prices per GB/month (us-east-1, approximate)
    STORAGE_PRICES = {
        StorageClass.STANDARD: 0.023,
        StorageClass.INFREQUENT_ACCESS: 0.0125,
        StorageClass.INTELLIGENT_TIERING: 0.023,
        StorageClass.GLACIER: 0.004,
        StorageClass.DEEP_ARCHIVE: 0.00099,
        StorageClass.GLACIER_IR: 0.004,
    }

    @classmethod
    def estimate_monthly_cost(
        cls,
        size_gb: float,
        storage_class: StorageClass,
    ) -> float:
        """
        Estimate monthly storage cost.

        Args:
            size_gb: Size in GB
            storage_class: Storage class

        Returns:
            Estimated monthly cost in USD
        """
        price_per_gb = cls.STORAGE_PRICES.get(storage_class, 0.023)
        return size_gb * price_per_gb

    @classmethod
    def estimate_annual_cost(
        cls,
        size_gb: float,
        policy: LifecyclePolicy,
    ) -> Dict[str, float]:
        """
        Estimate annual cost with lifecycle policy.

        Args:
            size_gb: Initial size in GB
            policy: Lifecycle policy

        Returns:
            Dict mapping storage class to annual cost
        """
        costs = {}

        # Simplified model: assume data stays at each tier for the transition period
        if not policy.transitions:
            costs[StorageClass.STANDARD] = cls.estimate_monthly_cost(size_gb, StorageClass.STANDARD) * 12
            return costs

        # Calculate time in each tier
        prev_days = 0
        for transition in policy.transitions:
            days_in_tier = transition.days - prev_days
            months_in_tier = days_in_tier / 30
            cost = cls.estimate_monthly_cost(size_gb, transition.storage_class) * months_in_tier
            costs[transition.storage_class.value] = costs.get(transition.storage_class.value, 0) + cost
            prev_days = transition.days

        # Remaining time in final tier
        if policy.expiration:
            remaining_days = policy.expiration.days - prev_days
        else:
            remaining_days = 365 - prev_days  # Assume 1 year

        months_remaining = remaining_days / 30
        final_class = policy.transitions[-1].storage_class if policy.transitions else StorageClass.STANDARD
        cost = cls.estimate_monthly_cost(size_gb, final_class) * months_remaining
        costs[final_class.value] = costs.get(final_class.value, 0) + cost

        return costs


# Convenience functions

async def apply_trajectory_policy(
    manager: S3LifecycleManager,
    policy_type: str = "standard",
) -> bool:
    """
    Apply trajectory lifecycle policy.

    Args:
        manager: S3 lifecycle manager
        policy_type: Type of policy (standard, experimental, production)

    Returns:
        True if applied successfully
    """
    if policy_type == "experimental":
        policy = LifecyclePolicyBuilder.trajectory_experimental()
    elif policy_type == "production":
        policy = LifecyclePolicyBuilder.trajectory_production()
    else:
        policy = LifecyclePolicyBuilder.trajectory_hot_to_cold()

    return await manager.put_lifecycle_policy(policy)

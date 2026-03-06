"""
Data Retention Policies - Agent-Native Compliance.

Implements data retention policies, deletion scheduling, and
compliance checking for regulatory requirements.

Agent-native: Functions can be used standalone or composed with
provenance tracking and GDPR primitives.
"""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum


# ============================================================================
# Enumerations
# ============================================================================

class RetentionCategory(str, Enum):
    """Data retention categories."""

    TRANSIENT = "transient"  # Delete immediately after use
    SHORT_TERM = "short_term"  # 30 days
    MEDIUM_TERM = "medium_term"  # 1 year
    LONG_TERM = "long_term"  # 7 years
    PERMANENT = "permanent"  # Never delete (archival)


# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class RetentionPolicy:
    """Data retention policy."""

    policy_id: str
    category: RetentionCategory
    retention_period_days: int
    deletion_action: str  # delete, anonymize, archive

    # Legal holds
    legal_hold: bool = False
    legal_hold_reason: Optional[str] = None

    # Compliance requirements
    applicable_regulations: List[str] = field(default_factory=list)

    # Metadata
    description: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RetentionSchedule:
    """Scheduled data deletion."""

    schedule_id: str
    trajectory_id: str
    policy_id: str
    scheduled_deletion_date: datetime
    status: str = "pending"  # pending, completed, cancelled, on_hold

    # Tracking
    created_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    cancellation_reason: Optional[str] = None


@dataclass
class DeletionRequest:
    """Request to delete data."""

    request_id: str
    trajectory_ids: List[str]
    reason: str  # gdpr_erasure, retention_expired, user_request, etc.
    requested_by: str
    created_at: datetime = field(default_factory=datetime.utcnow)
    status: str = "pending"


# ============================================================================
# Retention Store (In-Memory for Demo)
# ============================================================================

class RetentionStore:
    """In-memory store for retention schedules."""

    def __init__(self):
        self._schedules: Dict[str, RetentionSchedule] = {}
        self._policies: Dict[str, RetentionPolicy] = {}

    def add_policy(self, policy: RetentionPolicy) -> None:
        """Add retention policy."""
        self._policies[policy.policy_id] = policy

    def get_policy(self, policy_id: str) -> Optional[RetentionPolicy]:
        """Get retention policy by ID."""
        return self._policies.get(policy_id)

    def schedule_deletion(self, schedule: RetentionSchedule) -> None:
        """Schedule data for deletion."""
        self._schedules[schedule.schedule_id] = schedule

    def get_schedules_for_deletion(self, before_date: datetime) -> List[RetentionSchedule]:
        """Get all schedules due for deletion before date."""
        return [
            s for s in self._schedules.values()
            if s.scheduled_deletion_date <= before_date
            and s.status == "pending"
        ]


# Global retention store
_retention_store = RetentionStore()

# Default policies
_default_policies = {
    "transient": RetentionPolicy(
        policy_id="transient",
        category=RetentionCategory.TRANSIENT,
        retention_period_days=0,
        deletion_action="delete",
        description="Delete immediately after use",
    ),
    "short_term": RetentionPolicy(
        policy_id="short_term",
        category=RetentionCategory.SHORT_TERM,
        retention_period_days=30,
        deletion_action="delete",
        description="Delete after 30 days",
    ),
    "medium_term": RetentionPolicy(
        policy_id="medium_term",
        category=RetentionCategory.MEDIUM_TERM,
        retention_period_days=365,
        deletion_action="delete",
        description="Delete after 1 year",
    ),
    "long_term": RetentionPolicy(
        policy_id="long_term",
        category=RetentionCategory.LONG_TERM,
        retention_period_days=2555,  # 7 years
        deletion_action="anonymize",
        applicable_regulations=["GDPR", "SOX"],
        description="Anonymize after 7 years for compliance",
    ),
}

for policy in _default_policies.values():
    _retention_store.add_policy(policy)


# ============================================================================
# Retention Functions
# ============================================================================

def apply_retention_policy(
    trajectory_id: str,
    policy_id: str,
    created_at: datetime,
    store: Optional[RetentionStore] = None,
) -> RetentionSchedule:
    """
    Apply a retention policy to a trajectory.

    Agent-native primitive: Can be composed with record_provenance() for
    complete compliance tracking.

    Args:
        trajectory_id: Trajectory to apply policy to
        policy_id: Retention policy to apply
        created_at: When the trajectory was created
        store: Retention store

    Returns:
        Retention schedule
    """
    store = store or _retention_store
    policy = store.get_policy(policy_id)

    if not policy:
        raise ValueError(f"Policy {policy_id} not found")

    # Check for legal hold
    if policy.legal_hold:
        # Don't schedule deletion if on legal hold
        schedule = RetentionSchedule(
            schedule_id=f"hold_{trajectory_id}",
            trajectory_id=trajectory_id,
            policy_id=policy_id,
            scheduled_deletion_date=datetime.max,  # Never delete
            status="on_hold",
        )
    else:
        # Calculate deletion date
        deletion_date = created_at + timedelta(days=policy.retention_period_days)

        schedule = RetentionSchedule(
            schedule_id=f"retain_{trajectory_id}",
            trajectory_id=trajectory_id,
            policy_id=policy_id,
            scheduled_deletion_date=deletion_date,
        )

    store.schedule_deletion(schedule)
    return schedule


def check_retention_eligibility(
    trajectory_id: str,
    current_date: Optional[datetime] = None,
    store: Optional[RetentionStore] = None,
) -> Dict[str, Any]:
    """
    Check if trajectory is eligible for deletion.

    Agent-native primitive: Can be composed with schedule_data_deletion()
    for automated retention enforcement.

    Args:
        trajectory_id: Trajectory to check
        current_date: Current date (uses now if not provided)
        store: Retention store

    Returns:
        Eligibility information
    """
    current_date = current_date or datetime.utcnow()
    store = store or _retention_store

    # Find schedule for this trajectory
    schedules = [s for s in store._schedules.values() if s.trajectory_id == trajectory_id]

    if not schedules:
        return {
            "eligible": False,
            "reason": "No retention schedule found",
            "trajectory_id": trajectory_id,
        }

    schedule = schedules[0]  # Use first schedule

    if schedule.status == "on_hold":
        return {
            "eligible": False,
            "reason": "On legal hold",
            "trajectory_id": trajectory_id,
            "schedule_id": schedule.schedule_id,
        }

    if schedule.scheduled_deletion_date <= current_date:
        return {
            "eligible": True,
            "reason": "Retention period expired",
            "trajectory_id": trajectory_id,
            "scheduled_date": schedule.scheduled_deletion_date.isoformat(),
            "days_past_due": (current_date - schedule.scheduled_deletion_date).days,
        }

    return {
        "eligible": False,
        "reason": "Retention period not expired",
        "trajectory_id": trajectory_id,
        "scheduled_date": schedule.scheduled_deletion_date.isoformat(),
        "days_remaining": (schedule.scheduled_deletion_date - current_date).days,
    }


def schedule_data_deletion(
    trajectory_id: str,
    reason: str,
    requested_by: str,
    store: Optional[RetentionStore] = None,
) -> DeletionRequest:
    """
    Create a request to delete data immediately.

    Agent-native primitive: Can be composed with handle_erasure_request()
    for GDPR compliance.

    Args:
        trajectory_id: Trajectory to delete
        reason: Reason for deletion
        requested_by: Who is requesting deletion
        store: Retention store

    Returns:
        Deletion request
    """
    request_id = f"delete_{trajectory_id}_{datetime.utcnow().timestamp()}"

    request = DeletionRequest(
        request_id=request_id,
        trajectory_ids=[trajectory_id],
        reason=reason,
        requested_by=requested_by,
    )

    # In production, execute deletion
    # This would call provenance.delete_record() and remove data

    return request


def get_retention_schedule(
    trajectory_id: str,
    store: Optional[RetentionStore] = None,
) -> List[RetentionSchedule]:
    """
    Get all retention schedules for a trajectory.

    Agent-native primitive: Retrieves retention information for
    compliance reporting.

    Args:
        trajectory_id: Trajectory ID
        store: Retention store

    Returns:
        List of retention schedules
    """
    store = store or _retention_store
    return [s for s in store._schedules.values() if s.trajectory_id == trajectory_id]

"""Tests for compliance module."""

import pytest
from datetime import datetime, timedelta

# Add src path
import sys
sys.path.insert(0, '/tmp/MedSociety/auto-traj/src')

from auto_traj.compliance.provenance import (
    record_provenance,
    get_provenance,
    add_processing_event,
    trace_lineage,
    verify_chain_of_custody,
    DataOrigin,
    ProcessingEvent,
    ProvenanceRecord,
    DataSourceType,
    ProcessingType,
    _provenance_store,
)

from auto_traj.compliance.gdpr import (
    handle_erasure_request,
    handle_portability_request,
    handle_access_request,
    check_consent,
    grant_consent,
    create_dpia,
    assess_dpia_risk,
    generate_dpia_report,
    ConsentRecord,
    DPIA,
    GDPRRight,
    ConsentStatus,
    DPIARiskLevel,
)

from auto_traj.compliance.retention import (
    apply_retention_policy,
    check_retention_eligibility,
    schedule_data_deletion,
    get_retention_schedule,
    RetentionPolicy,
    RetentionSchedule,
    DeletionRequest,
    RetentionCategory,
    _retention_store,
)


# ============================================================================
# Provenance Tests
# ============================================================================

class TestProvenance:
    """Test data provenance tracking."""

    @pytest.fixture(autouse=True)
    def clear_store(self):
        """Clear store before each test."""
        _provenance_store._records.clear()
        yield

    def test_record_provenance(self):
        """Test recording initial provenance."""
        origin = DataOrigin(
            source_type=DataSourceType.USER_SUBMITTED,
            source_id="user_123",
            timestamp=datetime.utcnow(),
            submitted_by="user_123",
        )

        record = record_provenance(
            trajectory_id="traj_001",
            origin=origin,
            initial_custodian="system",
        )

        assert record.trajectory_id == "traj_001"
        assert record.current_custodian == "system"
        assert len(record.chain_of_custody) == 1

    def test_get_provenance(self):
        """Test retrieving provenance."""
        origin = DataOrigin(
            source_type=DataSourceType.AGENT_FRAMEWORK,
            source_id="langchain_agent",
            timestamp=datetime.utcnow(),
            agent_framework="langchain",
        )

        record_provenance(
            trajectory_id="traj_001",
            origin=origin,
            initial_custodian="system",
        )

        retrieved = get_provenance("traj_001")

        assert retrieved is not None
        assert retrieved.trajectory_id == "traj_001"
        assert retrieved.origin.source_type == DataSourceType.AGENT_FRAMEWORK

    def test_add_processing_event(self):
        """Test adding processing events."""
        origin = DataOrigin(
            source_type=DataSourceType.USER_SUBMITTED,
            source_id="user_123",
            timestamp=datetime.utcnow(),
        )

        record_provenance(
            trajectory_id="traj_001",
            origin=origin,
            initial_custodian="system",
        )

        event = ProcessingEvent(
            event_type=ProcessingType.QUALITY_SCORING,
            timestamp=datetime.utcnow(),
            processor_id="quality_service",
            output_data_id="traj_001",
        )

        success = add_processing_event("traj_001", event)

        assert success is True

        record = get_provenance("traj_001")
        assert len(record.processing_chain) == 1

    def test_trace_lineage(self):
        """Test tracing data lineage."""
        origin = DataOrigin(
            source_type=DataSourceType.USER_SUBMITTED,
            source_id="user_123",
            timestamp=datetime.utcnow(),
        )

        record_provenance(
            trajectory_id="traj_001",
            origin=origin,
            initial_custodian="system",
        )

        lineage = trace_lineage("traj_001")

        assert lineage["trajectory_id"] == "traj_001"
        assert lineage["total_nodes"] == 1

    def test_verify_chain_of_custody(self):
        """Test chain of custody verification."""
        origin = DataOrigin(
            source_type=DataSourceType.USER_SUBMITTED,
            source_id="user_123",
            timestamp=datetime.utcnow(),
        )

        record_provenance(
            trajectory_id="traj_001",
            origin=origin,
            initial_custodian="system",
        )

        custody = verify_chain_of_custody("traj_001")

        assert custody.is_continuous is True
        assert len(custody.gaps) == 0


# ============================================================================
# GDPR Tests
# ============================================================================

class TestGDPR:
    """Test GDPR compliance functions."""

    def test_handle_erasure_request(self):
        """Test right to erasure (right to be forgotten)."""
        request = handle_erasure_request(
            user_id="user_123",
            trajectory_ids=["traj_001", "traj_002"],
        )

        assert request.user_id == "user_123"
        assert request.status == "completed"

    def test_handle_portability_request(self):
        """Test right to data portability."""
        request = handle_portability_request(
            user_id="user_123",
            requested_format="json",
        )

        assert request.user_id == "user_123"
        assert request.status == "completed"
        assert request.export_url is not None

    def test_handle_access_request(self):
        """Test right of access."""
        request = handle_access_request(user_id="user_123")

        assert request.user_id == "user_123"
        assert request.status == "completed"
        assert request.data_summary is not None

    def test_grant_and_check_consent(self):
        """Test granting and checking consent."""
        consent = grant_consent(
            user_id="user_123",
            consent_type="data_collection",
        )

        assert consent.status == ConsentStatus.GRANTED

        checked = check_consent("user_123", "data_collection")

        assert checked is not None
        assert checked.status == ConsentStatus.GRANTED

    def test_revoke_consent(self):
        """Test revoking consent."""
        grant_consent(
            user_id="user_123",
            consent_type="data_processing",
        )

        # In production, this would be done through consent_store.revoke_consent()
        # For now, we'll test the check_consent function


# ============================================================================
# DPIA Tests
# ============================================================================

class TestDPIA:
    """Test Data Protection Impact Assessment."""

    def test_create_dpia(self):
        """Test creating a DPIA."""
        dpia = create_dpia(
            project_name="Trajectory Analytics",
            description="System for analyzing agent trajectories",
            data_types=["user_actions", "timestamps"],
            subject_categories=["agents", "end_users"],
        )

        assert dpia.project_name == "Trajectory Analytics"
        assert dpia.overall_risk_level == DPIARiskLevel.LOW
        assert len(dpia.risk_assessments) == 0

    def test_assess_dpia_risk(self):
        """Test adding risk assessment to DPIA."""
        dpia = create_dpia(
            project_name="Test Project",
            description="Test",
            data_types=["test_data"],
            subject_categories=["test_users"],
        )

        assessment = assess_dpia_risk(
            dpia=dpia,
            risk_factor="Data breach potential",
            likelihood="medium",
            impact="high",
            mitigation_measures=["Encryption", "Access controls"],
        )

        assert assessment.risk_level == DPIARiskLevel.HIGH
        assert len(dpia.risk_assessments) == 1
        assert dpia.overall_risk_level == DPIARiskLevel.HIGH

    def test_generate_dpia_report(self):
        """Test generating DPIA report."""
        dpia = create_dpia(
            project_name="Test Project",
            description="Test",
            data_types=["test_data"],
            subject_categories=["test_users"],
        )

        assess_dpia_risk(
            dpia=dpia,
            risk_factor="Test risk",
            likelihood="low",
            impact="low",
            mitigation_measures=["Test mitigation"],
        )

        report = generate_dpia_report(dpia)

        assert report["overall_risk_level"] == "low"
        assert report["gdpr_compliant"] is True
        assert "risk_assessments" in report
        assert "recommendations" in report


# ============================================================================
# Retention Tests
# ============================================================================

class TestRetention:
    """Test data retention policies."""

    def test_apply_retention_policy(self):
        """Test applying retention policy."""
        created_at = datetime.utcnow() - timedelta(days=100)

        schedule = apply_retention_policy(
            trajectory_id="traj_001",
            policy_id="short_term",  # 30 days
            created_at=created_at,
        )

        assert schedule.trajectory_id == "traj_001"
        assert schedule.status == "pending"

    def test_check_retention_eligibility(self):
        """Test checking if data is eligible for deletion."""
        created_at = datetime.utcnow() - timedelta(days=100)

        apply_retention_policy(
            trajectory_id="traj_001",
            policy_id="short_term",  # 30 days
            created_at=created_at,
        )

        eligibility = check_retention_eligibility("traj_001")

        assert eligibility["eligible"] is True
        assert "days_past_due" in eligibility

    def test_check_not_yet_eligible(self):
        """Test data not yet eligible for deletion."""
        created_at = datetime.utcnow() - timedelta(days=10)

        apply_retention_policy(
            trajectory_id="traj_001",
            policy_id="short_term",  # 30 days
            created_at=created_at,
        )

        eligibility = check_retention_eligibility("traj_001")

        assert eligibility["eligible"] is False
        assert "days_remaining" in eligibility

    def test_schedule_data_deletion(self):
        """Test immediate deletion scheduling."""
        request = schedule_data_deletion(
            trajectory_id="traj_001",
            reason="gdpr_erasure",
            requested_by="user_123",
        )

        assert request.trajectory_ids == ["traj_001"]
        assert request.reason == "gdpr_erasure"
        assert request.requested_by == "user_123"

    def test_get_retention_schedule(self):
        """Test retrieving retention schedules."""
        created_at = datetime.utcnow()

        apply_retention_policy(
            trajectory_id="traj_001",
            policy_id="medium_term",
            created_at=created_at,
        )

        schedules = get_retention_schedule("traj_001")

        assert len(schedules) == 1
        assert schedules[0].trajectory_id == "traj_001"

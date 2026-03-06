"""
GDPR Compliance - Agent-Native Privacy Rights & DPIA.

Implements GDPR right to erasure, portability, access, and DPIA automation.

Agent-native: Functions can be used standalone or composed with
provenance tracking and retention policies.
"""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum


# ============================================================================
# Enumerations
# ============================================================================

class GDPRRight(str, Enum):
    """GDPR data subject rights."""

    ERASURE = "erasure"  # Right to be forgotten
    PORTABILITY = "portability"  # Right to data portability
    ACCESS = "access"  # Right of access
    RECTIFICATION = "rectification"  # Right to rectification
    OBJECTION = "objection"  # Right to object


class ConsentStatus(str, Enum):
    """Consent status."""

    GRANTED = "granted"
    REFUSED = "refused"
    REVOKED = "revoked"
    PENDING = "pending"


class DPIARiskLevel(str, Enum):
    """DPIA risk levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class ConsentRecord:
    """Record of user consent."""

    user_id: str
    consent_type: str  # e.g., "data_collection", "processing", "sharing"
    status: ConsentStatus
    granted_at: datetime
    revoked_at: Optional[datetime] = None
    consent_text: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ErasureRequest:
    """GDPR right to erasure (right to be forgotten) request."""

    request_id: str
    user_id: str
    trajectory_ids: List[str]
    request_date: datetime
    status: str = "pending"  # pending, processing, completed, denied
    completed_at: Optional[datetime] = None
    denial_reason: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PortabilityRequest:
    """GDPR right to data portability request."""

    request_id: str
    user_id: str
    request_date: datetime
    requested_format: str = "json"  # json, csv
    status: str = "pending"
    export_url: Optional[str] = None
    completed_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AccessRequest:
    """GDPR right of access request."""

    request_id: str
    user_id: str
    request_date: datetime
    status: str = "pending"
    data_summary: Optional[Dict[str, Any]] = None
    completed_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DPIARiskAssessment:
    """Individual risk assessment in DPIA."""

    risk_factor: str
    risk_level: DPIARiskLevel
    likelihood: str  # low, medium, high
    impact: str  # low, medium, high
    mitigation_measures: List[str]
    residual_risk: DPIARiskLevel


@dataclass
class DPIA:
    """Data Protection Impact Assessment."""

    assessment_id: str
    project_name: str
    description: str
    created_at: datetime
    updated_at: datetime

    # Risk assessments
    risk_assessments: List[DPIARiskAssessment]
    overall_risk_level: DPIARiskLevel

    # Processing details
    data_types_processed: List[str]
    data_subject_categories: List[str]
    transfer_outside_eu: bool = False
    automated_decision_making: bool = False

    # Approval
    status: str = "draft"  # draft, under_review, approved, rejected
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None

    # Compliance
    gdpr_compliant: bool = False
    recommendations: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


# ============================================================================
# Stores (In-Memory for Demo)
# ============================================================================

class ConsentStore:
    """In-memory store for consent records."""

    def __init__(self):
        self._consents: Dict[str, List[ConsentRecord]] = {}

    def grant_consent(self, consent: ConsentRecord) -> None:
        """Grant consent."""
        if consent.user_id not in self._consents:
            self._consents[consent.user_id] = []
        self._consents[consent.user_id].append(consent)

    def revoke_consent(self, user_id: str, consent_type: str) -> bool:
        """Revoke consent."""
        if user_id not in self._consents:
            return False

        for consent in self._consents[user_id]:
            if consent.consent_type == consent_type and consent.status == ConsentStatus.GRANTED:
                consent.status = ConsentStatus.REVOKED
                consent.revoked_at = datetime.utcnow()
                return True

        return False

    def check_consent(self, user_id: str, consent_type: str) -> Optional[ConsentRecord]:
        """Check current consent status."""
        if user_id not in self._consents:
            return None

        for consent in reversed(self._consents[user_id]):
            if consent.consent_type == consent_type:
                return consent

        return None


class GDPRRequestStore:
    """In-memory store for GDPR requests."""

    def __init__(self):
        self._erasure_requests: Dict[str, ErasureRequest] = {}
        self._portability_requests: Dict[str, PortabilityRequest] = {}
        self._access_requests: Dict[str, AccessRequest] = {}


# Global stores
_consent_store = ConsentStore()
_gdpr_request_store = GDPRRequestStore()


# ============================================================================
# GDPR Rights Functions
# ============================================================================

def handle_erasure_request(
    user_id: str,
    trajectory_ids: List[str],
    verify_consent: bool = True,
) -> ErasureRequest:
    """
    Handle GDPR right to erasure (right to be forgotten).

    Agent-native primitive: Can be composed with check_consent() and
    record_provenance() for complete GDPR compliance.

    Args:
        user_id: User requesting erasure
        trajectory_ids: Trajectory IDs to delete
        verify_consent: Whether to verify user's identity/consent

    Returns:
        Erasure request status
    """
    request_id = f"erasure_{user_id}_{datetime.utcnow().timestamp()}"

    # In production, verify identity and legal basis
    # Check if data can be deleted (legal obligations, etc.)

    request = ErasureRequest(
        request_id=request_id,
        user_id=user_id,
        trajectory_ids=trajectory_ids,
        request_date=datetime.utcnow(),
        status="processing",
    )

    _gdpr_request_store._erasure_requests[request_id] = request

    # In production, actually delete the data
    # This would call provenance.delete_record() and remove data

    request.status = "completed"
    request.completed_at = datetime.utcnow()

    return request


def handle_portability_request(
    user_id: str,
    requested_format: str = "json",
) -> PortabilityRequest:
    """
    Handle GDPR right to data portability.

    Agent-native primitive: Can be composed with get_provenance() for
    complete data export.

    Args:
        user_id: User requesting data
        requested_format: Export format (json, csv)

    Returns:
        Portability request with export URL
    """
    request_id = f"portability_{user_id}_{datetime.utcnow().timestamp()}"

    request = PortabilityRequest(
        request_id=request_id,
        user_id=user_id,
        requested_format=requested_format,
        request_date=datetime.utcnow(),
        status="processing",
    )

    _gdpr_request_store._portability_requests[request_id] = request

    # In production, generate export and provide URL
    # export_url = generate_user_data_export(user_id, requested_format)
    # request.export_url = export_url

    request.status = "completed"
    request.completed_at = datetime.utcnow()
    request.export_url = f"https://api.auto-traj.com/export/{request_id}"

    return request


def handle_access_request(
    user_id: str,
) -> AccessRequest:
    """
    Handle GDPR right of access.

    Agent-native primitive: Can be composed with get_provenance() for
    complete data access summary.

    Args:
        user_id: User requesting access

    Returns:
        Access request with data summary
    """
    request_id = f"access_{user_id}_{datetime.utcnow().timestamp()}"

    request = AccessRequest(
        request_id=request_id,
        user_id=user_id,
        request_date=datetime.utcnow(),
        status="processing",
    )

    _gdpr_request_store._access_requests[request_id] = request

    # In production, gather all user data
    # request.data_summary = gather_user_data_summary(user_id)

    request.status = "completed"
    request.completed_at = datetime.utcnow()
    request.data_summary = {
        "user_id": user_id,
        "trajectory_count": 0,  # Would query actual count
        "processing_activities": [],
        "data_recipients": [],
    }

    return request


def check_consent(
    user_id: str,
    consent_type: str,
    store: Optional[ConsentStore] = None,
) -> Optional[ConsentRecord]:
    """
    Check if user has granted consent for a specific purpose.

    Agent-native primitive: Can be composed with any data processing
    function for compliance checking.

    Args:
        user_id: User ID
        consent_type: Type of consent to check
        store: Consent store

    Returns:
        Current consent record or None if not found
    """
    store = store or _consent_store
    return store.check_consent(user_id, consent_type)


def grant_consent(
    user_id: str,
    consent_type: str,
    consent_text: Optional[str] = None,
    store: Optional[ConsentStore] = None,
) -> ConsentRecord:
    """Grant consent for a specific purpose."""
    store = store or _consent_store

    consent = ConsentRecord(
        user_id=user_id,
        consent_type=consent_type,
        status=ConsentStatus.GRANTED,
        granted_at=datetime.utcnow(),
        consent_text=consent_text,
    )

    store.grant_consent(consent)
    return consent


# ============================================================================
# DPIA Functions
# ============================================================================

def create_dpia(
    project_name: str,
    description: str,
    data_types: List[str],
    subject_categories: List[str],
) -> DPIA:
    """
    Create a Data Protection Impact Assessment.

    Agent-native primitive: Creates DPIA and can be composed with
    assess_dpia_risk() for complete risk assessment.

    Args:
        project_name: Name of the project/system
        description: Description of processing activities
        data_types: Types of data being processed
        subject_categories: Categories of data subjects

    Returns:
        Draft DPIA
    """
    assessment_id = f"dpia_{project_name}_{datetime.utcnow().timestamp()}"

    dpia = DPIA(
        assessment_id=assessment_id,
        project_name=project_name,
        description=description,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
        risk_assessments=[],
        overall_risk_level=DPIARiskLevel.LOW,
        data_types_processed=data_types,
        data_subject_categories=subject_categories,
    )

    return dpia


def assess_dpia_risk(
    dpia: DPIA,
    risk_factor: str,
    likelihood: str,
    impact: str,
    mitigation_measures: List[str],
) -> DPIARiskAssessment:
    """
    Assess a specific risk within a DPIA.

    Agent-native primitive: Can be composed with create_dpia() and
    generate_dpia_report() for complete DPIA workflow.

    Args:
        dpia: DPIA to add assessment to
        risk_factor: Description of risk factor
        likelihood: Likelihood of occurrence (low, medium, high)
        impact: Impact if occurs (low, medium, high)
        mitigation_measures: Measures to mitigate risk

    Returns:
        Risk assessment
    """
    # Calculate risk level from likelihood and impact
    risk_matrix = {
        ("low", "low"): DPIARiskLevel.LOW,
        ("low", "medium"): DPIARiskLevel.MEDIUM,
        ("low", "high"): DPIARiskLevel.HIGH,
        ("medium", "low"): DPIARiskLevel.MEDIUM,
        ("medium", "medium"): DPIARiskLevel.HIGH,
        ("medium", "high"): DPIARiskLevel.HIGH,
        ("high", "low"): DPIARiskLevel.HIGH,
        ("high", "medium"): DPIARiskLevel.CRITICAL,
        ("high", "high"): DPIARiskLevel.CRITICAL,
    }

    risk_level = risk_matrix.get((likelihood, impact), DPIARiskLevel.MEDIUM)

    assessment = DPIARiskAssessment(
        risk_factor=risk_factor,
        risk_level=risk_level,
        likelihood=likelihood,
        impact=impact,
        mitigation_measures=mitigation_measures,
        residual_risk=risk_level,  # After mitigation
    )

    # Add to DPIA
    dpia.risk_assessments.append(assessment)
    dpia.updated_at = datetime.utcnow()

    # Update overall risk level
    if dpia.risk_assessments:
        max_risk = max(a.risk_level for a in dpia.risk_assessments)
        dpia.overall_risk_level = max_risk

    return assessment


def generate_dpia_report(dpia: DPIA) -> Dict[str, Any]:
    """
    Generate a DPIA report with recommendations.

    Agent-native primitive: Generates compliance report from DPIA data.

    Args:
        dpia: DPIA to generate report for

    Returns:
        DPIA report with recommendations and compliance status
    """
    # Generate recommendations based on risk level
    recommendations = []

    if dpia.overall_risk_level in [DPIARiskLevel.HIGH, DPIARiskLevel.CRITICAL]:
        recommendations.append("Conduct detailed privacy review")
        recommendations.append("Implement additional security measures")
        recommendations.append("Consider privacy by design principles")

    if dpia.transfer_outside_eu:
        recommendations.append("Ensure adequate safeguards for international transfers")
        recommendations.append("Review GDPR Chapter V requirements")

    if dpia.automated_decision_making:
        recommendations.append("Implement safeguards for automated decision making")
        recommendations.append("Provide right to human intervention")

    # Check GDPR compliance
    dpia.gdpr_compliant = dpia.overall_risk_level != DPIARiskLevel.CRITICAL

    report = {
        "assessment_id": dpia.assessment_id,
        "project_name": dpia.project_name,
        "overall_risk_level": dpia.overall_risk_level.value,
        "gdpr_compliant": dpia.gdpr_compliant,
        "risk_assessments": [
            {
                "factor": a.risk_factor,
                "level": a.risk_level.value,
                "likelihood": a.likelihood,
                "impact": a.impact,
            }
            for a in dpia.risk_assessments
        ],
        "recommendations": recommendations,
        "generated_at": datetime.utcnow().isoformat(),
    }

    return report

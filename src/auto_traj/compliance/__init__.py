"""
Compliance Module - Agent-Native Data Governance & Privacy.

Provides data provenance tracking, GDPR compliance tools, DPIA automation,
consent management, and audit logging.

Agent-Native: All primitives are standalone functions that can be composed
via prompts or used in traditional code.
"""

from auto_traj.compliance.provenance import (
    # Provenance tracking
    record_provenance,
    get_provenance,
    trace_lineage,
    verify_chain_of_custody,

    # Data classes
    ProvenanceRecord,
    DataOrigin,
    ProcessingEvent,
    ChainOfCustody,

    # Enumerations
    DataSourceType,
    ProcessingType,
)

from auto_traj.compliance.gdpr import (
    # GDPR rights
    handle_erasure_request,
    handle_portability_request,
    handle_access_request,
    check_consent,

    # DPIA
    create_dpia,
    assess_dpia_risk,
    generate_dpia_report,

    # Data classes
    ErasureRequest,
    PortabilityRequest,
    AccessRequest,
    ConsentRecord,
    DPIA,
    DPIARiskAssessment,

    # Enumerations
    GDPRRight,
    ConsentStatus,
    DPIARiskLevel,
)

from auto_traj.compliance.retention import (
    # Retention policies
    apply_retention_policy,
    check_retention_eligibility,
    schedule_data_deletion,
    get_retention_schedule,

    # Data classes
    RetentionPolicy,
    RetentionSchedule,
    DeletionRequest,

    # Enumerations
    RetentionCategory,
)

__all__ = [
    # Provenance
    "record_provenance",
    "get_provenance",
    "trace_lineage",
    "verify_chain_of_custody",
    "ProvenanceRecord",
    "DataOrigin",
    "ProcessingEvent",
    "ChainOfCustody",
    "DataSourceType",
    "ProcessingType",

    # GDPR
    "handle_erasure_request",
    "handle_portability_request",
    "handle_access_request",
    "check_consent",
    "create_dpia",
    "assess_dpia_risk",
    "generate_dpia_report",
    "ErasureRequest",
    "PortabilityRequest",
    "AccessRequest",
    "ConsentRecord",
    "DPIA",
    "DPIARiskAssessment",
    "GDPRRight",
    "ConsentStatus",
    "DPIARiskLevel",

    # Retention
    "apply_retention_policy",
    "check_retention_eligibility",
    "schedule_data_deletion",
    "get_retention_schedule",
    "RetentionPolicy",
    "RetentionSchedule",
    "DeletionRequest",
    "RetentionCategory",
]

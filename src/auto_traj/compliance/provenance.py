"""
Data Provenance Tracking - Agent-Native Lineage & Custody.

Tracks the origin, processing history, and chain of custody for
trajectory data throughout its lifecycle.

Agent-native: Functions can be used standalone or composed with
GDPR compliance and audit logging primitives.
"""

from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import hashlib
import json


# ============================================================================
# Enumerations
# ============================================================================

class DataSourceType(str, Enum):
    """Types of data sources."""

    USER_SUBMITTED = "user_submitted"
    AGENT_FRAMEWORK = "agent_framework"
    PUBLIC_DATASET = "public_dataset"
    SYNTHETIC = "synthetic"
    THIRD_PARTY = "third_party"
    API_ENDPOINT = "api_endpoint"


class ProcessingType(str, Enum):
    """Types of processing events."""

    COLLECTION = "collection"
    VALIDATION = "validation"
    QUALITY_SCORING = "quality_scoring"
    ANONYMIZATION = "anonymization"
    EXPORT = "export"
    STORAGE = "storage"
    TRANSFORMATION = "transformation"


# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class DataOrigin:
    """Origin information for trajectory data."""

    source_type: DataSourceType
    source_id: str
    timestamp: datetime
    submitted_by: Optional[str] = None  # User or system that submitted

    # Source details
    agent_framework: Optional[str] = None  # langchain, autogen, etc.
    api_endpoint: Optional[str] = None
    dataset_name: Optional[str] = None
    third_party_id: Optional[str] = None

    # Metadata
    checksum: Optional[str] = None
    size_bytes: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ProcessingEvent:
    """A single processing event in the data lineage."""

    event_type: ProcessingType
    timestamp: datetime
    processor_id: str  # User or system that performed processing

    # Event details
    input_data_ids: List[str] = field(default_factory=list)
    output_data_id: Optional[str] = None
    processing_parameters: Dict[str, Any] = field(default_factory=dict)

    # Results
    status: str = "completed"  # completed, failed, pending
    error_message: Optional[str] = None
    duration_ms: Optional[int] = None

    # Provenance hash
    event_hash: Optional[str] = None


@dataclass
class ProvenanceRecord:
    """Complete provenance record for a trajectory."""

    trajectory_id: str
    origin: DataOrigin
    processing_chain: List[ProcessingEvent]
    created_at: datetime
    updated_at: datetime

    # Current state
    current_location: str  # Storage location, system, etc.
    current_custodian: str  # Who currently has custody

    # Chain of custody
    chain_of_custody: List[str] = field(default_factory=list)  # List of custodians

    # Metadata
    is_deleted: bool = False
    deletion_date: Optional[datetime] = None
    deletion_reason: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def get_full_lineage(self) -> List[str]:
        """Get all IDs in the lineage chain."""
        ids = [self.trajectory_id]
        for event in self.processing_chain:
            ids.extend(event.input_data_ids)
            if event.output_data_id:
                ids.append(event.output_data_id)
        return list(set(ids))  # Unique IDs


@dataclass
class ChainOfCustody:
    """Chain of custody verification."""

    trajectory_id: str
    is_continuous: bool
    custody_events: List[Dict[str, Any]]
    gaps: List[Dict[str, Any]]
    verification_timestamp: datetime


# ============================================================================
# Provenance Store (In-Memory for Demo)
# ============================================================================

class ProvenanceStore:
    """In-memory store for provenance records."""

    def __init__(self):
        self._records: Dict[str, ProvenanceRecord] = {}

    def save_record(self, record: ProvenanceRecord) -> None:
        """Save provenance record."""
        self._records[record.trajectory_id] = record

    def get_record(self, trajectory_id: str) -> Optional[ProvenanceRecord]:
        """Get provenance record by ID."""
        return self._records.get(trajectory_id)

    def delete_record(self, trajectory_id: str) -> bool:
        """Mark record as deleted (GDPR right to erasure)."""
        record = self._records.get(trajectory_id)
        if record:
            record.is_deleted = True
            record.deletion_date = datetime.utcnow()
            return True
        return False

    def get_records_by_source(self, source_type: DataSourceType) -> List[ProvenanceRecord]:
        """Get all records from a specific source type."""
        return [
            record for record in self._records.values()
            if record.origin.source_type == source_type
        ]

    def get_records_by_custodian(self, custodian: str) -> List[ProvenanceRecord]:
        """Get all records in custody of a specific entity."""
        return [
            record for record in self._records.values()
            if record.current_custodian == custodian
        ]


# Global provenance store
_provenance_store = ProvenanceStore()


# ============================================================================
# Core Provenance Functions
# ============================================================================

def record_provenance(
    trajectory_id: str,
    origin: DataOrigin,
    initial_custodian: str,
    current_location: str = "default_storage",
    store: Optional[ProvenanceStore] = None,
) -> ProvenanceRecord:
    """
    Record the initial provenance for a trajectory.

    Agent-native primitive: Creates provenance record and can be composed
    with add_processing_event() for complete lineage tracking.

    Args:
        trajectory_id: Unique trajectory identifier
        origin: Data origin information
        initial_custodian: Initial custodian of the data
        current_location: Where the data is stored
        store: Provenance store (uses global if not provided)

    Returns:
        Created provenance record
    """
    store = store or _provenance_store

    now = datetime.utcnow()

    record = ProvenanceRecord(
        trajectory_id=trajectory_id,
        origin=origin,
        processing_chain=[],
        created_at=now,
        updated_at=now,
        current_location=current_location,
        current_custodian=initial_custodian,
        chain_of_custody=[initial_custodian],
    )

    store.save_record(record)
    return record


def get_provenance(
    trajectory_id: str,
    include_deleted: bool = False,
    store: Optional[ProvenanceStore] = None,
) -> Optional[ProvenanceRecord]:
    """
    Get provenance record for a trajectory.

    Agent-native primitive: Retrieves provenance for GDPR access requests
    and chain of custody verification.

    Args:
        trajectory_id: Trajectory identifier
        include_deleted: Whether to include deleted records
        store: Provenance store

    Returns:
        Provenance record or None if not found
    """
    store = store or _provenance_store
    record = store.get_record(trajectory_id)

    if record and (not record.is_deleted or include_deleted):
        return record

    return None


def add_processing_event(
    trajectory_id: str,
    event: ProcessingEvent,
    new_custodian: Optional[str] = None,
    new_location: Optional[str] = None,
    store: Optional[ProvenanceStore] = None,
) -> bool:
    """
    Add a processing event to the provenance chain.

    Agent-native primitive: Can be composed with record_provenance() and
    check_retention_eligibility() for complete compliance tracking.

    Args:
        trajectory_id: Trajectory identifier
        event: Processing event to add
        new_custodian: Optional new custodian after processing
        new_location: Optional new location after processing
        store: Provenance store

    Returns:
        True if event was added, False if trajectory not found
    """
    store = store or _provenance_store
    record = store.get_record(trajectory_id)

    if not record:
        return False

    # Add event to processing chain
    event.event_hash = _hash_event(event)
    record.processing_chain.append(event)
    record.updated_at = datetime.utcnow()

    # Update custodian if specified
    if new_custodian:
        record.current_custodian = new_custodian
        record.chain_of_custody.append(new_custodian)

    # Update location if specified
    if new_location:
        record.current_location = new_location

    store.save_record(record)
    return True


def trace_lineage(
    trajectory_id: str,
    max_depth: int = 10,
    store: Optional[ProvenanceStore] = None,
) -> Dict[str, Any]:
    """
    Trace the complete lineage of a trajectory.

    Agent-native primitive: Builds a graph of data relationships for
    impact analysis and DPIA.

    Args:
        trajectory_id: Starting trajectory ID
        max_depth: Maximum depth to trace
        store: Provenance store

    Returns:
        Lineage graph with nodes and edges
    """
    store = store or _provenance_store

    nodes = {}  # trajectory_id -> record
    edges = []  # (from_id, to_id, event_type)

    def _trace_recursive(current_id: str, depth: int, visited: set):
        if depth > max_depth or current_id in visited:
            return

        visited.add(current_id)
        record = store.get_record(current_id)

        if not record:
            return

        nodes[current_id] = record

        # Trace back through processing chain
        for event in record.processing_chain:
            for input_id in event.input_data_ids:
                if input_id not in visited:
                    edges.append((input_id, current_id, event.event_type.value))
                    _trace_recursive(input_id, depth + 1, visited)

            # Trace forward to outputs
            if event.output_data_id and event.output_data_id not in visited:
                edges.append((current_id, event.output_data_id, event.event_type.value))
                _trace_recursive(event.output_data_id, depth + 1, visited)

    _trace_recursive(trajectory_id, 0, set())

    return {
        "trajectory_id": trajectory_id,
        "nodes": {tid: _serialize_record(record) for tid, record in nodes.items()},
        "edges": edges,
        "total_nodes": len(nodes),
        "total_edges": len(edges),
    }


def verify_chain_of_custody(
    trajectory_id: str,
    store: Optional[ProvenanceStore] = None,
) -> ChainOfCustody:
    """
    Verify the chain of custody for a trajectory.

    Agent-native primitive: Checks for gaps in custody for compliance
    and audit purposes.

    Args:
        trajectory_id: Trajectory identifier
        store: Provenance store

    Returns:
        Chain of custody verification result
    """
    store = store or _provenance_store
    record = store.get_record(trajectory_id)

    if not record:
        return ChainOfCustody(
            trajectory_id=trajectory_id,
            is_continuous=False,
            custody_events=[],
            gaps=[{"error": "Record not found"}],
            verification_timestamp=datetime.utcnow(),
        )

    # Build custody events from processing chain
    custody_events = []
    for event in record.processing_chain:
        custody_events.append({
            "timestamp": event.timestamp.isoformat(),
            "custodian": event.processor_id,
            "event_type": event.event_type.value,
            "location": record.current_location,
        })

    # Check for gaps (periods with no custody events)
    gaps = []
    if len(custody_events) > 1:
        for i in range(1, len(custody_events)):
            prev_event = custody_events[i - 1]
            curr_event = custody_events[i]

            prev_time = datetime.fromisoformat(prev_event["timestamp"])
            curr_time = datetime.fromisoformat(curr_event["timestamp"])

            # Gap of more than 24 hours is suspicious
            if (curr_time - prev_time).total_seconds() > 86400:
                gaps.append({
                    "start": prev_event["timestamp"],
                    "end": curr_event["timestamp"],
                    "duration_hours": (curr_time - prev_time).total_seconds() / 3600,
                    "custodian_change": prev_event["custodian"] != curr_event["custodian"],
                })

    is_continuous = len(gaps) == 0

    return ChainOfCustody(
        trajectory_id=trajectory_id,
        is_continuous=is_continuous,
        custody_events=custody_events,
        gaps=gaps,
        verification_timestamp=datetime.utcnow(),
    )


# ============================================================================
# Helper Functions
# ============================================================================

def _hash_event(event: ProcessingEvent) -> str:
    """Generate hash for processing event."""
    event_dict = {
        "event_type": event.event_type.value,
        "timestamp": event.timestamp.isoformat(),
        "processor_id": event.processor_id,
        "input_data_ids": sorted(event.input_data_ids),
        "output_data_id": event.output_data_id,
        "status": event.status,
    }

    event_json = json.dumps(event_dict, sort_keys=True)
    return hashlib.sha256(event_json.encode()).hexdigest()


def _serialize_record(record: ProvenanceRecord) -> Dict[str, Any]:
    """Serialize provenance record for lineage output."""
    return {
        "trajectory_id": record.trajectory_id,
        "source_type": record.origin.source_type.value,
        "submitted_by": record.origin.submitted_by,
        "created_at": record.created_at.isoformat(),
        "current_custodian": record.current_custodian,
        "current_location": record.current_location,
        "is_deleted": record.is_deleted,
    }

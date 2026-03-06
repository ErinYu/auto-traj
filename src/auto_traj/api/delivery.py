"""
Delivery Primitive - Agent-Native Download Link Generation.

Generates secure download links for trajectory data export.
Agent-native: Composes with apply_license_terms() and calculate_usage_cost() for complete delivery flow.
"""

import os
import time
import secrets
import hashlib
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path


class DownloadFormat(str, Enum):
    """Supported download formats."""

    JSON = "json"
    CSV = "csv"
    PARQUET = "parquet"
    PICKLE = "pickle"


class DownloadStatus(str, Enum):
    """Download link status."""

    PENDING = "pending"
    READY = "ready"
    EXPIRED = "expired"
    REVOKED = "revoked"


@dataclass
class DownloadLink:
    """Secure download link information."""

    link_id: str
    download_url: str
    expires_at: datetime
    status: DownloadStatus
    trajectory_ids: List[str]
    format: DownloadFormat
    file_path: str
    file_size_bytes: int
    cost_usd: float
    access_token: str

    # Optional fields with defaults
    license_type: Optional[str] = None
    max_downloads: int = 3
    download_count: int = 0
    created_at: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DeliveryConfig:
    """Configuration for download delivery."""

    # Download link settings
    link_expiry_hours: int = 24
    max_downloads_per_link: int = 3
    access_token_length: int = 32

    # File storage
    storage_path: str = "/tmp/auto_traj/downloads"
    cleanup_expired_hours: int = 48

    # URL settings
    base_url: str = "https://api.auto-traj.com/download"


# ============================================================================
# Download Link Store (In-Memory for Demo)
# ============================================================================

class DownloadStore:
    """In-memory store for download links."""

    def __init__(self):
        self._links: Dict[str, DownloadLink] = {}

    def save_link(self, link: DownloadLink) -> None:
        """Save download link to store."""
        self._links[link.link_id] = link

    def get_link(self, link_id: str) -> Optional[DownloadLink]:
        """Get download link by ID."""
        return self._links.get(link_id)

    def increment_downloads(self, link_id: str) -> bool:
        """Increment download count and return True if limit reached."""
        link = self._links.get(link_id)
        if link:
            link.download_count += 1
            return link.download_count >= link.max_downloads
        return False

    def revoke_link(self, link_id: str) -> None:
        """Revoke download link."""
        link = self._links.get(link_id)
        if link:
            link.status = DownloadStatus.REVOKED

    def cleanup_expired(self) -> int:
        """Remove expired links and return count cleaned up."""
        now = datetime.utcnow()
        expired = []

        for link_id, link in self._links.items():
            if now > link.expires_at:
                expired.append(link_id)
                # Delete physical file
                try:
                    if os.path.exists(link.file_path):
                        os.unlink(link.file_path)
                except Exception:
                    pass  # Ignore cleanup errors

        for link_id in expired:
            del self._links[link_id]

        return len(expired)


# Global download store
_download_store = DownloadStore()


# ============================================================================
# Security Functions
# ============================================================================

def generate_access_token(length: int = 32) -> str:
    """Generate secure random access token."""
    return secrets.token_urlsafe(length)


def generate_link_id() -> str:
    """Generate unique link ID."""
    return secrets.token_urlsafe(16)


def hash_file_path(file_path: str) -> str:
    """Generate hash of file for integrity verification."""
    sha256_hash = hashlib.sha256()

    with open(file_path, "rb") as f:
        # Read file in chunks to handle large files
        for chunk in iter(lambda: f.read(4096), b""):
            sha256_hash.update(chunk)

    return sha256_hash.hexdigest()


# ============================================================================
# Main Delivery Primitive
# ============================================================================

def generate_download_link(
    trajectory_ids: List[str],
    export_format: DownloadFormat = DownloadFormat.JSON,
    user_id: Optional[str] = None,
    cost_usd: float = 0.0,
    license_type: Optional[str] = None,
    config: Optional[DeliveryConfig] = None,
    trajectory_store: Optional[Dict[str, Any]] = None,
) -> DownloadLink:
    """
    Generate secure download link for trajectory export.

    Agent-native primitive: Creates secure, time-limited download links and can be
    composed with apply_license_terms() and calculate_usage_cost() for complete delivery flow.

    Args:
        trajectory_ids: List of trajectory IDs to include in export
        export_format: Export file format
        user_id: Optional user identifier
        cost_usd: Cost charged for download
        license_type: License type for data
        config: Delivery configuration
        trajectory_store: Trajectory data store

    Returns:
        DownloadLink with secure download information
    """
    config = config or DeliveryConfig()

    # Generate unique identifiers
    link_id = generate_link_id()
    access_token = generate_access_token(config.access_token_length)

    # Calculate expiry
    expires_at = datetime.utcnow() + timedelta(hours=config.link_expiry_hours)

    # Create file path
    filename = f"traj_{link_id}.{export_format.value}"
    file_path = os.path.join(config.storage_path, filename)

    # In production, this would:
    # 1. Export trajectories to file
    # 2. Calculate file hash
    # 3. Store file securely (S3, etc.)

    # For demo, create a placeholder file
    os.makedirs(config.storage_path, exist_ok=True)

    # Calculate file size (estimate)
    estimated_size_bytes = len(trajectory_ids) * 1024  # 1KB per trajectory

    # Create placeholder file with metadata
    with open(file_path, 'w') as f:
        f.write(json.dumps({
            "link_id": link_id,
            "trajectory_ids": trajectory_ids,
            "format": export_format.value,
            "created_at": datetime.utcnow().isoformat(),
            "user_id": user_id,
            "cost_usd": cost_usd,
            "license_type": license_type,
        }, indent=2))

    # Calculate file hash
    file_hash = hash_file_path(file_path)

    # Generate download URL
    # In production, this would use a proper CDN/download service
    download_url = f"{config.base_url}/{link_id}?token={access_token}"

    # Create download link
    link = DownloadLink(
        link_id=link_id,
        download_url=download_url,
        expires_at=expires_at,
        status=DownloadStatus.READY,
        trajectory_ids=trajectory_ids,
        format=export_format,
        file_path=file_path,
        file_size_bytes=estimated_size_bytes,
        cost_usd=cost_usd,
        license_type=license_type,
        access_token=access_token,
        max_downloads=config.max_downloads_per_link,
        metadata={
            "file_hash": file_hash,
            "content_type": _get_content_type(export_format),
        },
    )

    # Store link
    _download_store.save_link(link)

    return link


def verify_download_access(
    link_id: str,
    access_token: str,
) -> Optional[DownloadLink]:
    """
    Verify download access and return link if valid.

    Args:
        link_id: Download link ID
        access_token: Access token from URL

    Returns:
        DownloadLink if valid, None otherwise
    """
    link = _download_store.get_link(link_id)

    if not link:
        return None

    # Check status
    if link.status != DownloadStatus.READY:
        return None

    # Check expiry
    if datetime.utcnow() > link.expires_at:
        link.status = DownloadStatus.EXPIRED
        return None

    # Check access token
    if link.access_token != access_token:
        return None

    # Check download limit
    if link.download_count >= link.max_downloads:
        return None

    return link


def record_download(link_id: str) -> bool:
    """
    Record a download and return True if limit reached.

    Args:
        link_id: Download link ID

    Returns:
        True if download limit reached
    """
    return _download_store.increment_downloads(link_id)


def revoke_download_link(link_id: str) -> None:
    """
    Revoke download link immediately.

    Args:
        link_id: Download link ID
    """
    _download_store.revoke_link(link_id)


# ============================================================================
# Content Type Helpers
# ============================================================================

def _get_content_type(format: DownloadFormat) -> str:
    """Get MIME content type for format."""
    content_types = {
        DownloadFormat.JSON: "application/json",
        DownloadFormat.CSV: "text/csv",
        DownloadFormat.PARQUET: "application/vnd.apache.parquet",
        DownloadFormat.PICKLE: "application/python-pickle",
    }
    return content_types.get(format, "application/octet-stream")


# ============================================================================
# Cleanup Functions
# ============================================================================

def cleanup_expired_links() -> int:
    """
    Clean up expired download links and files.

    Returns:
        Number of links cleaned up
    """
    return _download_store.cleanup_expired()


def get_download_status(link_id: str) -> Optional[Dict[str, Any]]:
    """
    Get status of download link.

    Args:
        link_id: Download link ID

    Returns:
        Status dictionary or None
    """
    link = _download_store.get_link(link_id)

    if not link:
        return None

    return {
        "link_id": link_id,
        "status": link.status.value,
        "expires_at": link.expires_at.isoformat(),
        "download_count": link.download_count,
        "max_downloads": link.max_downloads,
        "file_size_bytes": link.file_size_bytes,
        "trajectory_count": len(link.trajectory_ids),
    }


import json  # Need to import json for the placeholder file creation

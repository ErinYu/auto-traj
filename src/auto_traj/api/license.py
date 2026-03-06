"""
License Enforcement Primitive - Agent-Native Compliance.

Enforces license terms and usage restrictions on trajectory data.
Agent-native: Can be used standalone or composed with query_trajectories() and generate_download_link().
"""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import hashlib


class LicenseType(str, Enum):
    """Types of data licenses."""

    CC0 = "cc0"  # Public domain
    CC_BY = "cc_by"  # Attribution required
    CC_BY_NC = "cc_by_nc"  # Non-commercial only
    COMMERCIAL = "commercial"  # Commercial license
    EVALUATION_ONLY = "evaluation_only"  # Evaluation only
    RESTRICTED = "restricted" # Restricted use


class UsageRestriction(str, Enum):
    """Usage restrictions."""

    NONE = "none"
    NON_COMMERCIAL_ONLY = "non_commercial_only"
    NO_REDISTRIBUTION = "no_redisribution"
    NO_MODIFICATION = "no_modification"
    ATTRIBUTION_REQUIRED = "attribution_required"
    EVALUATION_ONLY = "evaluation_only"


@dataclass
class LicenseResult:
    """Result from license check."""

    allowed: bool
    license_type: Optional[LicenseType] = None
    restrictions: List[UsageRestriction] = field(default_factory=list)
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LicenseConfig:
    """Configuration for license enforcement."""

    # Default licenses by data tier
    sample_data_license: LicenseType = LicenseType.CC_BY
    standard_data_license: LicenseType = LicenseType.CC_BY_NC
    premium_data_license: LicenseType = LicenseType.COMMERCIAL
    enterprise_data_license: LicenseType = LicenseType.COMMERCIAL

    # License compliance settings
    enforce_attribution: bool = True
    enforce_non_commercial: bool = True
    allow_modifications: bool = True

    # Evaluation license settings
    evaluation_period_days: int = 30


# ============================================================================
# License Definitions
# ============================================================================

LICENSE_TERMS = {
    LicenseType.CC0: {
        "name": "CC0 1.0 Universal",
        "url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "restrictions": [],
        "attribution": False,
        "commercial": True,
        "modifications": True,
    },
    LicenseType.CC_BY: {
        "name": "CC BY 4.0",
        "url": "https://creativecommons.org/licenses/by/4.0/",
        "restrictions": [UsageRestriction.ATTRIBUTION_REQUIRED],
        "attribution": True,
        "commercial": True,
        "modifications": True,
    },
    LicenseType.CC_BY_NC: {
        "name": "CC BY-NC 4.0",
        "url": "https://creativecommons.org/licenses/by-nc/4.0/",
        "restrictions": [
            UsageRestriction.NON_COMMERCIAL_ONLY,
            UsageRestriction.ATTRIBUTION_REQUIRED,
        ],
        "attribution": True,
        "commercial": False,
        "modifications": True,
    },
    LicenseType.COMMERCIAL: {
        "name": "Commercial License",
        "url": None,  # Custom license
        "restrictions": [UsageRestriction.ATTRIBUTION_REQUIRED],
        "attribution": True,
        "commercial": True,
        "modifications": False,
    },
    LicenseType.EVALUATION_ONLY: {
        "name": "Evaluation License",
        "url": None,
        "restrictions": [UsageRestriction.EVALUATION_ONLY],
        "attribution": False,
        "commercial": False,
        "modifications": False,
    },
    LicenseType.RESTRICTED: {
        "name": "Restricted License",
        "url": None,
        "restrictions": [
            UsageRestriction.NON_COMMERCIAL_ONLY,
            UsageRestriction.NO_REDISTRIBUTION,
            UsageRestriction.NO_MODIFICATION,
            UsageRestriction.ATTRIBUTION_REQUIRED,
        ],
        "attribution": True,
        "commercial": False,
        "modifications": False,
    },
}


# ============================================================================
# Main License Primitive
# ============================================================================

def apply_license_terms(
    trajectory_data: Dict[str, Any],
    user_tier: str = "free",
    intended_use: str = "training",
    config: Optional[LicenseConfig] = None,
) -> LicenseResult:
    """
    Check and enforce license terms for trajectory data access.

    Agent-native primitive: Validates usage permissions and can be composed
    with generate_download_link() to enforce license compliance.

    Args:
        trajectory_data: Trajectory metadata (quality tier, source, etc.)
        user_tier: User subscription tier
        intended_use: Intended use case (training, evaluation, commercial, etc.)
        config: License configuration

    Returns:
        LicenseResult with compliance check outcome
    """
    config = config or LicenseConfig()

    # Determine license type based on data quality
    quality_score = trajectory_data.get("quality_score", 0.5)

    if quality_score >= 0.8:
        license_type = config.premium_data_license
    elif quality_score >= 0.5:
        license_type = config.standard_data_license
    else:
        license_type = config.sample_data_license

    # Get license terms
    terms = LICENSE_TERMS.get(license_type, {})

    # Check commercial use
    commercial_use = intended_use.lower() in ["commercial", "production", "business"]

    if commercial_use and not terms.get("commercial", False):
        # Commercial use not allowed under this license
        return LicenseResult(
            allowed=False,
            license_type=license_type,
            error=f"Commercial use not allowed under {license_type.value} license",
        )

    # Check evaluation use
    if intended_use.lower() == "evaluation" and license_type != LicenseType.EVALUATION_ONLY:
        return LicenseResult(
            allowed=True,
            license_type=license_type,
            restrictions=terms.get("restrictions", []),
            metadata={"note": "Evaluation use is allowed under this license"},
        )

    # Build restrictions list
    restrictions = []
    for restriction_enum in UsageRestriction:
        if restriction_enum in terms.get("restrictions", []):
            restrictions.append(restriction_enum)

    return LicenseResult(
        allowed=True,
        license_type=license_type,
        restrictions=restrictions,
        metadata={
            "license_name": terms.get("name"),
            "license_url": terms.get("url"),
            "attribution_required": terms.get("attribution", False),
            "modifications_allowed": terms.get("modifications", True),
        },
    )


def generate_license_header(
    license_type: LicenseType,
    attribution_text: Optional[str] = None,
) -> str:
    """
    Generate license header text for data files.

    Args:
        license_type: Type of license
        attribution_text: Optional attribution text

    Returns:
        License header string
    """
    terms = LICENSE_TERMS.get(license_type, {})
    license_name = terms.get("name", "Custom License")

    header = f"Data License: {license_name}\n"

    if attribution_text and terms.get("attribution", False):
        header += f"Attribution: {attribution_text}\n"

    if terms.get("url"):
        header += f"License URL: {terms['url']}\n"

    restrictions = terms.get("restrictions", [])
    if restrictions:
        header += f"Restrictions: {', '.join(r.value for r in restrictions)}\n"

    return header


def check_commercial_use_allowed(
    user_tier: str,
    license_type: LicenseType,
    config: Optional[LicenseConfig] = None,
) -> bool:
    """
    Check if commercial use is allowed for user tier and license.

    Args:
        user_tier: User subscription tier
        license_type: Type of license
        config: License configuration

    Returns:
        True if commercial use allowed
    """
    config = config or LicenseConfig()

    # Enterprise tier can use commercial licenses
    if user_tier == "enterprise":
        return True

    terms = LICENSE_TERMS.get(license_type, {})

    # Check if license allows commercial use
    if not terms.get("commercial", False):
        return False

    # Free and startup tiers cannot use commercial data
    if user_tier in ["free", "startup"]:
        return False

    return True


# ============================================================================
# License Metadata for Data Export
# ============================================================================

def add_license_metadata(
    trajectory_data: Dict[str, Any],
    license_type: LicenseType,
    attribution_text: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Add license metadata to trajectory export.

    Args:
        trajectory_data: Original trajectory data
        license_type: Type of license
        attribution_text: Optional attribution

    Returns:
        Trajectory data with added license metadata
    """
    result = trajectory_data.copy()

    result["license"] = {
        "type": license_type.value,
        "name": LICENSE_TERMS[license_type]["name"],
        "url": LICENSE_TERMS[license_type].get("url"),
        "attribution_required": LICENSE_TERMS[license_type].get("attribution", False),
        "commercial_use_allowed": LICENSE_TERMS[license_type].get("commercial", False),
        "modifications_allowed": LICENSE_TERMS[license_type].get("modifications", True),
    }

    if attribution_text:
        result["license"]["attribution_text"] = attribution_text

    # Add license header comment
    result["license_header"] = generate_license_header(license_type, attribution_text)

    return result

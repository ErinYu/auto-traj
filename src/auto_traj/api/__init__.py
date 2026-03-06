"""API Module - Agent-Native Data Access Primitives.

This module provides atomic primitives for data access, following agent-native
architecture where each primitive can be composed via prompts or used in
traditional code.

Primitives:
- authenticate_user() - JWT/mTLS authentication
- check_rate_limit() - Usage throttling
- query_trajectories() - Data access
- calculate_usage_cost() - Billing calculation
- apply_license_terms() - Compliance enforcement
- generate_download_link() - Delivery
"""

from auto_traj.api.auth import (
    authenticate_user,
    verify_token,
    generate_token,
    AuthResult,
    AuthConfig,
)
from auto_traj.api.rate_limit import (
    check_rate_limit,
    RateLimitResult,
    RateLimitConfig,
)
from auto_traj.api.query import (
    query_trajectories,
    TrajectoryQuery,
    TrajectoryFilter,
    QueryResult,
)
from auto_traj.api.billing import (
    calculate_usage_cost,
    UsageCost,
    BillingConfig,
)
from auto_traj.api.license import (
    apply_license_terms,
    LicenseResult,
    LicenseConfig,
)
from auto_traj.api.delivery import (
    generate_download_link,
    DownloadLink,
    DeliveryConfig,
)

__all__ = [
    # Auth
    "authenticate_user",
    "verify_token",
    "generate_token",
    "AuthResult",
    "AuthConfig",
    # Rate Limiting
    "check_rate_limit",
    "RateLimitResult",
    "RateLimitConfig",
    # Query
    "query_trajectories",
    "TrajectoryQuery",
    "TrajectoryFilter",
    "QueryResult",
    # Billing
    "calculate_usage_cost",
    "UsageCost",
    "BillingConfig",
    # License
    "apply_license_terms",
    "LicenseResult",
    "LicenseConfig",
    # Delivery
    "generate_download_link",
    "DownloadLink",
    "DeliveryConfig",
]

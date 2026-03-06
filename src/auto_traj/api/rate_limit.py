"""
Rate Limiting Primitive - Agent-Native Usage Throttling.

Implements rate limiting for API usage based on user tier and request patterns.
Agent-native: Can be used standalone or composed with authenticate_user() and query_trajectories().
"""

import time
import json
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from collections import defaultdict


class RateLimitPeriod(str, Enum):
    """Rate limit periods."""

    PER_SECOND = "second"
    PER_MINUTE = "minute"
    PER_HOUR = "hour"
    PER_DAY = "day"


@dataclass
class RateLimitResult:
    """Result from rate limit check."""

    allowed: bool
    remaining: int = 0
    reset_at: Optional[datetime] = None
    limit: int = 0
    period: RateLimitPeriod = RateLimitPeriod.PER_DAY
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RateLimitConfig:
    """Configuration for rate limiting."""

    # Tier-based limits (requests per day)
    free_tier_limit: int = 100
    startup_tier_limit: int = 1000
    enterprise_tier_limit: int = 10000

    # Rate limit windows
    default_period: RateLimitPeriod = RateLimitPeriod.PER_DAY

    # Sliding window settings
    window_size_seconds: int = 86400  # 1 day

    # Burst allowance (allows short bursts above limit)
    burst_multiplier: float = 1.2


class UserTier(str, Enum):
    """User subscription tiers."""
    FREE = "free"
    STARTUP = "startup"
    ENTERPRISE = "enterprise"
    CUSTOM = "custom"


# ============================================================================
# In-Memory Rate Limit Store (for demo/testing)
# ============================================================================

class RateLimitStore:
    """In-memory rate limit tracking using sliding window."""

    def __init__(self):
        # user_id -> {period -> [(timestamp, count)]}
        self._requests: Dict[str, Dict[str, List[Tuple[datetime, int]]]] = defaultdict(lambda: defaultdict(list))

    def record_request(
        self,
        user_id: str,
        period: RateLimitPeriod = RateLimitPeriod.PER_DAY,
        window_seconds: int = 86400,
    ) -> int:
        """
        Record a request and return count in current window.

        Args:
            user_id: User identifier
            period: Rate limit period
            window_seconds: Window size in seconds

        Returns:
            Number of requests in current window
        """
        now = datetime.utcnow()
        window_start = now - timedelta(seconds=window_seconds)

        # Get or create request list for this user/period
        requests = self._requests[user_id][period.value]

        # Remove requests outside window
        requests[:] = [(ts, count) for ts, count in requests if ts > window_start]

        # Add current request
        requests.append((now, 1))

        # Return count in window
        return len(requests)

    def get_usage(
        self,
        user_id: str,
        period: RateLimitPeriod = RateLimitPeriod.PER_DAY,
        window_seconds: int = 86400,
    ) -> Tuple[int, datetime]:
        """
        Get current usage and window reset time.

        Args:
            user_id: User identifier
            period: Rate limit period
            window_seconds: Window size in seconds

        Returns:
            (request_count, window_reset_time)
        """
        now = datetime.utcnow()
        window_start = now - timedelta(seconds=window_seconds)
        window_end = window_start + timedelta(seconds=window_seconds)

        requests = self._requests[user_id][period.value]
        count = len([ts for ts, _ in requests if ts > window_start])

        return count, window_end


# Global rate limit store
_rate_limit_store = RateLimitStore()


# ============================================================================
# Main Rate Limiting Primitive
# ============================================================================

def check_rate_limit(
    user_id: str,
    tier: UserTier = UserTier.FREE,
    config: Optional[RateLimitConfig] = None,
    store: Optional[RateLimitStore] = None,
) -> RateLimitResult:
    """
    Check if user is within rate limits.

    Agent-native primitive: Can be used standalone or composed with
    authenticate_user() to enforce tier-based rate limiting.

    Args:
        user_id: User identifier
        tier: User subscription tier
        config: Rate limit configuration
        store: Rate limit store (uses global if not provided)

    Returns:
        RateLimitResult with check outcome
    """
    config = config or RateLimitConfig()
    store = store or _rate_limit_store

    # Get limit for tier
    tier_limits = {
        UserTier.FREE: config.free_tier_limit,
        UserTier.STARTUP: config.startup_tier_limit,
        UserTier.ENTERPRISE: config.enterprise_tier_limit,
        UserTier.CUSTOM: config.enterprise_tier_limit * 10,  # 10x enterprise
    }

    limit = tier_limits.get(tier, config.free_tier_limit)
    period = config.default_period
    window_seconds = config.window_size_seconds

    # Get current usage
    usage, reset_at = store.get_usage(user_id, period, window_seconds)

    # Apply burst allowance
    effective_limit = int(limit * config.burst_multiplier)

    remaining = max(0, effective_limit - usage)
    allowed = usage < effective_limit

    return RateLimitResult(
        allowed=allowed,
        remaining=remaining,
        reset_at=reset_at,
        limit=effective_limit,
        period=period,
        metadata={
            "tier": tier.value,
            "usage": usage,
            "burst_multiplier": config.burst_multiplier,
        },
    )


def get_rate_limit_status(
    user_id: str,
    tier: UserTier = UserTier.FREE,
    config: Optional[RateLimitConfig] = None,
    store: Optional[RateLimitStore] = None,
) -> Dict[str, Any]:
    """
    Get comprehensive rate limit status for user.

    Args:
        user_id: User identifier
        tier: User subscription tier
        config: Rate limit configuration
        store: Rate limit store

    Returns:
        Dictionary with rate limit status
    """
    result = check_rate_limit(user_id, tier, config, store)

    return {
        "user_id": user_id,
        "tier": tier.value,
        "allowed": result.allowed,
        "remaining": result.remaining,
        "limit": result.limit,
        "period": result.period.value,
        "reset_at": result.reset_at.isoformat() if result.reset_at else None,
        "usage": result.metadata.get("usage", 0),
        "burst_multiplier": result.metadata.get("burst_multiplier", 1.0),
    }


def reset_user_limits(user_id: str, store: Optional[RateLimitStore] = None):
    """
    Reset rate limit for user (admin function).

    Args:
        user_id: User identifier
        store: Rate limit store
    """
    store = store or _rate_limit_store

    if user_id in store._requests:
        store._requests[user_id].clear()


# ============================================================================
# Rate Limit Headers Helpers
# ============================================================================

def get_rate_limit_headers(result: RateLimitResult) -> Dict[str, str]:
    """
    Generate standard rate limit HTTP headers.

    Args:
        result: Rate limit check result

    Returns:
        Dictionary with rate limit headers
    """
    headers = {
        "X-RateLimit-Limit": str(result.limit),
        "X-RateLimit-Remaining": str(result.remaining),
        "X-RateLimit-Reset": str(int(result.reset_at.timestamp())) if result.reset_at else "",
    }

    if result.period == RateLimitPeriod.PER_DAY:
        headers["X-RateLimit-Period"] = "day"
    elif result.period == RateLimitPeriod.PER_HOUR:
        headers["X-RateLimit-Period"] = "hour"

    return headers

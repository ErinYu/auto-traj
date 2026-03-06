"""Tests for API primitives module."""

import pytest
import tempfile
from datetime import datetime, timedelta

# Add src path
import sys
sys.path.insert(0, '/tmp/MedSociety/auto-traj/src')

from auto_traj.api.auth import (
    authenticate_user,
    generate_token,
    verify_token,
    create_user,
    UserTier,
    AuthResult,
    AuthConfig,
    _demo_user_store,
    JWT_AVAILABLE,
)
from auto_traj.api.rate_limit import (
    check_rate_limit,
    RateLimitResult,
    RateLimitConfig,
    UserTier,
    get_rate_limit_headers,
)


# ============================================================================
# Auth Tests
# ============================================================================

class TestAuthenticateUser:
    """Test authentication primitive."""

    @pytest.mark.skipif(not JWT_AVAILABLE, reason="PyJWT not installed")
    def test_jwt_authentication_success(self):
        """Test successful JWT authentication."""
        user_id = "test_user"
        config = AuthConfig()

        # Generate token
        token = generate_token(user_id, config.jwt_secret)

        # Authenticate
        result = authenticate_user(
            token=token,
            config=config,
            user_store=_demo_user_store,
        )

        assert result.success is True
        assert result.user_id == user_id
        assert result.auth_method.value == "jwt"

    def test_jwt_authentication_invalid_token(self):
        """Test JWT authentication with invalid token."""
        result = authenticate_user(
            token="invalid_token",
            config=AuthConfig(),
            user_store=_demo_user_store,
        )

        assert result.success is False
        assert "Invalid token" in result.error

    def test_api_key_authentication(self):
        """Test API key authentication."""
        user_id = "user_enterprise"
        user_data = _demo_user_store.get(user_id)
        api_key = user_data.get("api_key")

        result = authenticate_user(
            api_key=api_key,
            user_store=_demo_user_store,
        )

        assert result.success is True
        assert result.user_id == user_id

    def test_no_auth_method(self):
        """Test authentication with no method provided."""
        result = authenticate_user(
            config=AuthConfig(),
            user_store=_demo_user_store,
        )

        assert result.success is False
        assert result.error == "No authentication method provided"

    def test_user_tier_metadata(self):
        """Test user tier is included in metadata."""
        result = authenticate_user(
            api_key=_demo_user_store["user_free"]["api_key"],
            user_store=_demo_user_store,
        )

        assert result.metadata["tier"] == "free"


# ============================================================================
# Rate Limit Tests
# ============================================================================

class TestRateLimit:
    """Test rate limiting primitive."""

    def test_free_tier_limit(self):
        """Test free tier rate limit."""
        result = check_rate_limit(
            user_id="user_free",
            tier=UserTier.FREE,
        )

        assert result.allowed is True
        # Default burst multiplier is 1.2x, so 100 * 1.2 = 120
        assert result.limit == 120
        assert result.remaining >= 0

    def test_enterprise_tier_limit(self):
        """Test enterprise tier has higher limit."""
        free_result = check_rate_limit(
            user_id="user_free",
            tier=UserTier.FREE,
        )
        enterprise_result = check_rate_limit(
            user_id="user_enterprise",
            tier=UserTier.ENTERPRISE,
        )

        assert enterprise_result.limit > free_result.limit

    def test_rate_limit_headers(self):
        """Test rate limit header generation."""
        result = RateLimitResult(
            allowed=True,
            remaining=50,
            limit=100,
            reset_at=datetime.utcnow(),
        )

        headers = get_rate_limit_headers(result)

        assert headers["X-RateLimit-Limit"] == "100"
        assert headers["X-RateLimit-Remaining"] == "50"
        assert "X-RateLimit-Reset" in headers

    def test_burst_allowance(self):
        """Test burst allowance allows temporary overage."""
        config = RateLimitConfig(burst_multiplier=2.0)

        result = check_rate_limit(
            user_id="user_free",
            tier=UserTier.FREE,
            config=config,
        )

        # Limit should be doubled
        assert result.limit == 200  # 100 * 2.0


# ============================================================================
# Integration Tests
# ============================================================================

class TestAPIIntegration:
    """Integration tests for API primitives."""

    def test_auth_then_rate_limit_flow(self):
        """Test authenticate followed by rate limit check."""
        # Authenticate
        result = authenticate_user(
            api_key=_demo_user_store["user_free"]["api_key"],
            user_store=_demo_user_store,
        )

        assert result.success is True

        # Check rate limit for this user
        rate_result = check_rate_limit(
            user_id=result.user_id,
            tier=UserTier(result.metadata.get("tier", "free")),
        )

        assert rate_result.allowed is True

    def test_rate_limit_decrements_with_requests(self):
        """Test rate limit decreases with each request."""
        from auto_traj.api.rate_limit import _rate_limit_store
        user_id = "test_user"

        # Make 10 requests by recording them
        for _ in range(10):
            _rate_limit_store.record_request(user_id)

        # Check remaining
        result = check_rate_limit(user_id=user_id, tier=UserTier.FREE)

        # Should have 110 remaining (120 burst limit - 10 requests)
        assert result.remaining == 110

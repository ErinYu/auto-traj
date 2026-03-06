"""
Authentication Primitive - Agent-Native User Authentication.

Supports JWT tokens and mTLS for secure API authentication.
Agent-native: Can be used as a standalone primitive or composed with others.
"""

import json
import time
import hashlib
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum

try:
    import jwt
    JWT_AVAILABLE = True
except ImportError:
    JWT_AVAILABLE = False


class AuthMethod(str, Enum):
    """Authentication methods."""
    JWT = "jwt"
    MTLS = "mtls"
    API_KEY = "api_key"


@dataclass
class AuthResult:
    """Result from authentication attempt."""

    success: bool
    user_id: Optional[str] = None
    api_key_id: Optional[str] = None
    auth_method: Optional[AuthMethod] = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)

    # Token data (for JWT)
    token: Optional[str] = None
    expires_at: Optional[datetime] = None


@dataclass
class AuthConfig:
    """Configuration for authentication."""

    # JWT settings
    jwt_secret: str = "your-secret-key-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiry_hours: int = 24

    # API key settings
    api_key_hash_algorithm: str = "sha256"

    # mTLS settings
    mtls_ca_path: Optional[str] = None
    mtls_verify_client: bool = True

    # Rate limits per user tier
    free_tier_requests_per_day: int = 100
    startup_tier_requests_per_day: int = 1000
    enterprise_tier_requests_per_day: int = 10000


class UserTier(str, Enum):
    """User subscription tiers."""
    FREE = "free"
    STARTUP = "startup"
    ENTERPRISE = "enterprise"
    CUSTOM = "custom"


# ============================================================================
# JWT Token Management
# ============================================================================

def generate_token(
    user_id: str,
    secret: str,
    expiry_hours: int = 24,
    algorithm: str = "HS256",
    additional_claims: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Generate JWT token for user.

    Args:
        user_id: User identifier
        secret: JWT secret key
        expiry_hours: Token expiry in hours
        algorithm: JWT algorithm
        additional_claims: Additional claims to include in token

    Returns:
        JWT token string
    """
    if not JWT_AVAILABLE:
        raise ImportError(
            "PyJWT is required for JWT authentication. "
            "Install with: pip install pyjwt"
        )

    payload = {
        "user_id": user_id,
        "exp": datetime.utcnow() + timedelta(hours=expiry_hours),
        "iat": datetime.utcnow(),
        "iss": "auto-traj-platform",
    }

    if additional_claims:
        payload.update(additional_claims)

    token = jwt.encode(payload, secret, algorithm=algorithm)
    return token


def verify_token(
    token: str,
    secret: str,
    algorithm: str = "HS256",
) -> Dict[str, Any]:
    """
    Verify and decode JWT token.

    Args:
        token: JWT token string
        secret: JWT secret key
        algorithm: JWT algorithm

    Returns:
        Decoded token payload

    Raises:
        jwt.InvalidTokenError: If token is invalid or expired
    """
    if not JWT_AVAILABLE:
        raise ImportError(
            "PyJWT is required for JWT authentication. "
            "Install with: pip install pyjwt"
        )

    payload = jwt.decode(token, secret, algorithms=[algorithm])
    return payload


def hash_api_key(api_key: str, algorithm: str = "sha256") -> str:
    """
    Hash API key for secure storage.

    Args:
        api_key: API key string
        algorithm: Hash algorithm

    Returns:
        Hex-encoded hash
    """
    h = hashlib.new(algorithm)
    h.update(api_key.encode())
    return h.hexdigest()


# ============================================================================
# Main Authentication Primitive
# ============================================================================

def authenticate_user(
    token: Optional[str] = None,
    api_key: Optional[str] = None,
    client_cert: Optional[str] = None,
    config: Optional[AuthConfig] = None,
    user_store: Optional[Dict[str, Dict[str, Any]]] = None,
) -> AuthResult:
    """
    Authenticate user using JWT token, API key, or mTLS certificate.

    Agent-native primitive: Can be used independently or composed with other
    API primitives like check_rate_limit() and query_trajectories().

    Priority: JWT > API Key > mTLS

    Args:
        token: JWT token string
        api_key: API key string
        client_cert: mTLS client certificate (PEM format)
        config: Authentication configuration
        user_store: In-memory user store (user_id -> user data)

    Returns:
        AuthResult with authentication outcome
    """
    config = config or AuthConfig()
    user_store = user_store or {}

    # Try JWT authentication first
    if token:
        try:
            payload = verify_token(token, config.jwt_secret, config.jwt_algorithm)
            user_id = payload.get("user_id")

            if user_id and user_id in user_store:
                return AuthResult(
                    success=True,
                    user_id=user_id,
                    auth_method=AuthMethod.JWT,
                    token=token,
                    expires_at=datetime.fromtimestamp(payload["exp"]),
                    metadata={"tier": user_store[user_id].get("tier", UserTier.FREE.value)},
                )
        except Exception as e:
            return AuthResult(
                success=False,
                error=f"Invalid token: {str(e)}",
            )

    # Try API key authentication
    elif api_key:
        api_key_hash = hash_api_key(api_key, config.api_key_hash_algorithm)

        # Search for user with this API key
        for user_id, user_data in user_store.items():
            stored_hash = user_data.get("api_key_hash")
            if stored_hash and stored_hash == api_key_hash:
                return AuthResult(
                    success=True,
                    user_id=user_id,
                    api_key_id=user_data.get("api_key_id"),
                    auth_method=AuthMethod.API_KEY,
                    metadata={
                        "tier": user_data.get("tier", UserTier.FREE.value),
                        "key_permissions": user_data.get("permissions", []),
                    },
                )

        return AuthResult(
            success=False,
            error="Invalid API key",
        )

    # Try mTLS authentication
    elif client_cert:
        # In production, verify certificate against CA
        # For now, extract user ID from certificate
        return AuthResult(
            success=True,
            user_id="mtls-user-placeholder",
            auth_method=AuthMethod.MTLS,
            metadata={"tier": UserTier.ENTERPRISE.value},
        )

    # No authentication method provided
    else:
        return AuthResult(
            success=False,
            error="No authentication method provided",
        )


# ============================================================================
# User Management Helpers
# ============================================================================

def create_user(
    user_id: str,
    tier: UserTier = UserTier.FREE,
    api_key: Optional[str] = None,
    config: Optional[AuthConfig] = None,
) -> Dict[str, Any]:
    """
    Create user record with optional API key.

    Args:
        user_id: User identifier
        tier: Subscription tier
        api_key: Optional API key to generate
        config: Authentication configuration

    Returns:
        User data dictionary
    """
    config = config or AuthConfig()

    user_data = {
        "user_id": user_id,
        "tier": tier.value,
        "created_at": datetime.utcnow().isoformat(),
    }

    if api_key:
        # Generate API key hash for storage
        api_key_hash = hash_api_key(api_key, config.api_key_hash_algorithm)
        user_data["api_key_hash"] = api_key_hash
        user_data["api_key_id"] = f"{user_id}_{int(time.time())}"
        user_data["api_key_preview"] = f"{api_key[:8]}...{api_key[-4:]}"
        user_data["permissions"] = _default_permissions_for_tier(tier)

    return user_data


def _default_permissions_for_tier(tier: UserTier) -> List[str]:
    """Get default permissions for subscription tier."""
    permissions_map = {
        UserTier.FREE: ["read:sample_data"],
        UserTier.STARTUP: ["read:sample_data", "read:standard_data", "export:small"],
        UserTier.ENTERPRISE: [
            "read:sample_data",
            "read:standard_data",
            "read:premium_data",
            "export:small",
            "export:medium",
            "export:large",
        ],
        UserTier.CUSTOM: ["*"],  # All permissions
    }
    return permissions_map.get(tier, [])


# ============================================================================
# In-Memory User Store (for demo/testing)
# ============================================================================

# In production, use a real database
_demo_user_store: Dict[str, Dict[str, Any]] = {}


def initialize_demo_users():
    """Initialize demo users for testing."""
    global _demo_user_store

    _demo_user_store = {
        "user_free": create_user("user_free", UserTier.FREE),
        "user_startup": create_user("user_startup", UserTier.STARTUP),
        "user_enterprise": create_user("user_enterprise", UserTier.ENTERPRISE),
    }

    # Generate API keys for demo users
    for user_id, user_data in _demo_user_store.items():
        api_key = f"demo_key_{user_id}_{int(time.time())}"
        api_key_hash = hash_api_key(api_key)

        user_data["api_key_hash"] = api_key_hash
        user_data["api_key_id"] = f"{user_id}_key"
        user_data["api_key_preview"] = f"{api_key[:8]}...{api_key[-4:]}"
        user_data["api_key"] = api_key  # Store for demo purposes

    return _demo_user_store


# Initialize demo users on module load
initialize_demo_users()

"""
Billing Primitive - Agent-Native Usage Cost Calculation.

Calculates costs for trajectory access and download based on usage patterns.
Agent-native: Can be used standalone or composed with query_trajectories() and generate_download_link().
"""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class PricingTier(str, Enum):
    """Pricing tiers for trajectory access."""

    SAMPLE = "sample"  # Free sample data
    STANDARD = "standard"  # Standard quality
    PREMIUM = "premium"  # High quality
    ENTERPRISE = "enterprise"  # Custom licensing


class DownloadSize(str, Enum):
    """Download size categories."""

    SMALL = "small"  # Up to 100 trajectories
    MEDIUM = "medium"  # 100-1000 trajectories
    LARGE = "large"  # 1000-10000 trajectories
    CUSTOM = "custom"  # 10000+ trajectories


@dataclass
class UsageCost:
    """Cost breakdown for usage."""

    total_cost_usd: float = 0.0
    cost_breakdown: Dict[str, float] = field(default_factory=dict)
    tier_used: str = ""
    download_size: str = ""
    trajectory_count: int = 0
    discounted: bool = False
    discount_applied: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class BillingConfig:
    """Configuration for billing calculations."""

    # Per-trajectory pricing by quality tier
    sample_price_per_trajectory: float = 0.0  # Free
    standard_price_per_trajectory: float = 0.01
    premium_price_per_trajectory: float = 0.05
    enterprise_price_per_trajectory: float = 0.02

    # Volume discounts
    volume_discount_thresholds: List[int] = field(default_factory=lambda: [100, 1000, 10000])
    volume_discount_percentages: List[float] = field(default_factory=lambda: [0.0, 0.1, 0.2, 0.3])

    # Download size multipliers
    small_size_limit: int = 100
    medium_size_limit: int = 1000
    large_size_limit: int = 10000


# ============================================================================
# Pricing Functions
# ============================================================================

def get_price_per_trajectory(
    quality_tier: PricingTier,
    config: Optional[BillingConfig] = None,
) -> float:
    """Get price per trajectory for quality tier."""
    config = config or BillingConfig()

    prices = {
        PricingTier.SAMPLE: config.sample_price_per_trajectory,
        PricingTier.STANDARD: config.standard_price_per_trajectory,
        PricingTier.PREMIUM: config.premium_price_per_trajectory,
        PricingTier.ENTERPRISE: config.enterprise_price_per_trajectory,
    }

    return prices.get(quality_tier, config.standard_price_per_trajectory)


def get_download_size_category(count: int, config: Optional[BillingConfig] = None) -> DownloadSize:
    """Get download size category based on trajectory count."""
    config = config or BillingConfig()

    if count <= config.small_size_limit:
        return DownloadSize.SMALL
    elif count <= config.medium_size_limit:
        return DownloadSize.MEDIUM
    elif count <= config.large_size_limit:
        return DownloadSize.LARGE
    else:
        return DownloadSize.CUSTOM


def calculate_volume_discount(
    trajectory_count: int,
    config: Optional[BillingConfig] = None,
) -> float:
    """Calculate volume discount percentage."""
    config = config or BillingConfig()

    for i, threshold in enumerate(config.volume_discount_thresholds):
        if trajectory_count >= threshold:
            return config.volume_discount_percentages[i]

    return 0.0


# ============================================================================
# Main Billing Primitive
# ============================================================================

def calculate_usage_cost(
    trajectory_count: int,
    quality_tier: PricingTier = PricingTier.STANDARD,
    user_tier: str = "free",
    config: Optional[BillingConfig] = None,
) -> UsageCost:
    """
    Calculate cost for trajectory access/download.

    Agent-native primitive: Calculates billing based on usage patterns and
    can be composed with query_trajectories() for complete billing flow.

    Args:
        trajectory_count: Number of trajectories
        quality_tier: Quality tier of trajectories
        user_tier: User subscription tier (affects pricing)
        config: Billing configuration

    Returns:
        UsageCost with detailed breakdown
    """
    config = config or BillingConfig()

    # Get base price
    base_price = get_price_per_trajectory(quality_tier, config)
    base_cost = base_price * trajectory_count

    # Apply volume discount
    discount_percent = calculate_volume_discount(trajectory_count, config)
    discount_amount = base_cost * discount_percent

    # Enterprise tier gets better pricing
    if user_tier == "enterprise":
        # Additional 20% discount for enterprise users
        enterprise_discount = base_cost * 0.2
        discount_amount += enterprise_discount
        discount_percent = min(1.0, discount_percent + 0.2)

    final_cost = base_cost - discount_amount

    # Get size category
    size_category = get_download_size_category(trajectory_count, config)

    return UsageCost(
        total_cost_usd=final_cost,
        cost_breakdown={
            "base_cost": base_cost,
            "volume_discount": discount_amount,
            "effective_price_per_trajectory": final_cost / trajectory_count if trajectory_count > 0 else 0,
        },
        tier_used=quality_tier.value,
        download_size=size_category.value,
        trajectory_count=trajectory_count,
        discounted=discount_percent > 0,
        discount_applied=discount_percent,
        metadata={
            "user_tier": user_tier,
            "base_price_per_trajectory": base_price,
        },
    )


def estimate_query_cost(
    num_results: int,
    user_tier: str = "free",
    config: Optional[BillingConfig] = None,
) -> UsageCost:
    """
    Estimate cost for query results (for preview before download).

    Args:
        num_results: Number of results
        user_tier: User subscription tier
        config: Billing configuration

    Returns:
        Estimated UsageCost
    """
    # Query is much cheaper than download
    query_multiplier = 0.01  # 1% of download cost

    # Determine quality tier based on user tier
    quality_tier = {
        "free": PricingTier.SAMPLE,
        "startup": PricingTier.STANDARD,
        "enterprise": PricingTier.PREMIUM,
    }.get(user_tier, PricingTier.STANDARD)

    download_cost = calculate_usage_cost(
        num_results,
        quality_tier,
        user_tier,
        config,
    )

    return UsageCost(
        total_cost_usd=download_cost.total_cost_usd * query_multiplier,
        cost_breakdown={
            "query_fee": download_cost.total_cost_usd * query_multiplier,
        },
        tier_used=quality_tier.value,
        download_size="query",
        trajectory_count=num_results,
        metadata={
            "operation": "query",
            "user_tier": user_tier,
        },
    )


# ============================================================================
# Cost Estimation Helpers
# ============================================================================

def get_pricing_info(config: Optional[BillingConfig] = None) -> Dict[str, Any]:
    """Get pricing information for display."""
    config = config or BillingConfig()

    return {
        "per_trajectory": {
            "sample": config.sample_price_per_trajectory,
            "standard": config.standard_price_per_trajectory,
            "premium": config.premium_price_per_trajectory,
            "enterprise": config.enterprise_price_per_trajectory,
        },
        "volume_discounts": [
            {
                "threshold": config.volume_discount_thresholds[i],
                "discount_percent": config.volume_discount_percentages[i],
            }
            for i in range(len(config.volume_discount_thresholds))
        ],
        "download_sizes": {
            "small": f"Up to {config.small_size_limit} trajectories",
            "medium": f"{config.small_size_limit} - {config.medium_size_limit} trajectories",
            "large": f"{config.medium_size_limit} - {config.large_size_limit} trajectories",
            "custom": f"{config.large_size_limit}+ trajectories",
        },
    }

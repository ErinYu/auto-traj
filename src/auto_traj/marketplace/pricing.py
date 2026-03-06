"""
Advanced Pricing Engine - Agent-Native Dynamic Pricing.

Calculates optimal prices for trajectory data based on quality, demand,
subscription tiers, and market conditions.

Agent-native: Can be used standalone or composed with other primitives.
"""

from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import math


# ============================================================================
# Enumerations
# ============================================================================

class QualityTier(str, Enum):
    """Quality tiers for trajectories."""

    SAMPLE = "sample"          # Quality score < 0.5
    STANDARD = "standard"      # Quality score 0.5 - 0.7
    PREMIUM = "premium"        # Quality score 0.7 - 0.85
    ELITE = "elite"            # Quality score >= 0.85


class DemandLevel(str, Enum):
    """Current demand levels."""

    LOW = "low"                # < 50 requests/hour
    MODERATE = "moderate"      # 50 - 200 requests/hour
    HIGH = "high"              # 200 - 500 requests/hour
    SURGE = "surge"            # > 500 requests/hour


class SubscriptionTier(str, Enum):
    """User subscription tiers."""

    FREE = "free"
    STARTUP = "startup"
    BUSINESS = "business"
    ENTERPRISE = "enterprise"
    CUSTOM = "custom"


# ============================================================================
# Configuration Dataclasses
# ============================================================================

@dataclass
class DemandFactors:
    """Factors affecting demand."""

    # Current request rate (requests per hour)
    current_requests_per_hour: int = 100

    # Historical averages
    avg_requests_per_hour: float = 100.0
    std_dev_requests: float = 30.0

    # Time factors
    is_business_hours: bool = False
    is_weekend: bool = False
    is_holiday: bool = False

    # Market factors
    competitor_price_usd: Optional[float] = None
    market_growth_rate: float = 0.05  # 5% growth

    # Seasonal factors
    seasonal_multiplier: float = 1.0

    # Special events
    special_event_multiplier: float = 1.0


@dataclass
class PriceSensitivity:
    """Price sensitivity settings."""

    # Elasticity factors
    price_elasticity: float = -1.5  # Demand drops 1.5% for each 1% price increase
    quality_elasticity: float = 0.8  # Demand increases 0.8% for each 1% quality increase

    # Thresholds
    max_acceptable_price_usd: float = 1.0
    min_acceptable_price_usd: float = 0.001

    # Volume discounts
    volume_discount_tiers: List[Tuple[int, float]] = field(
        default_factory=lambda: [
            (100, 0.0),    # No discount up to 100
            (1000, 0.1),   # 10% discount at 1000
            (10000, 0.2),  # 20% discount at 10000
            (100000, 0.3), # 30% discount at 100000
        ]
    )


@dataclass
class PricingConfig:
    """Configuration for pricing engine."""

    # Base pricing by quality tier
    base_prices: Dict[QualityTier, float] = field(
        default_factory=lambda: {
            QualityTier.SAMPLE: 0.0,
            QualityTier.STANDARD: 0.01,
            QualityTier.PREMIUM: 0.05,
            QualityTier.ELITE: 0.15,
        }
    )

    # Demand multipliers
    demand_multipliers: Dict[DemandLevel, float] = field(
        default_factory=lambda: {
            DemandLevel.LOW: 0.8,
            DemandLevel.MODERATE: 1.0,
            DemandLevel.HIGH: 1.3,
            DemandLevel.SURGE: 1.8,
        }
    )

    # Subscription tier discounts
    subscription_discounts: Dict[SubscriptionTier, float] = field(
        default_factory=lambda: {
            SubscriptionTier.FREE: 0.0,
            SubscriptionTier.STARTUP: 0.1,
            SubscriptionTier.BUSINESS: 0.2,
            SubscriptionTier.ENTERPRISE: 0.35,
            SubscriptionTier.CUSTOM: 0.0,  # Negotiated separately
        }
    )

    # Quality score bonus (extra price per 0.1 quality score above threshold)
    quality_bonus_per_0_1: float = 0.01

    # Rare trajectory bonus (for unique/specialized trajectories)
    rarity_multiplier: float = 1.5

    # Settings
    price_sensitivity: PriceSensitivity = field(default_factory=PriceSensitivity)
    min_price_usd: float = 0.0
    max_price_usd: float = 10.0


@dataclass
class PriceHistory:
    """Historical price tracking."""

    trajectory_id: str
    timestamp: datetime
    quality_tier: QualityTier
    price_usd: float
    demand_level: DemandLevel
    subscription_tier: SubscriptionTier
    factors_applied: Dict[str, float]
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RevenueForecast:
    """Revenue forecast data."""

    period_start: datetime
    period_end: datetime

    # Forecasts
    predicted_revenue_usd: float
    predicted_volume: int
    confidence_interval: Tuple[float, float]  # (lower, upper)

    # Factors
    avg_price_usd: float
    demand_growth_rate: float
    price_elasticity: float

    # Scenarios
    optimistic_revenue_usd: float
    pessimistic_revenue_usd: float

    # Metadata
    forecast_method: str = "elasticity_model"
    metadata: Dict[str, Any] = field(default_factory=dict)


# ============================================================================
# Price History Store (In-Memory for Demo)
# ============================================================================

class PriceHistoryStore:
    """In-memory store for price history."""

    def __init__(self):
        self._history: Dict[str, List[PriceHistory]] = {}

    def record_price(self, record: PriceHistory) -> None:
        """Record price change."""
        if record.trajectory_id not in self._history:
            self._history[record.trajectory_id] = []
        self._history[record.trajectory_id].append(record)

    def get_history(
        self,
        trajectory_id: str,
        limit: int = 100,
    ) -> List[PriceHistory]:
        """Get price history for trajectory."""
        history = self._history.get(trajectory_id, [])
        # Return most recent first
        return sorted(history, key=lambda x: x.timestamp, reverse=True)[:limit]

    def get_recent_prices(
        self,
        hours: int = 24,
        limit: int = 1000,
    ) -> List[PriceHistory]:
        """Get all recent prices."""
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        recent = []

        for history_list in self._history.values():
            for record in history_list:
                if record.timestamp > cutoff:
                    recent.append(record)

        # Sort by timestamp
        return sorted(recent, key=lambda x: x.timestamp, reverse=True)[:limit]


# Global price history store
_price_history_store = PriceHistoryStore()


def _clear_price_history():
    """Clear price history store (for testing)."""
    _price_history_store._history.clear()


# ============================================================================
# Core Pricing Functions
# ============================================================================

def calculate_dynamic_price(
    trajectory_id: str,
    quality_score: float,
    subscription_tier: SubscriptionTier = SubscriptionTier.FREE,
    demand_factors: Optional[DemandFactors] = None,
    is_rare: bool = False,
    config: Optional[PricingConfig] = None,
) -> float:
    """
    Calculate dynamic price based on quality, demand, and subscription tier.

    Agent-native primitive: Core pricing function that can be composed
    with apply_subscription_discount() and track_price_change().

    Args:
        trajectory_id: Unique trajectory identifier
        quality_score: Quality score (0.0 - 1.0)
        subscription_tier: User's subscription tier
        demand_factors: Current demand factors
        is_rare: Whether this is a rare/specialized trajectory
        config: Pricing configuration

    Returns:
        Final price in USD
    """
    config = config or PricingConfig()
    demand_factors = demand_factors or DemandFactors()

    # Determine quality tier
    quality_tier = _get_quality_tier(quality_score)

    # Get base price
    base_price = config.base_prices[quality_tier]

    # Apply quality bonus (for scores above tier threshold)
    quality_bonus = _calculate_quality_bonus(quality_score, quality_tier, config)

    # Calculate demand multiplier
    demand_multiplier = calculate_demand_multiplier(demand_factors, config)

    # Calculate rarity bonus
    rarity_bonus = config.rarity_multiplier if is_rare else 1.0

    # Calculate intermediate price
    price = base_price + quality_bonus
    price *= demand_multiplier
    price *= rarity_bonus

    # Apply subscription discount
    final_price = apply_subscription_discount(price, subscription_tier, config)

    # If base price is 0 (sample quality), keep it at 0
    if base_price == 0:
        final_price = 0.0
    else:
        # Enforce min/max bounds
        final_price = max(config.min_price_usd, min(config.max_price_usd, final_price))

    # Track price change
    track_price_change(
        trajectory_id=trajectory_id,
        quality_tier=quality_tier,
        price_usd=final_price,
        demand_level=_get_demand_level(demand_factors),
        subscription_tier=subscription_tier,
        factors_applied={
            "base_price": base_price,
            "quality_bonus": quality_bonus,
            "demand_multiplier": demand_multiplier,
            "rarity_multiplier": rarity_bonus,
        },
    )

    return final_price


def calculate_demand_multiplier(
    demand_factors: DemandFactors,
    config: Optional[PricingConfig] = None,
) -> float:
    """
    Calculate demand-based price multiplier.

    Agent-native primitive: Calculates demand adjustments that can be
    composed with calculate_dynamic_price().

    Args:
        demand_factors: Current demand factors
        config: Pricing configuration

    Returns:
        Demand multiplier (e.g., 1.3 for 30% surge pricing)
    """
    config = config or PricingConfig()

    # Get base demand level
    demand_level = _get_demand_level(demand_factors)
    base_multiplier = config.demand_multipliers[demand_level]

    # Calculate Z-score (how many standard deviations above/below average)
    if demand_factors.std_dev_requests > 0:
        z_score = (demand_factors.current_requests_per_hour - demand_factors.avg_requests_per_hour) / demand_factors.std_dev_requests
    else:
        z_score = 0

    # Adjust multiplier based on Z-score
    # Each standard deviation above average adds 10% to multiplier
    z_adjustment = 1.0 + (max(0, z_score) * 0.1)

    # Apply time-based adjustments
    time_multiplier = 1.0
    if demand_factors.is_business_hours:
        time_multiplier *= 1.1  # 10% premium during business hours
    if demand_factors.is_weekend:
        time_multiplier *= 0.9  # 10% discount on weekends
    if demand_factors.is_holiday:
        time_multiplier *= 1.2  # 20% premium on holidays

    # Apply seasonal adjustment
    seasonal_multiplier = demand_factors.seasonal_multiplier

    # Apply special event adjustment
    event_multiplier = demand_factors.special_event_multiplier

    # Combine all multipliers
    final_multiplier = base_multiplier
    final_multiplier *= z_adjustment
    final_multiplier *= time_multiplier
    final_multiplier *= seasonal_multiplier
    final_multiplier *= event_multiplier

    # Cap at reasonable limits
    final_multiplier = max(0.5, min(3.0, final_multiplier))

    return final_multiplier


def apply_subscription_discount(
    price_usd: float,
    subscription_tier: SubscriptionTier,
    config: Optional[PricingConfig] = None,
) -> float:
    """
    Apply subscription tier discount to price.

    Agent-native primitive: Can be composed with calculate_dynamic_price()
    or used standalone.

    Args:
        price_usd: Original price
        subscription_tier: User's subscription tier
        config: Pricing configuration

    Returns:
        Discounted price
    """
    config = config or PricingConfig()

    discount = config.subscription_discounts.get(subscription_tier, 0.0)
    discounted_price = price_usd * (1.0 - discount)

    return discounted_price


def optimize_pricing(
    trajectory_id: str,
    quality_score: float,
    current_price_usd: float,
    historical_data: List[PriceHistory],
    target_revenue_increase: float = 0.1,
    config: Optional[PricingConfig] = None,
) -> Dict[str, Any]:
    """
    Recommend optimal pricing to maximize revenue.

    Agent-native primitive: Analyzes historical data and recommends
    price adjustments.

    Args:
        trajectory_id: Trajectory identifier
        quality_score: Current quality score
        current_price_usd: Current price
        historical_data: Historical price/sales data
        target_revenue_increase: Target revenue increase (e.g., 0.1 for 10%)
        config: Pricing configuration

    Returns:
        Pricing optimization recommendations
    """
    config = config or PricingConfig()

    # Calculate price elasticity from historical data
    if len(historical_data) >= 3:
        elasticity = _estimate_elasticity(historical_data)
    else:
        elasticity = config.price_sensitivity.price_elasticity

    # Estimate demand at different price points
    price_points = []
    for price_change in [-0.3, -0.2, -0.1, 0.0, 0.1, 0.2, 0.3]:
        new_price = current_price_usd * (1.0 + price_change)
        # Demand change based on elasticity: % change in demand = elasticity * % change in price
        demand_change = elasticity * price_change
        estimated_demand = 1.0 + demand_change
        estimated_revenue = new_price * estimated_demand
        price_points.append({
            "price_change_pct": price_change * 100,
            "new_price_usd": new_price,
            "demand_change_pct": demand_change * 100,
            "estimated_revenue_multiplier": estimated_revenue,
        })

    # Find optimal price point
    optimal = max(price_points, key=lambda x: x["estimated_revenue_multiplier"])

    # Calculate recommended price
    recommended_price = current_price_usd * (1.0 + optimal["price_change_pct"] / 100)

    # Apply bounds
    recommended_price = max(
        config.price_sensitivity.min_acceptable_price_usd,
        min(config.price_sensitivity.max_acceptable_price_usd, recommended_price)
    )

    return {
        "current_price_usd": current_price_usd,
        "recommended_price_usd": recommended_price,
        "expected_revenue_change_pct": (optimal["estimated_revenue_multiplier"] - 1.0) * 100,
        "estimated_elasticity": elasticity,
        "price_points_analyzed": len(price_points),
        "confidence": "high" if len(historical_data) >= 10 else "medium" if len(historical_data) >= 3 else "low",
        "all_price_points": price_points,
    }


def forecast_revenue(
    period_days: int,
    current_daily_revenue: float,
    current_daily_volume: int,
    demand_factors: Optional[DemandFactors] = None,
    config: Optional[PricingConfig] = None,
) -> RevenueForecast:
    """
    Forecast revenue for a future period.

    Agent-native primitive: Predicts future revenue based on trends
    and can be composed with calculate_dynamic_price().

    Args:
        period_days: Number of days to forecast
        current_daily_revenue: Current average daily revenue
        current_daily_volume: Current average daily volume
        demand_factors: Expected demand factors
        config: Pricing configuration

    Returns:
        Revenue forecast
    """
    config = config or PricingConfig()
    demand_factors = demand_factors or DemandFactors()

    period_start = datetime.utcnow()
    period_end = period_start + timedelta(days=period_days)

    # Calculate demand growth rate
    demand_growth = demand_factors.market_growth_rate

    # Apply seasonal adjustment
    seasonal_factor = demand_factors.seasonal_multiplier

    # Calculate average price
    avg_price = current_daily_revenue / max(1, current_daily_volume)

    # Forecast with growth
    predicted_volume = current_daily_volume * period_days
    predicted_volume *= (1.0 + demand_growth) ** (period_days / 365.0)  # Compound annual growth
    predicted_volume *= seasonal_factor

    predicted_revenue = predicted_volume * avg_price

    # Calculate confidence interval (±20% for medium confidence)
    confidence_margin = 0.2
    lower_bound = predicted_revenue * (1.0 - confidence_margin)
    upper_bound = predicted_revenue * (1.0 + confidence_margin)

    # Scenario analysis
    optimistic_multiplier = 1.3
    pessimistic_multiplier = 0.7

    optimistic_revenue = predicted_revenue * optimistic_multiplier
    pessimistic_revenue = predicted_revenue * pessimistic_multiplier

    return RevenueForecast(
        period_start=period_start,
        period_end=period_end,
        predicted_revenue_usd=predicted_revenue,
        predicted_volume=int(predicted_volume),
        confidence_interval=(lower_bound, upper_bound),
        avg_price_usd=avg_price,
        demand_growth_rate=demand_growth,
        price_elasticity=config.price_sensitivity.price_elasticity,
        optimistic_revenue_usd=optimistic_revenue,
        pessimistic_revenue_usd=pessimistic_revenue,
    )


# ============================================================================
# Price Tracking Functions
# ============================================================================

def track_price_change(
    trajectory_id: str,
    quality_tier: QualityTier,
    price_usd: float,
    demand_level: DemandLevel,
    subscription_tier: SubscriptionTier,
    factors_applied: Dict[str, float],
) -> None:
    """
    Record price change for analytics.

    Agent-native primitive: Can be composed with calculate_dynamic_price()
    for automatic tracking.

    Args:
        trajectory_id: Trajectory identifier
        quality_tier: Quality tier
        price_usd: Final price
        demand_level: Current demand level
        subscription_tier: Subscription tier used
        factors_applied: Pricing factors that were applied
    """
    record = PriceHistory(
        trajectory_id=trajectory_id,
        timestamp=datetime.utcnow(),
        quality_tier=quality_tier,
        price_usd=price_usd,
        demand_level=demand_level,
        subscription_tier=subscription_tier,
        factors_applied=factors_applied,
    )

    _price_history_store.record_price(record)


def get_price_history(
    trajectory_id: str,
    limit: int = 100,
) -> List[PriceHistory]:
    """
    Get price history for a trajectory.

    Agent-native primitive: Retrieves historical pricing data.

    Args:
        trajectory_id: Trajectory identifier
        limit: Maximum number of records

    Returns:
        List of price history records
    """
    return _price_history_store.get_history(trajectory_id, limit)


def get_current_pricing(
    trajectory_ids: List[str],
    quality_scores: Dict[str, float],
    subscription_tier: SubscriptionTier = SubscriptionTier.FREE,
    demand_factors: Optional[DemandFactors] = None,
    config: Optional[PricingConfig] = None,
) -> Dict[str, float]:
    """
    Get current pricing for multiple trajectories.

    Agent-native primitive: Batch pricing calculation.

    Args:
        trajectory_ids: List of trajectory IDs
        quality_scores: Mapping of trajectory_id to quality score
        subscription_tier: Subscription tier
        demand_factors: Current demand factors
        config: Pricing configuration

    Returns:
        Mapping of trajectory_id to price
    """
    prices = {}
    for traj_id in trajectory_ids:
        quality_score = quality_scores.get(traj_id, 0.5)
        prices[traj_id] = calculate_dynamic_price(
            trajectory_id=traj_id,
            quality_score=quality_score,
            subscription_tier=subscription_tier,
            demand_factors=demand_factors,
            config=config,
        )
    return prices


# ============================================================================
# Helper Functions
# ============================================================================

def _get_quality_tier(quality_score: float) -> QualityTier:
    """Map quality score to tier."""
    if quality_score < 0.5:
        return QualityTier.SAMPLE
    elif quality_score < 0.7:
        return QualityTier.STANDARD
    elif quality_score < 0.85:
        return QualityTier.PREMIUM
    else:
        return QualityTier.ELITE


def _get_demand_level(demand_factors: DemandFactors) -> DemandLevel:
    """Determine demand level from factors."""
    requests = demand_factors.current_requests_per_hour

    if requests < 50:
        return DemandLevel.LOW
    elif requests < 200:
        return DemandLevel.MODERATE
    elif requests < 500:
        return DemandLevel.HIGH
    else:
        return DemandLevel.SURGE


def _calculate_quality_bonus(
    quality_score: float,
    quality_tier: QualityTier,
    config: PricingConfig,
) -> float:
    """Calculate quality score bonus above tier threshold."""
    thresholds = {
        QualityTier.SAMPLE: 0.0,
        QualityTier.STANDARD: 0.5,
        QualityTier.PREMIUM: 0.7,
        QualityTier.ELITE: 0.85,
    }

    threshold = thresholds.get(quality_tier, 0.5)
    excess = quality_score - threshold

    if excess <= 0:
        return 0.0

    # Each 0.1 above threshold gets a bonus
    bonus_units = int(excess * 10)
    return bonus_units * config.quality_bonus_per_0_1


def _estimate_elasticity(history: List[PriceHistory]) -> float:
    """Estimate price elasticity from historical data."""
    if len(history) < 3:
        return -1.5  # Default elasticity

    # Simple elasticity estimation based on price variance
    prices = [record.price_usd for record in history]

    # Calculate coefficient of variation
    if len(prices) > 0:
        mean_price = sum(prices) / len(prices)
        variance = sum((p - mean_price) ** 2 for p in prices) / len(prices)

        # If all prices are the same (no variance), return default elasticity
        if variance == 0:
            return -1.5
        std_dev = math.sqrt(varariance)

        if mean_price > 0:
            cv = std_dev / mean_price
            # Map CV to elasticity (higher variance = more elastic)
            elasticity = -1.0 - (cv * 2)
            return max(-3.0, min(-0.5, elasticity))

    return -1.5

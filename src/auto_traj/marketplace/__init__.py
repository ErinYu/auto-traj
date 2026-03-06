"""
Marketplace Module - Agent-Native Pricing & Monetization.

Provides advanced pricing engine, demand forecasting, and revenue optimization
for the trajectory data marketplace.

Agent-Native: All primitives are standalone functions that can be composed
via prompts or used in traditional code.
"""

from auto_traj.marketplace.pricing import (
    # Core pricing functions
    calculate_dynamic_price,
    calculate_demand_multiplier,
    apply_subscription_discount,
    optimize_pricing,
    forecast_revenue,

    # Price tracking
    track_price_change,
    get_price_history,
    get_current_pricing,

    # Configuration
    PricingConfig,
    DemandFactors,
    PriceSensitivity,
    PriceHistory,
    RevenueForecast,

    # Enumerations
    QualityTier,
    DemandLevel,
    SubscriptionTier,
)

__all__ = [
    # Core pricing functions
    "calculate_dynamic_price",
    "calculate_demand_multiplier",
    "apply_subscription_discount",
    "optimize_pricing",
    "forecast_revenue",

    # Price tracking
    "track_price_change",
    "get_price_history",
    "get_current_pricing",

    # Configuration
    "PricingConfig",
    "DemandFactors",
    "PriceSensitivity",
    "PriceHistory",
    "RevenueForecast",

    # Enumerations
    "QualityTier",
    "DemandLevel",
    "SubscriptionTier",
]

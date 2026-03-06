"""Tests for pricing engine module."""

import pytest
from datetime import datetime, timedelta

# Add src path
import sys
sys.path.insert(0, '/tmp/MedSociety/auto-traj/src')

from auto_traj.marketplace.pricing import (
    calculate_dynamic_price,
    calculate_demand_multiplier,
    apply_subscription_discount,
    optimize_pricing,
    forecast_revenue,
    track_price_change,
    get_price_history,
    get_current_pricing,
    _clear_price_history,
    QualityTier,
    DemandLevel,
    SubscriptionTier,
    DemandFactors,
    PricingConfig,
    PriceHistory,
)


# Setup: Clear store before each test in tracking class
@pytest.fixture(autouse=True)
def clear_store():
    """Clear price history store before each test."""
    _clear_price_history()
    yield


# ============================================================================
# Dynamic Pricing Tests
# ============================================================================

class TestDynamicPricing:
    """Test dynamic price calculation."""

    def test_standard_quality_free_tier(self):
        """Test pricing for standard quality, free tier user."""
        price = calculate_dynamic_price(
            trajectory_id="traj_001",
            quality_score=0.6,
            subscription_tier=SubscriptionTier.FREE,
        )

        # Standard tier base price is $0.01
        assert price > 0
        assert price < 1.0

    def test_premium_quality_enterprise_tier(self):
        """Test pricing for premium quality, enterprise user gets discount."""
        standard_price = calculate_dynamic_price(
            trajectory_id="traj_001",
            quality_score=0.8,
            subscription_tier=SubscriptionTier.FREE,
        )

        enterprise_price = calculate_dynamic_price(
            trajectory_id="traj_001",
            quality_score=0.8,
            subscription_tier=SubscriptionTier.ENTERPRISE,
        )

        # Enterprise should pay less due to 35% discount
        assert enterprise_price < standard_price

    def test_rare_trajectory_premium(self):
        """Test rare trajectories get price premium."""
        normal_price = calculate_dynamic_price(
            trajectory_id="traj_001",
            quality_score=0.7,
            is_rare=False,
        )

        rare_price = calculate_dynamic_price(
            trajectory_id="traj_002",
            quality_score=0.7,
            is_rare=True,
        )

        # Rare should cost 1.5x more
        assert rare_price > normal_price
        assert abs(rare_price / normal_price - 1.5) < 0.1

    def test_quality_bonus(self):
        """Test quality score bonus above tier threshold."""
        low_premium = calculate_dynamic_price(
            trajectory_id="traj_001",
            quality_score=0.71,  # Just above premium threshold
        )

        high_premium = calculate_dynamic_price(
            trajectory_id="traj_002",
            quality_score=0.89,  # Near elite threshold
        )

        # Higher quality should cost more
        assert high_premium > low_premium

    def test_sample_quality_free(self):
        """Test sample quality is free."""
        price = calculate_dynamic_price(
            trajectory_id="traj_001",
            quality_score=0.3,
        )

        # Sample quality should be free
        assert price == 0.0


# ============================================================================
# Demand Multiplier Tests
# ============================================================================

class TestDemandMultiplier:
    """Test demand-based pricing."""

    def test_low_demand_discount(self):
        """Test low demand applies discount."""
        factors = DemandFactors(current_requests_per_hour=20)
        multiplier = calculate_demand_multiplier(factors)

        # Low demand should have 0.8x multiplier
        assert multiplier < 1.0
        assert abs(multiplier - 0.8) < 0.1

    def test_surge_pricing(self):
        """Test surge pricing during high demand."""
        factors = DemandFactors(current_requests_per_hour=600)
        multiplier = calculate_demand_multiplier(factors)

        # Surge demand should have high multiplier (capped at 3.0)
        assert multiplier > 1.5
        assert multiplier <= 3.0

    def test_business_hours_premium(self):
        """Test business hours premium."""
        normal_factors = DemandFactors(
            current_requests_per_hour=100,
            is_business_hours=False,
        )
        business_factors = DemandFactors(
            current_requests_per_hour=100,
            is_business_hours=True,
        )

        normal_multiplier = calculate_demand_multiplier(normal_factors)
        business_multiplier = calculate_demand_multiplier(business_factors)

        # Business hours should cost ~10% more
        assert business_multiplier > normal_multiplier

    def test_weekend_discount(self):
        """Test weekend discount."""
        weekday_factors = DemandFactors(
            current_requests_per_hour=100,
            is_weekend=False,
        )
        weekend_factors = DemandFactors(
            current_requests_per_hour=100,
            is_weekend=True,
        )

        weekday_multiplier = calculate_demand_multiplier(weekday_factors)
        weekend_multiplier = calculate_demand_multiplier(weekend_factors)

        # Weekend should cost ~10% less
        assert weekend_multiplier < weekday_multiplier

    def test_seasonal_adjustment(self):
        """Test seasonal multiplier."""
        normal_factors = DemandFactors(
            current_requests_per_hour=100,
            seasonal_multiplier=1.0,
        )
        peak_factors = DemandFactors(
            current_requests_per_hour=100,
            seasonal_multiplier=1.5,
        )

        normal_multiplier = calculate_demand_multiplier(normal_factors)
        peak_multiplier = calculate_demand_multiplier(peak_factors)

        # Peak season should cost 50% more
        assert peak_multiplier > normal_multiplier
        assert abs(peak_multiplier / normal_multiplier - 1.5) < 0.1


# ============================================================================
# Subscription Discount Tests
# ============================================================================

class TestSubscriptionDiscount:
    """Test subscription tier discounts."""

    def test_free_tier_no_discount(self):
        """Test free tier gets no discount."""
        price = 1.0
        discounted = apply_subscription_discount(price, SubscriptionTier.FREE)

        assert discounted == price

    def test_startup_tier_discount(self):
        """Test startup tier gets 10% discount."""
        price = 1.0
        discounted = apply_subscription_discount(price, SubscriptionTier.STARTUP)

        assert discounted == 0.9

    def test_enterprise_tier_large_discount(self):
        """Test enterprise tier gets 35% discount."""
        price = 1.0
        discounted = apply_subscription_discount(price, SubscriptionTier.ENTERPRISE)

        assert discounted == 0.65

    def test_discount_tier_progression(self):
        """Test higher tiers get better discounts."""
        price = 1.0

        free_price = apply_subscription_discount(price, SubscriptionTier.FREE)
        startup_price = apply_subscription_discount(price, SubscriptionTier.STARTUP)
        business_price = apply_subscription_discount(price, SubscriptionTier.BUSINESS)
        enterprise_price = apply_subscription_discount(price, SubscriptionTier.ENTERPRISE)

        assert free_price > startup_price > business_price > enterprise_price


# ============================================================================
# Pricing Optimization Tests
# ============================================================================

class TestPricingOptimization:
    """Test pricing optimization recommendations."""

    def test_basic_optimization(self):
        """Test basic price optimization."""
        # Create some historical data
        history = [
            PriceHistory(
                trajectory_id="traj_001",
                timestamp=datetime.utcnow() - timedelta(hours=3),
                quality_tier=QualityTier.STANDARD,
                price_usd=0.01,
                demand_level=DemandLevel.MODERATE,
                subscription_tier=SubscriptionTier.FREE,
                factors_applied={},
            )
            for _ in range(5)
        ]

        result = optimize_pricing(
            trajectory_id="traj_001",
            quality_score=0.6,
            current_price_usd=0.01,
            historical_data=history,
        )

        assert "current_price_usd" in result
        assert "recommended_price_usd" in result
        assert "expected_revenue_change_pct" in result
        assert result["current_price_usd"] == 0.01

    def test_confidence_levels(self):
        """Test confidence based on data amount."""
        # Low confidence (minimal data)
        low_history = [
            PriceHistory(
                trajectory_id="traj_001",
                timestamp=datetime.utcnow(),
                quality_tier=QualityTier.STANDARD,
                price_usd=0.01,
                demand_level=DemandLevel.MODERATE,
                subscription_tier=SubscriptionTier.FREE,
                factors_applied={},
            )
        ]

        # High confidence (lots of data)
        high_history = low_history * 15

        low_result = optimize_pricing(
            trajectory_id="traj_001",
            quality_score=0.6,
            current_price_usd=0.01,
            historical_data=low_history,
        )

        high_result = optimize_pricing(
            trajectory_id="traj_001",
            quality_score=0.6,
            current_price_usd=0.01,
            historical_data=high_history,
        )

        assert low_result["confidence"] == "low"
        assert high_result["confidence"] == "high"


# ============================================================================
# Revenue Forecast Tests
# ============================================================================

class TestRevenueForecast:
    """Test revenue forecasting."""

    def test_basic_forecast(self):
        """Test basic revenue forecast."""
        forecast = forecast_revenue(
            period_days=30,
            current_daily_revenue=100.0,
            current_daily_volume=1000,
        )

        assert forecast.predicted_revenue_usd > 0
        assert forecast.predicted_volume > 0
        assert forecast.period_end > forecast.period_start

    def test_growth_adjustment(self):
        """Test forecast with market growth."""
        no_growth = forecast_revenue(
            period_days=30,
            current_daily_revenue=100.0,
            current_daily_volume=1000,
            demand_factors=DemandFactors(market_growth_rate=0.0),
        )

        with_growth = forecast_revenue(
            period_days=30,
            current_daily_revenue=100.0,
            current_daily_volume=1000,
            demand_factors=DemandFactors(market_growth_rate=0.1),
        )

        # Growth should increase forecast
        assert with_growth.predicted_revenue_usd > no_growth.predicted_revenue_usd

    def test_confidence_interval(self):
        """Test forecast includes confidence interval."""
        forecast = forecast_revenue(
            period_days=30,
            current_daily_revenue=100.0,
            current_daily_volume=1000,
        )

        lower, upper = forecast.confidence_interval
        assert lower < forecast.predicted_revenue_usd < upper

    def test_scenario_analysis(self):
        """Test forecast includes optimistic/pessimistic scenarios."""
        forecast = forecast_revenue(
            period_days=30,
            current_daily_revenue=100.0,
            current_daily_volume=1000,
        )

        # Optimistic should be higher than predicted
        assert forecast.optimistic_revenue_usd > forecast.predicted_revenue_usd

        # Pessimistic should be lower than predicted
        assert forecast.pessimistic_revenue_usd < forecast.predicted_revenue_usd


# ============================================================================
# Price Tracking Tests
# ============================================================================

class TestPriceTracking:
    """Test price history tracking."""

    def test_track_and_retrieve(self):
        """Test tracking price changes and retrieving history."""
        track_price_change(
            trajectory_id="traj_001",
            quality_tier=QualityTier.STANDARD,
            price_usd=0.01,
            demand_level=DemandLevel.MODERATE,
            subscription_tier=SubscriptionTier.FREE,
            factors_applied={"base": 0.01},
        )

        history = get_price_history("traj_001")

        assert len(history) == 1
        assert history[0].price_usd == 0.01

    def test_multiple_tracks(self):
        """Test tracking multiple price changes."""
        for i in range(5):
            track_price_change(
                trajectory_id="traj_001",
                quality_tier=QualityTier.STANDARD,
                price_usd=0.01 + (i * 0.001),
                demand_level=DemandLevel.MODERATE,
                subscription_tier=SubscriptionTier.FREE,
                factors_applied={},
            )

        history = get_price_history("traj_001", limit=10)

        assert len(history) == 5
        # Most recent should be first
        assert history[0].price_usd > history[-1].price_usd

    def test_history_limit(self):
        """Test history limit parameter."""
        for _ in range(10):
            track_price_change(
                trajectory_id="traj_001",
                quality_tier=QualityTier.STANDARD,
                price_usd=0.01,
                demand_level=DemandLevel.MODERATE,
                subscription_tier=SubscriptionTier.FREE,
                factors_applied={},
            )

        history = get_price_history("traj_001", limit=5)

        assert len(history) == 5


# ============================================================================
# Batch Pricing Tests
# ============================================================================

class TestBatchPricing:
    """Test batch pricing calculation."""

    def test_batch_pricing(self):
        """Test pricing multiple trajectories at once."""
        trajectory_ids = ["traj_001", "traj_002", "traj_003"]
        quality_scores = {
            "traj_001": 0.6,
            "traj_002": 0.8,
            "traj_003": 0.4,
        }

        prices = get_current_pricing(
            trajectory_ids=trajectory_ids,
            quality_scores=quality_scores,
        )

        assert len(prices) == 3
        assert "traj_001" in prices
        assert "traj_002" in prices
        assert "traj_003" in prices

        # Higher quality should cost more
        assert prices["traj_002"] > prices["traj_001"] > prices["traj_003"]

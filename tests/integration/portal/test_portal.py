"""Tests for self-service portal."""

import pytest
from fastapi.testclient import TestClient

# Add src path
import sys
sys.path.insert(0, '/tmp/MedSociety/auto-traj/src')

from auto_traj.portal.app import app


# ============================================================================
# Portal API Tests
# ============================================================================

client = TestClient(app, follow_redirects=False)


class TestPortalRoutes:
    """Test portal route handlers."""

    def test_home_page(self):
        """Test home page loads."""
        response = client.get("/")
        assert response.status_code == 200
        assert "Auto-Traj Marketplace" in response.text

    def test_catalog_page(self):
        """Test catalog page loads."""
        response = client.get("/catalog")
        assert response.status_code == 200
        assert "Data Catalog" in response.text

    def test_analytics_page(self):
        """Test analytics page loads."""
        response = client.get("/analytics")
        assert response.status_code == 200
        assert "Usage Analytics" in response.text

    def test_downloads_page(self):
        """Test downloads page loads."""
        response = client.get("/downloads")
        assert response.status_code == 200
        assert "Download Center" in response.text

    def test_subscription_page(self):
        """Test subscription page loads."""
        response = client.get("/subscription")
        assert response.status_code == 200
        assert "Subscription Management" in response.text

    def test_settings_page(self):
        """Test settings page loads."""
        response = client.get("/settings")
        assert response.status_code == 200
        assert "Settings" in response.text

    def test_compliance_page(self):
        """Test compliance page loads."""
        response = client.get("/compliance")
        assert response.status_code == 200
        assert "Privacy & GDPR Compliance" in response.text

    def test_billing_page(self):
        """Test billing page loads."""
        response = client.get("/billing")
        assert response.status_code == 200
        assert "Billing & Usage" in response.text

    def test_login_page(self):
        """Test login page loads."""
        response = client.get("/login")
        assert response.status_code == 200
        assert "Sign In" in response.text


class TestCatalogAPI:
    """Test catalog API endpoints."""

    def test_search_catalog_all(self):
        """Test catalog search with no filters."""
        response = client.get("/api/catalog/search")
        assert response.status_code == 200

        data = response.json()
        assert "results" in data
        assert "total" in data
        assert data["total"] == 3

    def test_search_catalog_with_query(self):
        """Test catalog search with text query."""
        response = client.get("/api/catalog/search?query=analyze")
        assert response.status_code == 200

        data = response.json()
        assert data["total"] == 1
        assert "analyze" in data["results"][0]["task_description"].lower()

    def test_search_catalog_with_framework(self):
        """Test catalog search filtered by framework."""
        response = client.get("/api/catalog/search?framework=langchain")
        assert response.status_code == 200

        data = response.json()
        assert data["total"] == 1
        assert data["results"][0]["agent_framework"] == "langchain"

    def test_search_catalog_with_quality(self):
        """Test catalog search filtered by quality."""
        response = client.get("/api/catalog/search?min_quality=0.8")
        assert response.status_code == 200

        data = response.json()
        assert data["total"] == 1
        assert data["results"][0]["quality_score"] >= 0.8


class TestAnalyticsAPI:
    """Test analytics API endpoints."""

    def test_usage_analytics(self):
        """Test usage analytics endpoint."""
        response = client.get("/api/analytics/usage")
        assert response.status_code == 200

        data = response.json()
        assert "daily_usage" in data
        assert "cost_by_tier" in data
        assert "framework_usage" in data
        assert len(data["daily_usage"]) == 7


class TestTrajectoryDetail:
    """Test trajectory detail page."""

    def test_trajectory_detail_found(self):
        """Test trajectory detail page for existing trajectory."""
        response = client.get("/catalog/traj_001")
        assert response.status_code == 200
        assert "traj_001" in response.text
        assert "Task Description" in response.text

    def test_trajectory_detail_not_found(self):
        """Test trajectory detail page for missing trajectory."""
        response = client.get("/catalog/traj_999")
        assert response.status_code == 404


class TestRedirects:
    """Test redirect behaviors."""

    def test_logout_redirects(self):
        """Test logout redirects to login."""
        response = client.get("/logout")
        # FastAPI converts 303 to 307 for GET requests
        assert response.status_code == 307
        assert "/login" in response.headers["location"]


class TestPostActions:
    """Test POST actions."""

    def test_login_post_redirects(self):
        """Test login POST redirects to home."""
        response = client.post("/login", data={
            "username": "testuser",
            "password": "testpass"
        })
        assert response.status_code == 303
        assert "/" in response.headers["location"]

    def test_subscribe_upgrade(self):
        """Test subscription upgrade request."""
        response = client.post("/subscription/upgrade", data={
            "tier": "startup"
        })
        assert response.status_code == 303
        assert "/subscription" in response.headers["location"]

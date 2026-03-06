"""
Self-Service Portal - Web UI for Marketplace & Monetization.

Provides web interface for data catalog browsing, subscription management,
download management, and usage analytics.

Agent-native: All routes delegate to primitives in api/, marketplace/,
and compliance/ modules. No business logic in the web layer.
"""

from fastapi import FastAPI, Request, Depends, HTTPException, Form
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
import os

# Import our agent-native primitives
from auto_traj.api.auth import authenticate_user, generate_token, AuthConfig
from auto_traj.api.rate_limit import check_rate_limit, UserTier
from auto_traj.api.query import query_trajectories, TrajectoryQuery, TrajectoryFilter
from auto_traj.api.billing import calculate_usage_cost, PricingTier
from auto_traj.api.license import apply_license_terms, LicenseType
from auto_traj.api.delivery import generate_download_link, DownloadLink, DownloadFormat
from auto_traj.marketplace.pricing import (
    calculate_dynamic_price,
    get_current_pricing,
    QualityTier as MarketplaceQualityTier,
    SubscriptionTier,
)
from auto_traj.compliance.provenance import get_provenance, trace_lineage
from auto_traj.compliance.gdpr import handle_access_request


# ============================================================================
# FastAPI Application
# ============================================================================

app = FastAPI(
    title="Auto-Traj Marketplace Portal",
    description="Self-service portal for trajectory data marketplace",
    version="1.0.0",
)

# Mount static files and templates
static_dir = os.path.join(os.path.dirname(__file__), "static")
templates_dir = os.path.join(os.path.dirname(__file__), "templates")

app.mount("/static", StaticFiles(directory=static_dir), name="static")
templates = Jinja2Templates(directory=templates_dir)


# ============================================================================
# Demo Data (In production, this would come from databases)
# ============================================================================

DEMO_USER = {
    "user_id": "demo_user",
    "name": "Demo User",
    "email": "demo@auto-traj.com",
    "tier": "free",
    "api_key": "demo_key_" + "x" * 32,
    "created_at": datetime.utcnow() - timedelta(days=30),
}

DEMO_TRAJECTORIES = [
    {
        "trajectory_id": "traj_001",
        "agent_framework": "langchain",
        "task_description": "Analyze customer data",
        "quality_score": 0.9,
        "status": "completed",
        "timestamp": "2026-03-01T10:00:00Z",
        "num_steps": 5,
        "cost_usd": 0.02,
        "price_usd": 0.15,
    },
    {
        "trajectory_id": "traj_002",
        "agent_framework": "autogen",
        "task_description": "Generate report",
        "quality_score": 0.7,
        "status": "completed",
        "timestamp": "2026-03-02T14:30:00Z",
        "num_steps": 3,
        "cost_usd": 0.015,
        "price_usd": 0.05,
    },
    {
        "trajectory_id": "traj_003",
        "agent_framework": "crewai",
        "task_description": "Process data",
        "quality_score": 0.4,
        "status": "failed",
        "timestamp": "2026-03-03T09:15:00Z",
        "num_steps": 2,
        "cost_usd": 0.01,
        "price_usd": 0.0,
    },
]

USAGE_STATS = {
    "api_calls": 45,
    "api_limit": 100,
    "downloads": 12,
    "total_cost_usd": 0.85,
    "this_month_cost": 0.85,
}


# ============================================================================
# Dependencies
# ============================================================================

def get_current_user(request: Request) -> Dict[str, Any]:
    """Get current user from session (demo implementation)."""
    # In production, this would check session/cookie
    return DEMO_USER


# ============================================================================
# Routes - Home & Authentication
# ============================================================================

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Home page."""
    # For demo, always pass user context
    # In production, check session
    return templates.TemplateResponse(
        "index.html",
        {"request": request, "user": DEMO_USER, "usage": USAGE_STATS},
    )


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """Login page."""
    return templates.TemplateResponse("login.html", {"request": request})


@app.post("/login")
async def login(username: str = Form(...), password: str = Form(...)):
    """Handle login."""
    # In production, authenticate_user() would be called here
    return RedirectResponse(url="/", status_code=303)


@app.get("/logout")
async def logout():
    """Handle logout."""
    # In production, clear session
    return RedirectResponse(url="/login")


# ============================================================================
# Routes - Data Catalog
# ============================================================================

@app.get("/catalog", response_class=HTMLResponse)
async def catalog_page(request: Request):
    """Data catalog browser."""
    return templates.TemplateResponse(
        "catalog.html",
        {
            "request": request,
            "user": DEMO_USER,
            "trajectories": DEMO_TRAJECTORIES,
        },
    )


@app.get("/api/catalog/search")
async def search_catalog(
    query: Optional[str] = None,
    framework: Optional[str] = None,
    min_quality: Optional[float] = None,
):
    """Search catalog via API."""
    results = DEMO_TRAJECTORIES

    # Apply filters
    if query:
        results = [t for t in results if query.lower() in t["task_description"].lower()]

    if framework:
        results = [t for t in results if t["agent_framework"] == framework]

    if min_quality:
        results = [t for t in results if t["quality_score"] >= min_quality]

    return {"results": results, "total": len(results)}


@app.get("/catalog/{trajectory_id}", response_class=HTMLResponse)
async def trajectory_detail(request: Request, trajectory_id: str):
    """Trajectory detail page."""
    # Find trajectory
    trajectory = next((t for t in DEMO_TRAJECTORIES if t["trajectory_id"] == trajectory_id), None)

    if not trajectory:
        raise HTTPException(status_code=404, detail="Trajectory not found")

    # Get provenance
    provenance = get_provenance(trajectory_id)
    lineage = trace_lineage(trajectory_id)

    return templates.TemplateResponse(
        "trajectory_detail.html",
        {
            "request": request,
            "user": DEMO_USER,
            "trajectory": trajectory,
            "provenance": provenance,
            "lineage": lineage,
        },
    )


# ============================================================================
# Routes - Subscription & Billing
# ============================================================================

@app.get("/subscription", response_class=HTMLResponse)
async def subscription_page(request: Request):
    """Subscription management page."""
    tier_pricing = {
        "free": {"name": "Free", "price": 0, "api_limit": 100, "features": ["100 API calls/day", "Basic support"]},
        "startup": {"name": "Startup", "price": 29, "api_limit": 1000, "features": ["1,000 API calls/day", "Priority support", "10% discount"]},
        "enterprise": {"name": "Enterprise", "price": 299, "api_limit": 10000, "features": ["10,000 API calls/day", "24/7 support", "35% discount", "Custom integrations"]},
    }

    current_tier = tier_pricing[DEMO_USER["tier"]]

    return templates.TemplateResponse(
        "subscription.html",
        {
            "request": request,
            "user": DEMO_USER,
            "current_tier": current_tier,
            "all_tiers": tier_pricing,
        },
    )


@app.post("/subscription/upgrade")
async def upgrade_subscription(tier: str = Form(...)):
    """Handle subscription upgrade."""
    # In production, would call billing primitive and process payment
    return RedirectResponse(url="/subscription?upgraded=true", status_code=303)


@app.get("/billing", response_class=HTMLResponse)
async def billing_page(request: Request):
    """Billing and usage page."""
    return templates.TemplateResponse(
        "billing.html",
        {
            "request": request,
            "user": DEMO_USER,
            "usage": USAGE_STATS,
        },
    )


# ============================================================================
# Routes - Downloads
# ============================================================================

@app.get("/downloads", response_class=HTMLResponse)
async def downloads_page(request: Request):
    """Downloads management page."""
    # Demo download history
    downloads = [
        {
            "link_id": "dl_001",
            "trajectory_id": "traj_001",
            "format": "json",
            "created_at": "2026-03-06T10:00:00Z",
            "expires_at": "2026-03-07T10:00:00Z",
            "status": "ready",
            "download_url": "#",
        },
    ]

    return templates.TemplateResponse(
        "downloads.html",
        {
            "request": request,
            "user": DEMO_USER,
            "downloads": downloads,
        },
    )


@app.post("/downloads/request")
async def request_download(
    trajectory_ids: str = Form(...),
    format: str = Form(...),
):
    """Request data export."""
    # Parse trajectory IDs
    ids = [tid.strip() for tid in trajectory_ids.split(",")]

    # In production, would call generate_download_link() primitive
    link = generate_download_link(
        trajectory_ids=ids,
        export_format=DownloadFormat(format),
        user_id=DEMO_USER["user_id"],
    )

    return RedirectResponse(url="/downloads?requested=true", status_code=303)


# ============================================================================
# Routes - Analytics Dashboard
# ============================================================================

@app.get("/analytics", response_class=HTMLResponse)
async def analytics_page(request: Request):
    """Usage analytics dashboard."""
    return templates.TemplateResponse(
        "analytics.html",
        {
            "request": request,
            "user": DEMO_USER,
            "usage": USAGE_STATS,
        },
    )


@app.get("/api/analytics/usage")
async def get_usage_analytics():
    """Get usage analytics data for charts."""
    # Demo data - would query real analytics in production
    return {
        "daily_usage": [
            {"date": "2026-03-01", "api_calls": 12, "downloads": 2},
            {"date": "2026-03-02", "api_calls": 18, "downloads": 3},
            {"date": "2026-03-03", "api_calls": 15, "downloads": 4},
            {"date": "2026-03-04", "api_calls": 0, "downloads": 1},
            {"date": "2026-03-05", "api_calls": 0, "downloads": 1},
            {"date": "2026-03-06", "api_calls": 0, "downloads": 1},
            {"date": "2026-03-07", "api_calls": 0, "downloads": 0},
        ],
        "cost_by_tier": {
            "sample": 0.0,
            "standard": 0.35,
            "premium": 0.50,
        },
        "framework_usage": {
            "langchain": 15,
            "autogen": 18,
            "crewai": 12,
        },
    }


# ============================================================================
# Routes - Settings & API Keys
# ============================================================================

@app.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request):
    """Settings page."""
    return templates.TemplateResponse(
        "settings.html",
        {
            "request": request,
            "user": DEMO_USER,
        },
    )


@app.post("/settings/api-key")
async def regenerate_api_key():
    """Regenerate API key."""
    # In production, would create new API key using auth primitive
    return RedirectResponse(url="/settings?regenerated=true", status_code=303)


# ============================================================================
# Routes - Compliance
# ============================================================================

@app.get("/compliance", response_class=HTMLResponse)
async def compliance_page(request: Request):
    """Compliance and privacy page."""
    return templates.TemplateResponse(
        "compliance.html",
        {
            "request": request,
            "user": DEMO_USER,
        },
    )


@app.post("/compliance/export-my-data")
async def export_my_data():
    """Request GDPR data export."""
    # In production, would call handle_portability_request()
    return RedirectResponse(url="/compliance?export_requested=true", status_code=303)


@app.post("/compliance/delete-my-data")
async def delete_my_data():
    """Request GDPR data deletion."""
    # In production, would call handle_erasure_request()
    return RedirectResponse(url="/compliance?delete_requested=true", status_code=303)


# ============================================================================
# Run Server (for development)
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)

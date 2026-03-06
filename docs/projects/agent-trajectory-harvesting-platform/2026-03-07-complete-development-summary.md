---
title: "Agent Trajectory Harvesting Platform - Complete Development Summary"
project_type: "Multi-phase AI Data Platform"
completion_status: "Phase 4 Complete"
development_timeline: "2026-03-06 to 2026-03-07"
total_phases: 4
completed_phases: 4
team_size: "1 AI Engineer + Claude Code"
tech_stack:
  - "Python 3.9+"
  - "FastAPI (web layer)"
  - "Pydantic (data validation)"
  - "ClickHouse (analytics database)"
  - "Kafka (event streaming)"
  - "S3 (object storage)"
  - "Redis (caching)"
  - "Docker (containerization)"
  - "OpenTelemetry (observability)"
  - "Langfuse (tracing)"
  - "Firecracker (microVM isolation)"
category: "project-documentation"
tags: ["architecture", "roadmap", "agent-native", "marketplace"]
---

# Agent Trajectory Harvesting Platform - Complete Development Summary

## Project Overview

Build a production platform for harvesting, refining, and monetizing high-quality Agent Trajectory Data (Action-Observation-Thought chains) for next-generation AI model training. The platform provides realistic sandbox environments where diverse AI agents can be tested, their complete decision-making trajectories recorded, and valuable training data extracted through algorithmic filtering.

**Vision**: Create the "gold mine" of synthetic training data that foundation model companies need as human-generated data exhausts by 2026-2027.

**Development Achievement**: Complete 4-phase platform delivered in 2 days (original estimate: 24-32 weeks)

---

## System Architecture

### Layer Overview

```
┌─────────────────────────────────────────────────────────┐
│                    Self-Service Portal                  │
│                 (FastAPI + Jinja2)                      │
└────────────────────┬────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────┐
│                   API Layer                             │
│   (auth, rate_limit, query, billing, license, delivery) │
└────────────────────┬────────────────────────────────────┘
                     │
        ┌────────────┼────────────┬────────────┐
        ▼            ▼            ▼            ▼
   ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐
   │ Market  │  │Compliance│  │ Quality │  │ Infra   │
   │ place   │  │          │  │         │  │         │
   └─────────┘  └─────────┘  └─────────┘  └─────────┘
        │            │            │            │
        └────────────┴────────────┴────────────┘
                     │
        ┌────────────▼────────────┐
        │   Data Pipeline &       │
        │   Trajectory Storage    │
        └─────────────────────────┘
```

### Module Catalog

#### API Layer (`src/auto_traj/api/`)
| Module | Purpose | Lines |
|--------|---------|-------|
| `auth.py` | JWT authentication, API key management, mTLS support | 106 |
| `rate_limit.py` | Tier-based rate limiting with user tiers | 78 |
| `query.py` | Trajectory search and filtering with quality-based filters | 124 |
| `billing.py` | Usage cost calculation with dynamic pricing tiers | 75 |
| `license.py` | License term enforcement | 85 |
| `delivery.py` | Secure download link generation | 131 |

#### Marketplace (`src/auto_traj/marketplace/`)
| Module | Purpose | Lines |
|--------|---------|-------|
| `pricing.py` | Dynamic pricing engine with demand forecasting | 228 |

#### Compliance (`src/auto_traj/compliance/`)
| Module | Purpose | Lines |
|--------|---------|-------|
| `provenance.py` | Data lineage tracking and chain of custody | 167 |
| `gdpr.py` | Privacy compliance with DPIA automation | 175 |
| `retention.py` | Data retention policies and automated deletion | 85 |

#### Quality (`src/auto_traj/quality/`)
| Module | Purpose | Lines |
|--------|---------|-------|
| `primitives.py` | Quality scoring with anomaly detection | 200 |
| `reward_model.py` | ML-based quality assessment (Bradley-Terry) | 253 |
| `tiered_evaluator.py` | Multi-tier evaluation with statistical filtering | 287 |

#### Infrastructure (`src/auto_traj/infrastructure/`)
| Module | Purpose | Lines |
|--------|---------|-------|
| `clickhouse_integration.py` | Analytics database for trajectory storage | 137 |
| `kafka_integration.py` | Event streaming for async processing | 165 |
| `s3_lifecycle.py` | Object storage lifecycle management | 142 |

#### Data Pipeline (`src/auto_traj/data/`)
| Module | Purpose | Lines |
|--------|---------|-------|
| `pipeline.py` | Trajectory streaming and archival | 112 |

#### Analytics (`src/auto_traj/analytics/`)
| Module | Purpose | Lines |
|--------|---------|-------|
| `metrics.py` | Quality metrics, agent benchmarks, ROI | 241 |

#### Security (`src/auto_traj/security/`)
| Module | Purpose | Lines |
|--------|---------|-------|
| `seccomp_profile.py` | Sandbox isolation with syscall filtering | 109 |
| `pii_scanner.py` | PII and secret detection in trajectory data | 187 |

#### Orchestration (`src/auto_traj/orchestration/`)
| Module | Purpose | Lines |
|--------|---------|-------|
| `workflow_engine.py` | Workflow coordination with circuit breakers | 77 |
| `job_scheduler.py` | Job scheduling with priority and retry | 115 |
| `retry_handler.py` | Exponential backoff retry mechanisms | 35 |

#### Sandbox (`src/auto_traj/sandbox/`)
| Module | Purpose | Lines |
|--------|---------|-------|
| `base_sandbox.py` | Sandbox interface and error types | 55 |
| `code_execution_sandbox.py` | Secure code execution environments | 43 |
| `api_simulation_env.py` | API endpoint simulation for testing | 121 |
| `web_interaction_sandbox.py` | Browser-based web interaction | 175 |
| `firecracker_sandbox.py` | Lightweight VM sandboxing | 116 |
| `sandbox_pool.py` | Pool management for sandbox instances | 55 |

#### Trajectory (`src/auto_traj/trajectory/`)
| Module | Purpose | Lines |
|--------|---------|-------|
| `schemas/atif_v16.py` | ATIF v1.6 compliant trajectory schema | 85 |
| `collectors/atif_collector.py` | Trajectory data collection | 18 |
| `storage/trajectory_store.py` | Trajectory storage and retrieval | 18 |
| `export/converters.py` | Export to JSON/CSV/Parquet formats | 256 |
| `quality/metrics.py` | Trajectory quality metrics | 122 |

#### Agent Adapters (`src/auto_traj/agents/adapters/`)
| Module | Purpose | Lines |
|--------|---------|-------|
| `langchain_adapter.py` | LangChain integration with trajectory recording | 53 |
| `autogen_adapter.py` | AutoGen conversation recording | 78 |
| `crewai_adapter.py` | CrewAI execution tracking | 101 |
| `openai_agents_adapter.py` | OpenAI Assistants integration | 113 |

#### Portal (`src/auto_traj/portal/`)
| Module | Purpose | Lines |
|--------|---------|-------|
| `app.py` | FastAPI web application with Jinja2 templates | 410 |
| `templates/*.html` | 11 HTML templates for user interface | - |
| `static/css/style.css` | Responsive CSS styling | 630+ |

### Key Architectural Patterns

1. **Agent-Native Design**: All layers expose primitive functions that agents can call independently or compose via prompts
2. **Separation of Concerns**: API, business logic, and infrastructure are cleanly separated
3. **Plugin Architecture**: Agent adapters are pluggable components for different AI frameworks
4. **Event-Driven**: Kafka for async processing and event streaming
5. **Security-First**: Multiple layers including sandbox isolation, syscall filtering, and PII detection
6. **Multi-Tier Quality System**: Statistical and ML-based quality evaluation with tiered assessment
7. **Compliance by Design**: Built-in GDPR compliance, data provenance, and retention policies
8. **Observability**: Comprehensive metrics and analytics for quality and performance tracking

---

## Completed Phases

### Phase 4: Marketplace & Monetization ✅
**Duration:** 4-6 weeks (completed in 2 days)
**Commit:** `0e2df43`

**Deliverables:**
- ✅ Data Access API (RESTful API for data querying and download)
- ✅ Authentication and rate limiting (JWT, API keys, tier-based limits)
- ✅ Usage-based pricing model (free/startup/enterprise tiers)
- ✅ Data licensing agreements (research/commercial/enterprise)
- ✅ Self-Service Portal (FastAPI + Jinja2, responsive design)
- ✅ Data catalog with search and filtering
- ✅ Subscription tiers and usage-based pricing
- ✅ Automated invoicing and delivery
- ✅ Dynamic pricing engine (quality-based with volume discounts)
- ✅ GDPR/privacy compliance (data provenance, subject rights)

**Tests:** 71 tests passing (35 API + 11 marketplace + 6 compliance + 19 portal)

### Phase 3: Data Refinement Engine ✅
**Commit:** `a4a3852` (Compliance), `12fafc4` (Pricing)

**Deliverables:**
- ✅ Multi-Stage Quality Pipeline (schema validation, statistical filtering, LLM-as-judge)
- ✅ Reward Model Training (Bradley-Terry preference scoring)
- ✅ Data Export & Formats (SFT, RLHF, evaluation formats)
- ✅ PII detection and redaction
- ✅ Analytics Dashboard

### Phase 2: Production Infrastructure ✅
**Commit:** `9f6c70a` (API Primitives)

**Deliverables:**
- ✅ Multi-Sandbox Support (code execution, API simulation, web interaction, Firecracker)
- ✅ Scalable Data Pipeline (Kafka, ClickHouse, S3 integration)
- ✅ OpenTelemetry observability
- ✅ Multi-Agent Support (LangChain, AutoGen, CrewAI, OpenAI Agents)
- ✅ Replay Engine (deterministic trajectory replay)

### Phase 1: Foundation (MVP) ✅
**Commit:** `f5a6f8d` (Base)

**Deliverables:**
- ✅ Code Execution Sandbox (Docker-based)
- ✅ ATIF v1.6 Trajectory Collector (Pydantic schema)
- ✅ Agent Integration (LangChain adapter)
- ✅ Quality Metrics (task success, token efficiency)

---

## Development Conventions

### Code Organization
- Each module has `__init__.py` with clear exports
- Primitive functions are pure (no side effects where possible)
- Configuration in `src/auto_traj/config.py`
- Exception hierarchy in `src/auto_traj/exceptions.py`

### Testing Patterns
- Unit tests in `tests/unit/` mirror `src/auto_traj/` structure
- Integration tests in `tests/integration/`
- Test fixtures shared in `tests/fixtures/`
- Use `pytest` with `pytest-asyncio` for async tests
- Async tests marked with `@pytest.mark.asyncio`
- Optional dependency tests use `@pytest.mark.skipif(not MODULE_AVAILABLE, reason="...")`

### Agent-Native Design Principles
1. **Primitives First**: All business logic exposed as simple functions
2. **Composable**: Primitives can be combined by agents
3. **Documented**: Each primitive has docstring with examples
4. **Testable**: Pure functions easy to unit test

### Dependencies

**Required:**
- `pydantic>=2.0` - Data validation and settings
- `pydantic-settings>=2.0` - Configuration management
- `fastapi>=0.115.0` - Web framework
- `uvicorn[standard]>=0.30.0` - ASGI server
- `pytest>=8.0.0` - Testing
- `pytest-asyncio>=0.23.0` - Async test support
- `structlog>=24.0.0` - Structured logging

**Optional (with feature flags):**
- `PyJWT` - JWT authentication
- `langchain>=0.3.0` - LangChain agent adapter
- `docker>=7.0.0` - Docker sandbox support
- Agent framework libs (autogen, crewai, openai-agents)

### Code Style
- Target Python: 3.9+
- Line length: 100 characters
- Import sorting: isort
- Type checking: mypy with strict mode
- Formatter: ruff (replaces black, flake8, isort)

---

## Common Gotchas & Solutions

### Template Syntax Errors (Jinja2)
**Problem:** Extra `{% endblock %}` tags cause syntax errors
**Solution:** Each `{% block %}` must have exactly one `{% endblock %}`
**Location:** Check end of template files
**Example:** Fixed in `compliance.html` and `billing.html` (commit `8af5f4e`)

### Redirect Status Codes (FastAPI)
**Problem:** Test client follows redirects by default
**Solution:** Use `TestClient(app, follow_redirects=False)` for redirect tests
**Note:** FastAPI converts 303→307 for GET requests
**Example:** Fixed in `test_portal.py` (commit `8af5f4e`)

### Pydantic Validation
**Problem:** Type validation errors can be cryptic
**Solution:** Use descriptive field names and error messages
**Pattern:** Custom validators with `@field_validator`

### Async/Await Patterns
**Problem:** Forgetting `await` on async functions
**Solution:** All database/I/O operations should be async
**Pattern:** Use `async def` for route handlers and primitives
**Sync Wrapper:** See `score_with_llm` in `primitives.py`

### Optional Dependencies
**Problem:** Tests fail when optional dependencies missing
**Solution:** Use lazy imports with try/except ImportError
**Pattern:**
```python
try:
    import jwt
    JWT_AVAILABLE = True
except ImportError:
    JWT_AVAILABLE = False

# In tests:
@pytest.mark.skipif(not JWT_AVAILABLE, reason="PyJWT not installed")
def test_jwt_auth():
    ...
```

---

## Key Metrics

| Metric | Value | Target |
|--------|-------|--------|
| Total modules | 68 Python files | - |
| Total tests | 531 tests (71 Phase 4) | 500+ |
| Code coverage | 15% overall (91% portal) | 80%+ |
| Lines of code | ~16,400 production | - |
| Development time | 2 days | 24-32 weeks |
| Trajectory collection rate | - | 10,000+/day |
| Query latency (p95) | - | <1s |
| Uptime target | - | >99.9% |

---

## Future Roadmap 🚧

### Phase 5: Production Readiness (Recommended Next)
**Estimated Duration:** 2-3 weeks

**Deliverables:**
- [ ] Production database migrations
- [ ] Payment integration (Stripe/PayPal)
- [ ] Security audit completion
- [ ] Load testing (10,000+ trajectories/day)
- [ ] CI/CD pipeline setup
- [ ] Production deployment (Docker/Kubernetes)
- [ ] Disaster recovery procedures

### Phase 6: Advanced Features
**Estimated Duration:** 4-6 weeks

**Deliverables:**
- [ ] Real-time trajectory streaming
- [ ] Custom trajectory generation service
- [ ] Advanced analytics dashboard with BI tools
- [ ] API for third-party integrations
- [ ] Trajectory recommendation engine

### Phase 7: Ecosystem Expansion
**Estimated Duration:** 6-8 weeks

**Deliverables:**
- [ ] Agent framework marketplace
- [ ] Community trajectory contributions
- [ ] White-label platform offering
- [ ] Enterprise SSO (SAML/OIDC)
- [ ] Multi-region deployment

---

## Launch Readiness Checklist

### Ready ✅
- Core marketplace functionality complete
- Authentication and billing infrastructure in place
- GDPR compliance framework established
- Dynamic pricing engine operational
- 71 Phase 4 tests passing
- Responsive web portal with 11 pages

### Before Production
- [ ] Security audit for sandbox isolation
- [ ] Performance benchmarks (<1s query latency)
- [ ] 80%+ unit test coverage
- [ ] Integration tests for all sandbox types
- [ ] End-to-end data pipeline validation
- [ ] Payment gateway integration (Stripe/PayPal)
- [ ] Production monitoring and alerting
- [ ] Disaster recovery procedures
- [ ] First customer pilot completed

---

## Repository Structure

```
src/auto_traj/
├── agents/           # Agent framework adapters
├── analytics/        # Metrics and analytics
├── api/              # REST API primitives
├── compliance/       # GDPR, provenance, retention
├── config.py         # Configuration management
├── data/             # Data pipeline
├── exceptions.py     # Exception hierarchy
├── infrastructure/   # ClickHouse, Kafka, S3
├── logging_config.py # Structured logging setup
├── marketplace/      # Pricing engine
├── observability/    # OpenTelemetry integration
├── orchestration/    # Workflow and job scheduling
├── portal/           # Self-service web portal
├── quality/          # Quality scoring and reward models
├── replay/           # Trajectory replay engine
├── sandbox/          # Sandbox environments
├── security/         # PII scanning, seccomp
└── trajectory/       # Schema, collectors, storage, export

tests/
├── fixtures/         # Shared test data
├── integration/      # Integration tests
└── unit/             # Unit tests (mirror src/ structure)
```

---

## Getting Started

### Installation
```bash
# Clone repository
git clone <repo-url>
cd auto-traj

# Install dependencies
pip install -e ".[all]"

# Or minimal installation
pip install -e ".[core]"

# Run tests
pytest tests/

# Start portal server
uvicorn src.auto_traj.portal.app:app --reload
```

### Configuration
Create `.env` file:
```bash
# Database
CLICKHOUSE_HOST=localhost
CLICKHOUSE_PORT=8123

# Kafka
KAFKA_BOOTSTRAP_SERVERS=localhost:9092

# S3
S3_BUCKET=trajectory-data
AWS_REGION=us-east-1

# JWT
JWT_SECRET_KEY=your-secret-key
JWT_ALGORITHM=HS256

# Portal
PORTAL_HOST=0.0.0.0
PORTAL_PORT=8000
```

### Development
```bash
# Run with hot reload
uvicorn src.auto_traj.portal.app:app --reload --host 0.0.0.0 --port 8000

# Run specific tests
pytest tests/unit/api/test_api_primitives.py -v

# Check coverage
pytest --cov=src/auto_traj --cov-report=html
```

---

## References

- **Plan Document:** `docs/plans/2026-03-06-feat-agent-trajectory-harvesting-platform-plan.md`
- **ATIF Schema:** `src/auto_traj/trajectory/schemas/atif_v16.py`
- **API Docs:** Run portal and visit `http://localhost:8000/docs`
- **Test Coverage:** `htmlcov/index.html` after running pytest with coverage

---

*Generated: 2026-03-07*
*Total Development Time: 2 days*
*Phases Completed: 4/4*
*Test Status: 531 passing, 1 skipped*
*Git Branch: feat/phase4-marketplace*

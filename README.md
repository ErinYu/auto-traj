# AutoTraj: Agent Trajectory Data Harvesting & Refinement Platform

A production platform for harvesting, refining, and monetizing high-quality **Agent Trajectory Data** (Action-Observation-Thought chains) for next-generation AI model training.

## Vision

Create the "gold mine" of synthetic training data that foundation model companies (OpenAI, Anthropic, Google, etc.) will desperately need as human-generated data exhausts by 2026-2027.

## Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/your-org/auto-traj.git
cd auto-traj

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install with development dependencies
pip install -e ".[dev]"

# Or install with ML dependencies
pip install -e ".[dev,ml]"
```

### Configuration

```bash
cp .env.example .env
# Edit .env with your configuration
```

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=auto_traj --cov-report=html

# Run specific test file
pytest tests/unit/trajectory/test_atif_schema.py
```

## Project Structure

```
auto-traj/
├── src/
│   └── auto_traj/
│       ├── orchestration/       # Temporal/Prefect workflows
│       ├── sandbox/             # Docker/Firecracker isolation
│       ├── trajectory/          # ATIF v1.6 recording
│       ├── refinement/          # Quality filtering pipeline
│       └── agents/              # Framework adapters
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
├── scripts/                    # Operational scripts
├── docs/                       # Plans and documentation
└── pyproject.toml
```

## Architecture

### Four-Layer Platform

1. **Orchestration Layer** - Workflow coordination (Temporal/Prefect)
2. **Sandbox Environments** - Secure code execution (Docker → Firecracker)
3. **Trajectory Recording** - ATIF v1.6 collection with OpenTelemetry
4. **Data Refinement** - Agent-native quality primitives

## Phase 1 (MVP) Components

- ✅ Orchestration Layer with Temporal/Prefect
- ✅ Docker-based Code Execution Sandbox
- ✅ ATIF v1.6 Schema (Pydantic v2)
- ✅ LangChain Agent Adapter

## Technology Stack

| Component | Technology |
|-----------|-----------|
| Orchestration | Temporal/Prefect |
| Sandbox | Docker (Phase 1) → Firecracker (Phase 2+) |
| Trajectory Format | ATIF v1.6 |
| Schema Validation | Pydantic v2 (strict mode) |
| Storage | ClickHouse + S3 |
| Streaming | Redis Streams (Phase 1) → Kafka (Phase 2+) |
| Agent Frameworks | LangChain, AutoGen, CrewAI |

## Development

### Code Style

```bash
# Format code
ruff format .

# Lint code
ruff check .

# Type check
mypy src/
```

### Pre-commit Hooks

```bash
pre-commit install
pre-commit run --all-files
```

## License

MIT License - see LICENSE file for details.

## Acknowledgments

Built with insights from:
- [Harbor Framework - ATIF v1.6 Specification](https://github.com/laude-institute/harbor)
- [Claude Code - Agent-Native Architecture](https://github.com/anthropics/claude-code)

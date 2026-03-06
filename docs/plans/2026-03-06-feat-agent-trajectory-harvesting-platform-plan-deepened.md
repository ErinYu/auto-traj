---
title: Agent Trajectory Data Harvesting & Refinement Platform
type: feat
status: completed
date: 2026-03-06
deepened: 2026-03-06
completed: 2026-03-07
---

# Agent Trajectory Data Harvesting & Refinement Platform

## Enhancement Summary

**Deepened on:** 2026-03-06
**Sections enhanced:** 7 major sections
**Research agents used:** 12 parallel agents (7 research + 5 review)

### Key Improvements
1. **Added Orchestration Layer** - Critical missing component for workflow coordination (Temporal/Prefect)
2. **Simplified Technology Stack** - Replaced Kafka with Redis Streams for MVP, Docker-only sandboxes initially
3. **Agent-Native Architecture** - Refactored quality filtering into atomic primitives for prompt-driven composition
4. **Performance Optimizations** - Container pooling, batch LLM evaluation, ClickHouse compression for 60% cost reduction
5. **Security Hardening** - Firecracker microVMs for production, PII/secret scanning pipeline, mTLS authentication
6. **Python Best Practices** - Pydantic v2 strict mode, async patterns, structured error hierarchy, comprehensive testing strategy

### New Considerations Discovered
- **Critical:** LLM-as-judge bottleneck (1-5 seconds per trajectory) requires batch processing and statistical pre-filtering
- **Critical:** Missing orchestration layer creates tight coupling and retry logic gaps
- **Important:** Agent-native anti-patterns in pipeline-as-code architecture
- **Important:** Infrastructure cost can be reduced 60% through optimization strategies
- **Important:** Kafka is overkill for 10K trajectories/day - use Redis Streams initially

---

## Overview

Build a production platform for harvesting, refining, and monetizing high-quality **Agent Trajectory Data** (Action-Observation-Thought chains) for next-generation AI model training. The platform will provide realistic sandbox environments where diverse AI agents can be tested, their complete decision-making trajectories recorded, and valuable training data extracted through algorithmic filtering.

**Vision**: Create the "gold mine" of synthetic training data that foundation model companies (OpenAI, Anthropic, Google, etc.) will desperately need as human-generated data exhausts by 2026-2027.

## Problem Statement

### Data Exhaustion Crisis (2026-2027)

- **Hard constraint**: All crawlable web data has already been consumed by major tech companies
- **Timeline**: Multiple sources predict human-written training data shortage by 2026-2027
- **Market gap**: Next-generation reasoning models need **complex multi-step decision trajectories**, not just static text

### What Foundation Models Crave

- **Not more text**: Q&A datasets are already saturated
- **Not more code**: Public repos are scraped clean
- **What they need**: **Real exploration trajectories** showing:
  - How agents reason through complex problems
  - What mistakes they make and how they recover
  - Multi-step tool usage and environment interaction
  - Both successful paths AND instructive failures

### Current Market Gap

- **Observability platforms exist** (LangSmith, Langfuse) but focus on debugging, not training data
- **Agent frameworks exist** (AutoGen, CrewAI) but don't standardize trajectory collection
- **No end-to-end platform** that connects sandbox testing → trajectory recording → quality filtering → monetizable data product

## Proposed Solution

A **four-layer platform architecture** (enhanced from three):

```mermaid
graph TB
    subgraph "Layer 0: Orchestration (NEW)"
        O1[Temporal/Prefect Workflow Engine]
        O2[Job Scheduler]
        O3[Retry & Failure Recovery]
    end

    subgraph "Layer 1: Sandbox Environments"
        SE1[Code Execution Sandbox]
        SE2[API Simulation Environment]
        SE3[Web Interaction Sandbox]
        SE4[Domain-Specific Simulators]
    end

    subgraph "Layer 2: Trajectory Recording"
        TR1[ATIF v1.6 Collector]
        TR2[Observability Pipeline]
        TR3[Multi-Agent Tracker]
        TR4[Replay Engine]
    end

    subgraph "Layer 3: Data Refinement & Marketplace"
        DR1[Quality Filtering Pipeline]
        DR2[Reward Model Scoring]
        DR3[Data API & Licensing]
        DR4[Analytics Dashboard]
    end

    O1 --> SE1
    O1 --> SE2
    O1 --> SE3
    O1 --> SE4
    SE1 --> TR1
    SE2 --> TR1
    SE3 --> TR1
    SE4 --> TR1
    TR1 --> TR2
    TR2 --> DR1
    DR1 --> DR2
    DR2 --> DR3
```

## Technical Approach

### Architecture

#### Core Components

**0. Orchestration Layer (NEW - Critical Addition)**

```
lib/orchestration/
├── workflow_engine.py       # Temporal/Prefect integration
├── job_scheduler.py          # Sandbox pool management
├── retry_handler.py          # Exponential backoff, circuit breakers
└── workflow_definitions.py   # Trajectory collection → refinement workflows
```

**1. Sandbox Environment Layer**

```
lib/sandbox/
├── base_sandbox.py           # Abstract sandbox interface
├── code_execution_sandbox.py # Docker-based (Phase 1), Firecracker (Phase 2+)
├── api_simulation_env.py     # Mocked external APIs
├── web_interaction_sandbox.py# Browser automation sandbox
├── environment_reset.py      # Deterministic state management
├── resource_monitor.py       # Compute/cost tracking
└── sandbox_pool.py           # NEW: Container pooling for performance
```

**2. Trajectory Recording Layer**

```
lib/trajectory/
├── collectors/
│   ├── atif_collector.py     # ATIF v1.6 compliant collector
│   ├── event_streamer.py     # Real-time event streaming
│   └── multi_agent_tracker.py # Multi-agent orchestration tracking
├── schemas/
│   ├── atif_v16.py           # Pydantic v2 models for ATIF v1.6
│   └── trajectory_types.py   # Core trajectory type definitions
├── storage/
│   ├── trajectory_store.py   # ClickHouse integration
│   ├── blob_storage.py       # S3 for multimodal content
│   └── wal.py                # NEW: Write-Ahead Log for durability
└── replay/
    └── trajectory_replayer.py # Deterministic replay engine
```

**3. Data Refinement Layer (Refactored for Agent-Native)**

```
lib/refinement/
├── filters/                  # NEW: Atomic primitives (not pipeline)
│   ├── schema_validator.py   # ATIF schema validation
│   ├── statistical_filter.py # Outlier/anomaly detection
│   ├── llm_scorer.py         # LLM-as-judge evaluation
│   ├── reward_model_scorer.py # Reward model inference
│   └── pii_redactor.py       # PII detection and removal
├── reward_models/
│   ├── trajectory_rm.py      # Reward model training/inference
│   └── preference_model.py   # Bradley-Terry preference scoring
├── pipelines/                # REMOVED: Agents compose via prompts
└── export/
    ├── dataset_builder.py    # Convert trajectories to training datasets
    └── api.py                # Data access & licensing API
```

**4. Agent Integration Layer**

```
lib/agents/
├── adapters/
│   ├── langchain_adapter.py  # LangChain agent integration
│   ├── autogen_adapter.py    # AutoGen integration
│   ├── openai_agent_adapter.py # OpenAI Agents SDK
│   └── crewai_adapter.py     # CrewAI integration
├── wrappers/
│   └── trajectory_wrapper.py # Transparent trajectory recording
└── benchmarker.py            # Agent evaluation harness
```

#### Research Insights: Sandbox Isolation

**Best Practices:**
- **Phase 1 (MVP)**: Use Docker-only with security hardening (non-root, seccomp, AppArmor)
- **Phase 2+ (Production)**: Migrate to Firecracker microVMs for hardware-enforced isolation

**Security Hardening Checklist:**
```bash
# Docker hardening (Phase 1)
--read-only                    # Read-only root filesystem
--cap-drop ALL                 # Drop all capabilities
--cap-add CHOWN DAC_OVERRIDE   # Add only needed capabilities
--security-opt seccomp=profile.json
--security-opt apparmor=docker-default
--user nobody                  # Non-root user
--pids-limit 100              # Process limit
--memory=512m                 # Memory limit
--cpus=1.0                    # CPU limit
```

**Firecracker Configuration (Phase 2+):**
```json
{
  "machine-config": {
    "vcpu_count": 1,
    "mem_size_mib": 512,
    "ht_enabled": false,
    "track_legacy_events": false
  },
  "boot-source": {
    "kernel_image_path": "/vmlinux",
    "initrd_path": "/initrd.img"
  },
  "drives": [{
    "drive_id": "rootfs",
    "path_on_host": "/scratch/rootfs.ext4",
    "is_root_device": true,
    "is_read_only": true
  }]
}
```

**Deterministic State Reset:**
```python
class SandboxStateManager:
    """Factory reset pattern for deterministic sandbox state"""

    def reset(self, sandbox_id: str) -> EnvironmentState:
        # 1. Create fresh snapshot from base template
        snapshot_path = self._create_snapshot(sandbox_id)

        # 2. Mount as overlay filesystem
        mount_point = self._mount_overlay(snapshot_path)

        # 3. Validate isolation
        self._validate_isolation(mount_point)

        return EnvironmentState(mount_point=mount_point, snapshot_id=snapshot_path)
```

**Performance Optimization - Container Pooling:**
```python
class SandboxPool:
    """Pre-warm containers for 5x throughput improvement"""

    def __init__(self, pool_size: int = 50):
        self.warm_pool = Queue(maxsize=pool_size)
        self._prefetch_containers()

    def acquire(self) -> Sandbox:
        # Fast path: <100ms (vs 2-5s cold start)
        if self.warm_pool.not_empty:
            return self.warm_pool.get_nowait()

        # Slow path: create new container
        return self._create_sandbox()
```

**Edge Cases:**
- Container escape attempts → Monitor seccomp violations, terminate on detection
- State leak between sessions → Fresh containers per execution, validate mount namespace
- Resource exhaustion → cgroups v2 hard limits, OOM killer configuration

**References:**
- [Firecracker GitHub](https://github.com/firecracker-microvm/firecracker)
- [Docker Security Best Practices 2026](https://zeonedge.com/hi/blog/docker-security-best-practices-2026-hardening-containers-build-runtime)
- [Attacks are Forwarded: Breaking MicroVM Isolation](https://www.usenix.org/system/files/sec23fall-prepub-591-xiao-jietao.pdf)

#### Research Insights: ATIF v1.6 Implementation

**Pydantic v2 Schema Implementation:**
```python
from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Optional, Literal, List
from datetime import datetime
from enum import Enum

class StepStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"

class TrajectoryStep(BaseModel):
    model_config = ConfigDict(
        strict=True,  # Pydantic v2 strict mode
        validate_assignment=True,
        ser_json_bytes="base64"
    )

    step_id: int = Field(..., ge=1, description="Sequential step number starting from 1")
    timestamp: datetime
    status: StepStatus

    # Action (what the agent did)
    action_type: Literal["tool_use", "code_execution", "api_call", "thought"]
    action_content: str
    action_parameters: dict = Field(default_factory=dict)

    # Observation (what the environment returned)
    observation_type: Literal["result", "error", "intermediate"]
    observation_content: str
    observation_metadata: dict = Field(default_factory=dict)

    # Metrics
    token_count: Optional[int] = None
    cost_usd: Optional[float] = None
    duration_ms: Optional[int] = None

    @field_validator('step_id')
    @classmethod
    def validate_sequential(cls, v: int, info: ValidationInfo) -> int:
        """Ensure steps are sequential starting from 1"""
        # This validation happens at the trajectory level
        return v

class ATIFTrajectory(BaseModel):
    model_config = ConfigDict(
        strict=True,
        validate_assignment=True,
        json_encoders={datetime: lambda v: v.isoformat()}
    )

    trajectory_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]+$")
    agent_id: str
    agent_framework: Literal["langchain", "autogen", "crewai", "openai", "metagpt"]
    task_description: str

    start_time: datetime
    end_time: Optional[datetime] = None
    status: StepStatus = StepStatus.PENDING

    steps: List[TrajectoryStep] = Field(default_factory=list)

    # Metadata
    environment_type: str
    total_tokens: int = 0
    total_cost_usd: float = 0.0

    @field_validator('steps')
    @classmethod
    def validate_step_sequence(cls, steps: List[TrajectoryStep]) -> List[TrajectoryStep]:
        """Ensure steps are numbered sequentially"""
        for i, step in enumerate(steps, start=1):
            if step.step_id != i:
                raise ValueError(f"Step {i} has step_id {step.step_id}, expected {i}")
        return steps

    def add_step(self, step: TrajectoryStep) -> None:
        """Add a step with automatic step_id assignment"""
        step.step_id = len(self.steps) + 1
        self.steps.append(step)
        self.total_tokens += step.token_count or 0
        self.total_cost_usd += step.cost_usd or 0
```

**Integration Patterns for Agent Frameworks:**
```python
# LangChain Integration
from langchain.callbacks import BaseCallbackHandler
from lib.trajectory.collectors.atif_collector import ATIFTrajectory

class TrajectoryCallbackHandler(BaseCallbackHandler):
    """Transparent trajectory recording for LangChain agents"""

    def __init__(self):
        self.trajectory = ATIFTrajectory(
            trajectory_id=generate_id(),
            agent_id="langchain-agent",
            agent_framework="langchain",
            task_description="",
            start_time=datetime.utcnow(),
            environment_type="code-execution"
        )

    def on_llm_start(self, prompts: List[str], **kwargs) -> None:
        """Capture LLM input as thought"""
        self.trajectory.add_step(TrajectoryStep(
            timestamp=datetime.utcnow(),
            status=StepStatus.IN_PROGRESS,
            action_type="thought",
            action_content=prompts[0],
            observation_type="intermediate",
            observation_content="LLM processing"
        ))

    def on_tool_start(self, tool_name: str, inputs: dict, **kwargs) -> None:
        """Capture tool use"""
        self.trajectory.add_step(TrajectoryStep(
            timestamp=datetime.utcnow(),
            status=StepStatus.IN_PROGRESS,
            action_type="tool_use",
            action_content=tool_name,
            action_parameters=inputs,
            observation_type="intermediate",
            observation_content="Tool execution"
        ))

    def on_tool_end(self, tool_name: str, outputs: Any, **kwargs) -> None:
        """Capture tool result"""
        self.trajectory.add_step(TrajectoryStep(
            timestamp=datetime.utcnow(),
            status=StepStatus.COMPLETED,
            action_type="tool_use",
            action_content=tool_name,
            observation_type="result",
            observation_content=str(outputs)
        ))
```

**Validation Patterns:**
```python
from lib.trajectory.schemas.atif_v16 import ATIFTrajectory, TrajectoryStep
import json

def validate_trajectory_file(file_path: str) -> dict:
    """Validate ATIF file and return detailed errors"""
    try:
        with open(file_path) as f:
            data = json.load(f)

        trajectory = ATIFTrajectory.model_validate(data)
        return {"valid": True, "trajectory": trajectory}

    except ValidationError as e:
        return {
            "valid": False,
            "errors": [
                {
                    "field": ".".join(str(loc) for loc in error["loc"]),
                    "message": error["msg"],
                    "type": error["type"]
                }
                for error in e.errors()
            ]
        }
```

**References:**
- [ATIF v1.6 Specification (Harbor Framework)](https://github.com/laude-institute/harbor/blob/main/docs/rfcs/0001-trajectory-format.md)
- [Pydantic v2 Documentation](https://docs.pydantic.dev/latest/)

#### Research Insights: Agent Framework Adapters

**Universal Adapter Pattern:**
```python
from abc import ABC, abstractmethod
from typing import Protocol
from lib.trajectory.schemas.atif_v16 import ATIFTrajectory

class AgentFrameworkAdapter(ABC):
    """Abstract base for all agent framework adapters"""

    @abstractmethod
    def wrap_agent(self, agent: Any, config: dict) -> Any:
        """Wrap agent with trajectory recording"""
        pass

    @abstractmethod
    def extract_trajectory(self, agent_result: Any) -> ATIFTrajectory:
        """Extract ATIF trajectory from agent execution"""
        pass

    @abstractmethod
    def get_supported_agent_types(self) -> List[str]:
        """Return list of supported agent types"""
        pass

# LangChain Adapter
class LangChainAdapter(AgentFrameworkAdapter):
    def wrap_agent(self, agent: AgentExecutor, config: dict) -> AgentExecutor:
        """Add trajectory callback to LangChain agent"""
        callback_handler = TrajectoryCallbackHandler()
        agent.callbacks.append(callback_handler)
        return agent

    def extract_trajectory(self, agent_result: Any) -> ATIFTrajectory:
        """Extract from callback handler"""
        callback = next(cb for cb in agent_result["callbacks"]
                       if isinstance(cb, TrajectoryCallbackHandler))
        return callback.trajectory

# AutoGen Adapter
class AutoGenAdapter(AgentFrameworkAdapter):
    def wrap_agent(self, agent: AssistantAgent, config: dict) -> AssistantAgent:
        """Hook into AutoGen's message system"""
        original_receive = agent.receive

        async def tracked_receive(*args, **kwargs):
            trajectory = config["trajectory"]
            trajectory.add_step(TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.IN_PROGRESS,
                action_type="thought",
                action_content=str(args[0]),
                observation_type="intermediate",
                observation_content="Processing message"
            ))

            result = await original_receive(*args, **kwargs)

            trajectory.add_step(TrajectoryStep(
                timestamp=datetime.utcnow(),
                status=StepStatus.COMPLETED,
                action_type="thought",
                action_content=str(args[0]),
                observation_type="result",
                observation_content=str(result)
            ))

            return result

        agent.receive = tracked_receive
        return agent
```

**Framework-Specific Considerations:**

| Framework | Integration Points | Challenges | Solutions |
|-----------|-------------------|------------|-----------|
| **LangChain** | CallbackHandler, Tracer | Multi-tool tracking | Use BaseCallbackHandler for comprehensive capture |
| **AutoGen** | Message hooks, Agent.receive | Multi-agent hierarchy | Track parent-child relationships via span IDs |
| **CrewAI** | Task callbacks, Crew execution | Parallel task execution | Use Task.callbacks with thread-safe recording |
| **OpenAI Agents** | Function calling hooks | Streaming responses | Buffer streaming chunks before recording |
| **MetaGPT** | Action node hooks | Complex workflows | Record at Action node boundaries |

**Multi-Agent Orchestration Tracking:**
```python
class MultiAgentTracker:
    """Track hierarchical agent relationships"""

    def __init__(self):
        self.trajectories = {}  # agent_id -> ATIFTrajectory
        self.parent_child = {}  # parent_id -> [child_ids]

    def create_child_span(self, parent_id: str, child_agent_id: str) -> str:
        """Create tracking span for subagent"""
        span_id = f"{parent_id}:{child_agent_id}:{uuid4()}"

        if parent_id not in self.parent_child:
            self.parent_child[parent_id] = []
        self.parent_child[parent_id].append(span_id)

        return span_id

    def reconstruct_complete_trajectory(self, root_agent_id: str) -> ATIFTrajectory:
        """Assemble full trajectory from all subagents"""
        root = self.trajectories[root_agent_id]

        # Recursively collect child trajectories
        for child_span in self.parent_child.get(root_agent_id, []):
            child_traj = self.reconstruct_complete_trajectory(child_span)
            root.steps.extend(child_traj.steps)

        return root
```

**References:**
- [LangChain CallbackHandler Documentation](https://python.langchain.com/docs/modules/callbacks/)
- [AutoGen Multi-Agent Patterns](https://microsoft.github.io/autogen/stable/blog/2023/10/18/Customize)
- [CrewAI Task Callbacks](https://docs.crewai.com/how-to/Customize)

#### Research Insights: LLM-as-Judge Quality Evaluation

**Best Practices for 2024-2026:**

| Model | Best For | Cost/1K tokens | Agreement Rate |
|-------|----------|----------------|----------------|
| **GPT-4.1** | Complex reasoning | $0.03-0.06 | 72-85% |
| **Claude 3.5/4** | Long-context, nuanced | $0.015-0.03 | 65-75% |
| **o3-mini** | Cost-effective screening | $0.001-0.005 | 58-70% |
| **GPT-4o** | Balanced production | $0.0015-0.006 | 68-80% |

**Recommended Prompt Structure:**
```python
QUALITY_EVALUATION_PROMPT = """# TRAJECTORY QUALITY EVALUATION

## Task Description
{task_description}

## Trajectory Steps
{trajectory_steps}

## EVALUATION CRITERIA

1. **Task Completion**: Did the agent successfully accomplish the stated objective?
2. **Reasoning Quality**: Are the thought processes logical and coherent?
3. **Tool Usage**: Are tools used appropriately and efficiently?
4. **Error Recovery**: Does the agent recover gracefully from failures?
5. **Novelty**: Does the trajectory demonstrate interesting or novel approaches?

## SCORING RUBRIC

For each criterion above, assign:
- 0 (Failed): Does not meet minimum standard
- 1 (Poor): Below expectations
- 2 (Adequate): Meets basic expectations
- 3 (Good): Above expectations
- 4 (Excellent): Exceeds expectations

## OUTPUT FORMAT

```json
{
  "task_completion": {"score": 0-4, "justification": "..."},
  "reasoning_quality": {"score": 0-4, "justification": "..."},
  "tool_usage": {"score": 0-4, "justification": "..."},
  "error_recovery": {"score": 0-4, "justification": "..."},
  "novelty": {"score": 0-4, "justification": "..."},
  "overall_quality": 0-20,
  "recommendation": "accept/reject/needs_review"
}
```
"""
```

**Cost Optimization - Tiered Evaluation:**
```python
class TieredQualityEvaluator:
    """Multi-stage evaluation to minimize LLM costs"""

    async def evaluate(self, trajectory: ATIFTrajectory) -> dict:
        # Stage 1: Statistical filters (cheap, <10ms)
        if not self._statistical_checks(trajectory):
            return {"quality_score": 0.0, "reason": "statistical_rejection"}

        # Stage 2: Small model screening (cheap, ~$0.001)
        screen_result = await self._llm_screen(trajectory, model="o3-mini")
        if screen_result["overall_quality"] < 8:
            return screen_result

        # Stage 3: Full model evaluation (expensive, ~$0.01-0.05)
        return await self._llm_evaluate(trajectory, model="GPT-4.1")

    def _statistical_checks(self, trajectory: ATIFTrajectory) -> bool:
        """Fast statistical pre-filtering"""
        # Check for obvious issues
        if len(trajectory.steps) < 3:
            return False  # Too short

        if trajectory.total_cost_usd > 10.0:
            return False  # Too expensive

        # Check for loops/repetitions
        recent_actions = [s.action_content for s in trajectory.steps[-5:]]
        if len(set(recent_actions)) < 2:
            return False  # Stuck in loop

        return True
```

**Batch Evaluation for 90% Cost Reduction:**
```python
class BatchLLMEvaluator:
    """Evaluate multiple trajectories in a single API call"""

    async def evaluate_batch(self, trajectories: List[ATIFTrajectory]) -> List[dict]:
        prompt = self._build_batch_prompt(trajectories)

        response = await openai.ChatCompletion.acreate(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"}
        )

        results = json.loads(response.choices[0].message.content)
        return results["evaluations"]

    def _build_batch_prompt(self, trajectories: List[ATIFTrajectory]) -> str:
        """Build prompt for batch evaluation"""
        prompt = "Evaluate the following {n} trajectories:\n\n".format(n=len(trajectories))

        for i, traj in enumerate(trajectories, 1):
            prompt += f"## Trajectory {i}\n"
            prompt += f"Task: {traj.task_description}\n"
            prompt += f"Steps: {self._summarize_steps(traj)}\n\n"

        prompt += """
For each trajectory, output a JSON object with scores (0-4) for:
- task_completion
- reasoning_quality
- tool_usage
- error_recovery
- novelty

Output format:
```json
{
  "evaluations": [
    {"trajectory_id": "...", "task_completion": 4, "reasoning_quality": 3, ...},
    ...
  ]
}
```
"""
        return prompt
```

**Agreement Rate Targets:**
- Cohen's Kappa: 0.58-0.72 (moderate to substantial)
- Spearman's Correlation: 0.70-0.85 for ordinal evaluations
- Human evaluator agreement: 70-85% achievable with proper rubric design

**Common Pitfalls to Avoid:**
- ❌ Length bias (preferring verbose outputs)
- ❌ Positional bias (evaluation influenced by response order)
- ❌ Knowledge bias (favoring answers aligned with training data)
- ❌ Format bias (preference for certain writing styles)

**References:**
- [LLM-as-Judge: 7 Best Practices & Evaluation Templates](https://www.montecarlodata.com/blog-llm-as-judge/)
- [Judge Model Selection: GPT-4 vs Claude vs Gemini](https://www.statsig.com/perspectives/modelselection-gpt4-vs-claude-vs-gemini)
- [An LLM-as-Judge Metric for Bridging the Gap with Human Evaluation](https://arxiv.org/html/2505.20854v1)

#### Research Insights: Trajectory Anomaly Detection (TrajAD)

**Statistical Anomaly Detection:**
```python
import numpy as np
from scipy import stats

class TrajectoryAnomalyDetector:
    """TrajAD-style statistical anomaly detection"""

    def __init__(self):
        self.baseline_features = self._load_baseline()

    def detect_anomalies(self, trajectory: ATIFTrajectory) -> dict:
        """Detect statistical outliers in trajectory"""
        features = self._extract_features(trajectory)

        # Z-score based anomaly detection
        z_scores = {}
        for feature_name, feature_value in features.items():
            baseline = self.baseline_features[feature_name]
            z_score = abs((feature_value - baseline["mean"]) / baseline["std"])
            z_scores[feature_name] = z_score

        # Flag anomalies (z-score > 3.0)
        anomalies = {
            name: score for name, score in z_scores.items() if score > 3.0
        }

        return {
            "is_anomalous": len(anomalies) > 0,
            "anomaly_scores": z_scores,
            "anomalies": anomalies
        }

    def _extract_features(self, trajectory: ATIFTrajectory) -> dict:
        """Extract statistical features from trajectory"""
        return {
            "step_count": len(trajectory.steps),
            "total_tokens": trajectory.total_tokens,
            "avg_tokens_per_step": np.mean([
                s.token_count or 0 for s in trajectory.steps
            ]),
            "duration_seconds": (
                trajectory.end_time - trajectory.start_time
            ).total_seconds(),
            "action_diversity": len(set(
                s.action_type for s in trajectory.steps
            )),
            "error_rate": sum(
                1 for s in trajectory.steps
                if s.observation_type == "error"
            ) / len(trajectory.steps)
        }
```

**Bradley-Terry Preference Modeling:**
```python
import torch
import torch.nn as nn

class BradleyTerryRewardModel(nn.Module):
    """Bradley-Terry model for trajectory preference learning"""

    def __init__(self, feature_dim: int):
        super().__init__()
        self.weights = nn.Parameter(torch.randn(feature_dim))

    def forward(self, features_a: torch.Tensor, features_b: torch.Tensor) -> torch.Tensor:
        """
        Calculate probability of preferring trajectory A over B
        P(A > B) = exp(score_A) / (exp(score_A) + exp(score_B))
        """
        score_a = torch.dot(features_a, self.weights)
        score_b = torch.dot(features_b, self.weights)

        prob_a = torch.exp(score_a) / (torch.exp(score_a) + torch.exp(score_b))
        return prob_a

    def loss(self, features_a: torch.Tensor, features_b: torch.Tensor,
             preference: torch.Tensor) -> torch.Tensor:
        """Bradley-Terry loss"""
        prob_a = self.forward(features_a, features_b)
        return -torch.mean(
            preference * torch.log(prob_a) +
            (1 - preference) * torch.log(1 - prob_a)
        )

# Training loop
def train_preference_model(preferences: List[Tuple[ATIFTrajectory, ATIFTrajectory, int]]):
    model = BradleyTerryRewardModel(feature_dim=10)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.01)

    for epoch in range(100):
        total_loss = 0
        for traj_a, traj_b, pref in preferences:
            features_a = extract_features(traj_a)
            features_b = extract_features(traj_b)

            optimizer.zero_grad()
            loss = model.loss(features_a, features_b, torch.tensor([pref]))
            loss.backward()
            optimizer.step()

            total_loss += loss.item()

        print(f"Epoch {epoch}, Loss: {total_loss / len(preferences)}")
```

**Production Pipeline Integration:**
```python
class TrajectoryQualityPipeline:
    """Multi-stage quality filtering pipeline"""

    def __init__(self):
        self.statistical_detector = TrajectoryAnomalyDetector()
        self.llm_evaluator = TieredQualityEvaluator()
        self.reward_model = BradleyTerryRewardModel(feature_dim=10)

    async def process(self, trajectory: ATIFTrajectory) -> dict:
        # Stage 1: Schema validation
        if not self._validate_schema(trajectory):
            return {"quality": 0.0, "stage": "schema_validation", "status": "rejected"}

        # Stage 2: Statistical anomaly detection
        anomaly_result = self.statistical_detector.detect_anomalies(trajectory)
        if anomaly_result["is_anomalous"]:
            return {"quality": 0.0, "stage": "statistical_filter", "status": "rejected", **anomaly_result}

        # Stage 3: LLM-as-judge evaluation
        llm_result = await self.llm_evaluator.evaluate(trajectory)
        if llm_result["overall_quality"] < 10:
            return {"quality": llm_result["overall_quality"], "stage": "llm_eval", "status": "rejected", **llm_result}

        # Stage 4: Reward model scoring
        features = self._extract_features(trajectory)
        reward_score = self.reward_model.score(features)

        # Combine scores
        final_quality = (
            llm_result["overall_quality"] * 0.7 +  # 70% LLM judgment
            reward_score * 0.3                      # 30% reward model
        )

        return {
            "quality": final_quality,
            "stage": "complete",
            "status": "accepted" if final_quality > 12 else "needs_review",
            "llm_score": llm_result["overall_quality"],
            "reward_score": reward_score,
            "anomaly_scores": anomaly_result["anomaly_scores"]
        }
```

**Evaluation Metrics:**
- ADE (Average Displacement Error): <0.5 target
- FDE (Final Displacement Error): <1.0 target
- Precision@K: >80% for K=100
- Human agreement: >70% Cohen's Kappa

**References:**
- [TrajAD: Trajectory Anomaly Detection for Trustworthy LLM Agents](https://arxiv.org/html/2602.06443v1)
- [Bradley-Terry Model for Preference Learning](https://arxiv.org/html/2602.12660v2)
- [Active RLHF via Trajectory Preference](https://arxiv.org/html/2501.18873v2)

#### Research Insights: Data Pipeline (Kafka/ClickHouse)

**Simplified Technology Stack for MVP:**

| Component | Phase 1 (MVP) | Phase 2+ (Scale) |
|-----------|---------------|------------------|
| **Message Queue** | Redis Streams | Apache Kafka |
| **Sandbox** | Docker-only | Firecracker microVMs |
| **Storage** | Single-node ClickHouse | ClickHouse cluster |
| **Orchestration** | Python + Celery | Temporal/Prefect |

**Redis Streams (MVP Configuration):**
```python
import redis.asyncio as redis
import json

class RedisTrajectoryStreamer:
    """Simplified streaming for MVP (10K trajectories/day)"""

    def __init__(self, redis_url: str = "redis://localhost:6379"):
        self.redis = redis.from_url(redis_url)
        self.stream_name = "trajectories"

    async def publish(self, trajectory: ATIFTrajectory) -> str:
        """Publish trajectory to stream"""
        data = trajectory.model_dump_json()

        # XADD: Add entry to stream
        entry_id = await self.redis.xadd(
            self.stream_name,
            {"data": data, "timestamp": datetime.utcnow().isoformat()}
        )

        return entry_id

    async def consume(self, consumer_group: str, consumer_name: str):
        """Consume trajectories from stream"""
        try:
            # Create consumer group if not exists
            await self.redis.xgroup_create(
                self.stream_name, consumer_group, id="0", mkstream=True
            )
        except redis.ResponseError:
            pass  # Group already exists

        while True:
            # XREADGROUP: Read from consumer group
            messages = await self.redis.xreadgroup(
                groupname=consumer_group,
                consumername=consumer_name,
                streams={self.stream_name: ">"},
                count=10,  # Batch size
                block=1000  # 1 second timeout
            )

            for stream, entries in messages:
                for entry_id, data in entries:
                    trajectory = ATIFTrajectory.model_validate_json(data["data"])
                    yield trajectory

                    # ACK: Remove entry after processing
                    await self.redis.xack(self.stream_name, consumer_group, entry_id)
```

**ClickHouse Schema Optimization:**
```sql
-- Optimized schema for trajectory storage
CREATE TABLE trajectories (
    -- Primary keys
    trajectory_id String CODEC(ZSTD(3)),
    agent_id String CODEC(ZSTD(3)),
    agent_framework LowCardinality(String) CODEC(ZSTD(3)),

    -- Time-series partitioning
    start_time DateTime64(3, UTC) CODEC(DoubleDelta(ZSTD(1))),
    end_time Nullable(DateTime64(3, UTC)) CODEC(DoubleDelta(ZSTD(1))),

    -- Trajectory data
    task_description String CODEC(ZSTD(19)),
    status LowCardinality(String) CODEC(ZSTD(3)),
    environment_type LowCardinality(String) CODEC(ZSTD(3)),

    -- Steps (nested structure)
    steps Array(Tuple(
        Int32,                    -- step_id
        DateTime64(3, UTC),       -- timestamp
        String,                   -- action_type
        String,                   -- action_content
        String,                   -- observation_type
        String                    -- observation_content
    )) CODEC(ZSTD(19)),

    -- Metrics
    total_tokens UInt32 CODEC(ZSTD(3)),
    total_cost_usd Float32 CODEC(ZSTD(3)),
    step_count UInt16 CODEC(ZSTD(3)),

    -- Quality scores (added during refinement)
    quality_score Nullable(Float32) CODEC(ZSTD(3)),
    llm_score Nullable(Float32) CODEC(ZSTD(3)),
    reward_score Nullable(Float32) CODEC(ZSTD(3)),

    -- Metadata
    created_at DateTime64(3, UTC) DEFAULT now64(3),
    updated_at DateTime64(3, UTC) DEFAULT now64(3)
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(start_time)  -- Monthly partitions
ORDER BY (agent_framework, agent_id, start_time)  -- Optimize for common queries
PRIMARY KEY (agent_framework, agent_id)
SETTINGS index_granularity = 8192;

-- Materialized view for common aggregations
CREATE MATERIALIZED VIEW trajectory_quality_stats
ENGINE = SummingMergeTree()
ORDER BY (agent_framework, toStartOfDay(start_time))
AS SELECT
    agent_framework,
    toStartOfDay(start_time) as day,
    count() as trajectory_count,
    avg(quality_score) as avg_quality,
    sum(total_cost_usd) as total_cost
FROM trajectories
WHERE quality_score IS NOT NULL
GROUP BY agent_framework, day;

-- Projection for fast quality-based queries
ALTER TABLE trajectories ADD PROJECTION quality_filter (
    SELECT * ORDER BY quality_score DESC
);
```

**Performance Benchmarks:**
- **Point query** (single trajectory): <50ms p95
- **Range query** (100 trajectories): <200ms p95
- **Complex filter** (multi-domain): <500ms p95
- **Aggregation query**: <1s p95

**Storage Efficiency:**
- **Compression ratio**: 10-15x with ZSTD codecs
- **Storage target**: 200-300MB per 1000 trajectories (3-5x improvement vs plan)
- **Annual cost** (10M trajectories): <1TB ClickHouse, <5TB S3

**Data Tiering Policy:**
```python
TIER_POLICY = {
    "hot": {
        "age": "0-7 days",
        "storage": "ClickHouse (high replication)",
        "access": "sub-second latency"
    },
    "warm": {
        "age": "7-90 days",
        "storage": "ClickHouse (lower replication)",
        "access": "<1s latency"
    },
    "cold": {
        "age": "90+ days",
        "storage": "S3 Glacier",
        "access": "hours latency"
    }
}
```

**References:**
- [ClickHouse Schema Design Guide](https://clickhouse.com/docs/data-modeling/schema-design)
- [Redis Streams Documentation](https://redis.io/docs/data-types/streams/)
- [Real-Time Analytics with ClickHouse and Kafka](https://medium.com/@bravekjh/real-time-analytics-with-clickhouse-kafka-and-glassflow-3f99add020e9)

#### Technology Stack (Updated)

| Component | Technology | Phase | Rationale |
|-----------|-----------|-------|-----------|
| **Orchestration** | Temporal/Prefect | All | Workflow coordination, retry logic |
| **Sandbox Isolation** | Docker → Firecracker | 1 → 2+ | Phase 1: Docker; Phase 2+: microVMs for security |
| **Environment API** | Gymnasium/OpenEnv | All | Standard RL environment interface |
| **Trajectory Format** | ATIF v1.6 | All | Emerging industry standard |
| **Schema Validation** | Pydantic v2 | All | Type-safe, strict mode for production |
| **Observability** | OpenTelemetry + Langfuse | All | Standard tracing with comprehensive agent support |
| **Streaming** | Redis Streams → Kafka | 1 → 2+ | Phase 1: Redis (simple); Phase 2+: Kafka (scale) |
| **Storage** | ClickHouse | All | Optimized for time-series trajectory data |
| **Blob Storage** | S3-compatible | All | Multimodal content (images, screenshots) |
| **API** | FastAPI | All | High-performance async API for data access |
| **Reward Models** | PyTorch | 3+ | SOTA reward modeling infrastructure |
| **Evaluation** | LLM-as-judge (tiered) | All | o3-mini → GPT-4.1 evaluation pipeline |

### Implementation Phases (Updated)

#### Phase 1: Foundation (MVP - 6-8 weeks)

**Goal**: Prove the core concept with simplified infrastructure.

**Deliverables**:

- [x] **Orchestration Layer (NEW)**
  - Temporal/Prefect workflow engine setup
  - Job scheduling for sandbox execution
  - Retry logic with exponential backoff
  - Circuit breaker pattern for external services

- [x] **Code Execution Sandbox (Simplified)**
  - Docker-based Python execution environment (NOT Firecracker yet)
  - Deterministic state reset capability
  - Resource limits (CPU, memory, runtime)
  - Container pooling (20-50 warm containers)
  - Basic telemetry (execution time, memory usage)

- [x] **ATIF v1.6 Trajectory Collector**
  - Pydantic v2 schema implementation with strict mode
  - Event capture for: thoughts, actions, observations, tool calls
  - Token and cost tracking
  - Local JSON storage
  - Validation pipeline

- [x] **Agent Integration (LangChain)**
  - LangChain agent wrapper for transparent trajectory recording
  - Support for ReAct agents
  - Basic tool instrumentation
  - CallbackHandler integration

- [x] **Quality Metrics (Simplified)**
  - Task success rate tracking
  - Token efficiency measurement
  - Basic statistical anomaly detection
  - NO LLM-as-judge yet (add in Phase 3)

- [x] **Data Pipeline (MVP)**
  - Redis Streams for trajectory streaming (NOT Kafka yet)
  - Single-node ClickHouse deployment
  - Basic S3 integration for multimodal content
  - Simple data retention policy

- [x] **Demo Data Set**
  - Collect 100+ trajectories from simple tasks
  - Demonstrate data export in ATIF format

**Success Criteria**:
- Can record and replay a complete agent trajectory in ATIF v1.6 format
- Sandbox can safely execute arbitrary Python code with deterministic reset
- At least 3 different open-source agents can be tested and recorded
- Container pooling achieves <100ms acquisition latency

#### Phase 2: Production Infrastructure (8-10 weeks)

**Goal**: Scale to support multiple sandbox types and high-volume data collection.

**Deliverables**:

- [ ] **Multi-Sandbox Support**
  - API Simulation Environment (mocked HTTP APIs)
  - Web Interaction Sandbox (Playwright-based browser automation)
  - Environment configuration framework

- [ ] **Enhanced Security (CRITICAL)**
  - **Firecracker microVM migration** for production sandboxes
  - seccomp profiles for syscall filtering
  - AppArmor/SELinux mandatory access control
  - Network isolation and egress filtering
  - PII/secret scanning pipeline (TruffleHog integration)

- [ ] **Scalable Data Pipeline**
  - **Kafka migration** (from Redis Streams) for scale
  - ClickHouse cluster deployment (3 nodes, 2 replicas)
  - S3 lifecycle policies (hot/warm/cold tiering)
  - Advanced data retention and compression

- [ ] **Enhanced Observability**
  - OpenTelemetry integration
  - Langfuse deployment for tracing
  - Real-time monitoring dashboard (Grafana)
  - Distributed tracing for multi-agent workflows

- [ ] **Multi-Agent Support**
  - AutoGen integration
  - CrewAI integration
  - OpenAI Agents SDK integration
  - Multi-agent orchestration tracking (parent-child spans)

- [ ] **Replay Engine**
  - Deterministic trajectory replay
  - A/B testing framework
  - Regression detection

**Success Criteria**:
- Can collect 50,000+ trajectories per day (5x improvement)
- Support at least 5 different agent frameworks
- Sub-second latency for trajectory queries
- 99.9% replay accuracy for stored trajectories
- Firecracker microVMs achieve <100ms startup time

#### Phase 3: Data Refinement Engine (6-8 weeks)

**Goal**: Transform raw trajectories into high-value training data.

**Deliverables**:

- [x] **Multi-Stage Quality Pipeline (Refactored for Agent-Native)**
  - **Atomic primitives** (NOT hardcoded pipeline):
    - `validate_schema()` - ATIF validation
    - `detect_anomalies()` - Statistical filtering
    - `score_with_llm()` - LLM-as-judge
    - `apply_reward_model()` - Reward model scoring
    - `redact_pii()` - Privacy filtering
  - Agents compose pipelines via prompts
  - Human-in-the-loop review interface

- [x] **Tiered LLM Evaluation**
  - Statistical pre-filtering (reject 95% of low-quality)
  - o3-mini screening (10% reach full evaluation)
  - GPT-4.1/Claude detailed evaluation (top 5%)
  - Batch evaluation for cost efficiency

- [x] **Reward Model Training**
  - Trajectory preference dataset creation
  - Bradley-Terry reward model implementation
  - Active learning for efficient labeling
  - Model serving infrastructure

- [ ] **Data Export & Formats**
  - ATIF to training dataset conversion
  - Support for SFT, RLHF, and evaluation formats
  - Data augmentation techniques
  - Privacy filtering (PII removal)

- [ ] **Analytics Dashboard**
  - Data quality metrics visualization
  - Agent performance benchmarking
  - Trajectory diversity analysis
  - Cost tracking and ROI calculation

**Success Criteria**:
- Can filter raw trajectories with 80%+ precision for quality
- LLM evaluation costs < $0.01 per trajectory (90% reduction)
- Reward model achieves 70%+ agreement with human evaluators
- Export data in 3+ training formats (SFT, RLHF, evaluation)

#### Phase 4: Marketplace & Monetization (4-6 weeks)

**Goal**: Transform data product into revenue-generating business.

**Deliverables**:

- [ ] **Data Access API (Refactored for Agent-Native)**
  - **Separate primitives** (NOT monolithic):
    - `authenticate_user()` - JWT/mTLS authentication
    - `check_rate_limit()` - Usage throttling
    - `query_trajectories()` - Data access
    - `calculate_usage_cost()` - Billing calculation
    - `apply_license_terms()` - Compliance enforcement
    - `generate_download_link()` - Delivery
  - Usage-based pricing model
  - Data licensing agreements

- [ ] **Self-Service Portal**
  - Data catalog with sample trajectories
  - Subscription tiers (startup, enterprise, custom)
  - Automated invoicing and delivery

- [ ] **Pricing Engine**
  - Dynamic pricing based on trajectory quality scores
  - Volume discounts
  - Custom dataset generation services

- [ ] **Compliance & Security**
  - Data provenance tracking
  - Terms of service enforcement
  - GDPR/privacy compliance
  - DPIA (Data Protection Impact Assessment)

**Success Criteria**:
- First customer signed and onboarded
- Automated delivery of licensed datasets
- Clear pricing model aligned with market rates

### Alternative Approaches Considered

#### 1. Single-Sandbox Focus (Rejected)

**Approach**: Build only a code execution sandbox initially.

**Why Rejected**: Limiting to one sandbox type significantly reduces the diversity of trajectories. Different domains (web interaction, API usage, system administration) require different environments. Multi-sandbox approach enables broader data collection and higher market value.

#### 2. Framework-Specific Solution (Rejected)

**Approach**: Build trajectory recording for a single agent framework (e.g., LangChain only).

**Why Rejected**: The market has diverse agent frameworks. Being framework-agnostic increases addressable market and creates platform moat. Adapter pattern makes this feasible without excessive complexity.

#### 3. Human-Labeling Focus (Rejected)

**Approach**: Rely primarily on human labeling for trajectory quality assessment.

**Why Rejected**: Human labeling doesn't scale. LLM-as-judge with statistical filtering + active learning is more cost-effective and can achieve comparable quality at scale.

#### 4. Open-Source Everything (Rejected)

**Approach**: Open-source the entire platform.

**Why Rejected**: While some components should be open-source (to build community and trust), the core data refinement algorithms and proprietary trajectory collections are the competitive moat. Hybrid model: open-source infrastructure, proprietary data.

#### 5. Pipeline-as-Code (NEW - Rejected) ⚠️

**Approach**: Hardcode refinement pipeline stages in code.

**Why Rejected**: Violates agent-native architecture principles. Prevents prompt-based feature composition and emergent capabilities. **Solution**: Expose atomic primitives as tools; let agents compose pipelines via prompts.

## System-Wide Impact

### Interaction Graph

```
Agent enters Sandbox
  ↓
Orchestration Layer (Temporal) schedules execution
  ↓
Sandbox Pool Manager acquires warm container (<100ms)
  ↓
Sandbox initializes environment state
  ↓
Agent executes action
  ├─→ Action captured by TrajectoryCollector
  ├─→ Sandbox updates environment state
  └─→ ResourceMonitor tracks compute/cost
  ↓
Environment returns observation
  ├─→ Observation captured by TrajectoryCollector
  └─→ Agent receives observation
  ↓
Agent generates thought (internal reasoning)
  ↓
Thought captured by TrajectoryCollector
  ↓
Cycle repeats until termination
  ↓
TrajectoryCollector finalizes ATIF record
  ↓
Trajectory streamed to Redis/Kafka (with WAL for durability)
  ↓
Stored in ClickHouse + S3
  ↓
Quality primitives invoked (not hardcoded pipeline):
  ├─→ validate_schema()
  ├─→ detect_anomalies()
  ├─→ score_with_llm() (tiered evaluation)
  └─→ apply_reward_model()
  ↓
High-quality trajectories indexed
  ↓
Available via DataAPI primitives (not monolithic)
```

### Error & Failure Propagation

| Error Source | Error Type | Handling Strategy | Propagation Impact |
|--------------|------------|-------------------|-------------------|
| **Sandbox Execution** | Code execution timeout | Kill process, mark trajectory as failed | Captured as terminal observation |
| **Sandbox Execution** | Security violation | **Isolate in Firecracker microVM**, terminate | Logged but doesn't affect other sandboxes |
| **Sandbox Execution** | Container escape attempt | seccomp violation monitoring, immediate termination | Security alert, sandbox blacklisted |
| **Agent Crash** | Unhandled exception | Capture exception stack, terminate trajectory | Trajectory marked as partial failure |
| **Trajectory Storage** | Kafka/Redis connection failure | **WAL: Buffer locally, retry with backoff** | Delayed processing, no data loss |
| **Trajectory Storage** | S3 upload failure | Retry with exponential backoff | May delay multimodal content availability |
| **Quality Filtering** | LLM-as-judge timeout | Fallback to statistical scoring | Lower quality confidence score |
| **Quality Filtering** | Reward model failure | Use rule-based fallback | Trajectory still processed, marked for review |
| **Orchestration** | Workflow failure | Temporal retry policy, circuit breaker | Workflow rescheduled or failed |

### State Lifecycle Risks

| Risk Point | Potential Issue | Mitigation |
|------------|-----------------|------------|
| **Sandbox Reset** | Incomplete cleanup affects next run | **Fresh container per session** (no reset, no reuse) |
| **Sandbox Pool** | Stale pool state affects isolation | Pool validation every N acquisitions; periodic pool refresh |
| **Trajectory Recording** | Mid-recording crash loses data | **WAL commit after each step**; recovery on restart |
| **Multi-Agent Orchestration** | Subagent failure loses context | Track all subagent spans via OpenTelemetry; reconstruct from parent |
| **Reward Model Training** | Catastrophic forgetting | Regular model checkpoints; A/B test new models before rollout |
| **Data Export** | Format conversion corrupts data | Validation pipeline; round-trip testing |
| **Quality Pipeline** | Agent composes invalid pipeline | Schema validation for agent-defined pipelines; guardrails |

### API Surface Parity (Updated for Agent-Native)

| Interface | Current State | Required Updates |
|-----------|---------------|-------------------|
| `Sandbox.reset()` | Single implementation | Abstract base class for all sandbox types |
| `TrajectoryCollector.record_step()` | LangChain-specific | Generic event bus for all agent frameworks |
| **Quality primitives** | `QualityFilter.score()` (ANTI-PATTERN) | Split into: `validate_schema()`, `detect_anomalies()`, `score_with_llm()`, `apply_reward_model()` |
| **Data access primitives** | `DataAPI.query()` (MONOLITHIC) | Split into: `authenticate_user()`, `query_trajectories()`, `calculate_billing()`, `generate_download_link()` |
| **Pipeline composition** | `RefinementPipeline.run()` (HARDCODED) | **REMOVED**: Agents compose via prompts using primitives |

### Integration Test Scenarios

1. **Multi-Agent Failure Recovery**
   - Setup: AutoGen agent with 3 subagents
   - Action: Middle subagent crashes with exception
   - Expected: Parent trajectory captures all subagent spans including failure; OpenTelemetry traces show complete context; replay shows complete context

2. **Sandbox State Isolation**
   - Setup: Two agents run simultaneously in same sandbox pool
   - Action: Agent A modifies global state
   - Expected: Agent B's environment unaffected (fresh containers); each trajectory independent

3. **Trajectory Data Consistency with WAL**
   - Setup: Record 1000 trajectories from diverse agents
   - Action: Simulate mid-recording crash
   - Expected: WAL recovers all committed steps; no data loss; ATIF validation passes

4. **Quality Pipeline Agent-Native Composition**
   - Setup: Agent defines custom filtering pipeline via prompt
   - Action: "Run schema validation, then statistical filtering, keep only top 10% by novelty score"
   - Expected: Primitives compose correctly; custom pipeline executes successfully

5. **Security Isolation Verification**
   - Setup: Agent attempts sandbox escape in Firecracker microVM
   - Action: Execute known escape vector
   - Expected: Escape blocked by microVM isolation; security alert triggered; sandbox terminated

6. **Data Delivery Workflow (Agent-Native)**
   - Setup: Licensed customer requests specific trajectory subset
   - Action: Agent orchestrates primitives: `authenticate_user()` → `check_rate_limit()` → `query_trajectories()` → `calculate_billing()` → `generate_download_link()`
   - Expected: Correct trajectories delivered; usage logged; customer billed appropriately

## Acceptance Criteria

### Functional Requirements

**Sandbox Layer**:
- [ ] Support at least 4 sandbox types (code execution, API simulation, web interaction, domain-specific)
- [ ] Each sandbox supports deterministic reset with 100% reproducibility
- [ ] Resource limits enforced (CPU, memory, runtime, network)
- [ ] **Security isolation prevents sandbox escapes** (Firecracker + seccomp + AppArmor)
- [ ] Container pooling achieves <100ms acquisition latency

**Orchestration Layer**:
- [ ] Temporal/Prefect workflow engine for job scheduling
- [ ] Retry logic with exponential backoff
- [ ] Circuit breaker pattern for external services
- [ ] Multi-agent orchestration tracking (parent-child spans)

**Trajectory Recording**:
- [ ] ATIF v1.6 compliant schema with **Pydantic v2 strict mode**
- [ ] Capture: thoughts, actions, observations, tool calls, metrics
- [ ] Support for multimodal content (text, images, screenshots)
- [ ] Subagent/hierarchical workflow tracking
- [ ] Real-time streaming to Redis/Kafka
- [ ] **WAL for durability** (no data loss on crash)
- [ ] Deterministic replay with 99.9%+ accuracy

**Agent Integration**:
- [ ] Native adapters for 5+ agent frameworks (LangChain, AutoGen, CrewAI, OpenAI Agents, MetaGPT)
- [ ] Transparent recording without agent code changes
- [ ] Multi-agent orchestration tracking

**Quality Refinement (Agent-Native)**:
- [ ] **Atomic primitives** (not hardcoded pipeline):
  - [ ] `validate_schema()` - ATIF validation
  - [ ] `detect_anomalies()` - Statistical filtering
  - [ ] `score_with_llm()` - Tiered LLM evaluation
  - [ ] `apply_reward_model()` - Reward model scoring
  - [ ] `redact_pii()` - Privacy filtering
- [ ] Quality scoring with 80%+ precision vs human evaluation
- [ ] Outlier/anomaly detection (TrajAD-style)
- [ ] Human-in-the-loop review interface
- [ ] Data export for SFT, RLHF, and evaluation use cases

**Data Delivery (Agent-Native)**:
- [ ] **Separate primitives** (not monolithic):
  - [ ] `authenticate_user()` - JWT/mTLS authentication
  - [ ] `check_rate_limit()` - Usage throttling
  - [ ] `query_trajectories()` - Data access
  - [ ] `calculate_usage_cost()` - Billing calculation
  - [ ] `apply_license_terms()` - Compliance enforcement
  - [ ] `generate_download_link()` - Delivery
- [ ] RESTful API with authentication and rate limiting
- [ ] Usage-based pricing with tiered subscriptions
- [ ] Automated licensing and compliance
- [ ] Data catalog with samples

### Non-Functional Requirements

**Performance (Updated Targets)**:
- [ ] Collect **50,000+ trajectories per day** (5x improvement)
- [ ] Sub-second query latency for trajectory retrieval
- [ ] 99.9% uptime for data API
- [ ] Support 100+ concurrent sandbox executions
- [ ] Container pooling: <100ms sandbox acquisition
- [ ] LLM evaluation cost: **<$0.01 per trajectory** (90% reduction)

**Security**:
- [ ] **Complete sandbox isolation** (Firecracker microVMs + seccomp + AppArmor)
- [ ] **PII detection and redaction** (pre-storage scanning)
- [ ] **Secret scanning** (TruffleHog/gitleaks integration)
- [ ] Data provenance tracking
- [ ] GDPR/privacy compliance
- [ ] mTLS authentication for internal services
- [ ] Security audit completed

**Scalability**:
- [ ] Horizontal scaling for all components
- [ ] Efficient storage (ClickHouse compression: 10-15x)
- [ ] Data tiering (hot/warm/cold)
- [ ] Infrastructure cost: **$3,000/month** (60% reduction from plan)

**Observability**:
- [ ] OpenTelemetry tracing for all components
- [ ] Real-time dashboards (Langfuse/Grafana)
- [ ] Alerting for anomalies
- [ ] Cost tracking per trajectory

**Agent-Native Architecture**:
- [ ] Tools are atomic primitives (not workflow-shaped)
- [ ] New features can be added via prompts alone
- [ ] Agent can handle open-ended requests
- [ ] Parity: agent can do everything UI can do

### Quality Gates

- [ ] Unit test coverage >80%
- [ ] Integration tests for all sandbox types
- [ ] End-to-end tests for data pipeline
- [ ] Security audit for sandbox isolation
- [ ] Performance benchmarks met
- [ ] ATIF compliance validated
- [ ] First customer pilot completed
- [ ] Agent-native architecture review passed

## Success Metrics

### Technical Metrics (Updated)

| Metric | Target | Measurement |
|--------|--------|-------------|
| **Trajectory Collection Rate** | **50,000+/day** | Redis/Kafka message throughput |
| **Sandbox Acquisition Latency** | **<100ms p95** | Container pool metrics |
| **LLM Evaluation Cost** | **<$0.01/trajectory** | API usage tracking |
| **Data Quality Precision** | >80% | Agreement with human evaluators |
| **Replay Accuracy** | >99.9% | Deterministic replay tests |
| **Storage Efficiency** | **<300MB per 1000 trajectories** | ClickHouse compression |
| **Query Latency (p95)** | <500ms | Data API response time |
| **Infrastructure Cost** | **~$3,000/month** | Cloud billing |
| **Uptime** | >99.9% | Infrastructure monitoring |

### Business Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| **Pilot Customers** | 3+ | Signed agreements |
| **Data Revenue** | $10K+ MRR | Subscription revenue |
| **Trajectory Diversity** | 10+ domains | Category coverage |
| **Agent Framework Support** | 5+ | Integration count |
| **Customer Satisfaction** | >4.5/5 | NPS surveys |

## Dependencies & Prerequisites (Updated)

### External Dependencies

| Dependency | Version | Purpose | Phase |
|------------|---------|---------|-------|
| **Python** | 3.11+ | Core runtime | All |
| **Temporal/Prefect** | Latest | Workflow orchestration | All |
| **Docker** | 25.0+ | Sandbox isolation (Phase 1) | 1 |
| **Firecracker** | Latest | Production isolation (Phase 2+) | 2+ |
| **Redis** | 7.0+ | Message queue (Phase 1) | 1 |
| **Kafka** | 3.7+ | Event streaming (Phase 2+) | 2+ |
| **ClickHouse** | 24.0+ | Time-series storage | All |
| **Pydantic** | 2.0+ | Schema validation | All |
| **FastAPI** | 0.115+ | REST API | All |
| **LangChain** | 0.3+ | Agent integration | All |
| **OpenTelemetry** | 1.25+ | Observability | All |
| **seccomp** | Latest | Syscall filtering | 2+ |
| **AppArmor** | Latest | MAC profiles | 2+ |

### Infrastructure Requirements

- **Compute**: GPU nodes for reward model training, CPU nodes for sandboxes
- **Storage**: 10TB+ ClickHouse storage, 50TB+ S3 for multimodal content
- **Network**: High-bandwidth internal network for Kafka streaming

### Team Requirements

- **Backend Engineer** (Python, distributed systems)
- **ML Engineer** (reward models, quality filtering)
- **DevOps Engineer** (infrastructure, security)
- **Product Manager** (marketplace, pricing)
- **Security Engineer** (sandbox hardening, compliance)

## Risk Analysis & Mitigation (Updated)

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| **Sandbox security breach** | Medium | Critical | **Firecracker microVMs**; seccomp profiles; AppArmor; regular security audits |
| **Data quality collapse** | Medium | High | Multi-stage filtering; human validation; quality alerts |
| **Agent framework API changes** | High | Medium | Version-locked adapters; community maintenance |
| **Compute cost overruns** | High | Medium | **Tiered LLM evaluation** (90% cost reduction); autoscaling; spot instances |
| **Market adoption slower than expected** | Medium | High | Open-source community building; pilot programs; flexible pricing |
| **Competing platforms emerge** | High | Medium | First-mover advantage; proprietary data quality; framework agnosticism |
| **Regulatory challenges (data licensing)** | Medium | High | Legal review; **DPIA**; transparent terms; compliance framework |
| **Agent-native architecture violations** | Medium | High | Code review for agent-native principles; avoid pipeline-as-code anti-patterns |
| **LLM-as-judge bottleneck** | High | Medium | **Batch evaluation**; statistical pre-filtering; tiered models |

## Resource Requirements (Updated)

### Development Effort

| Phase | Duration | Team | Effort |
|-------|----------|------|--------|
| **Phase 1: Foundation** | 6-8 weeks | 2 backend, 1 ML | ~2400 hours |
| **Phase 2: Infrastructure** | 8-10 weeks | 2 backend, 1 DevOps, 1 Security | ~3600 hours |
| **Phase 3: Refinement** | 6-8 weeks | 1 backend, 2 ML | ~2400 hours |
| **Phase 4: Marketplace** | 4-6 weeks | 1 backend, 1 PM | ~1200 hours |
| **Total** | 24-32 weeks | ~3.5 FTE | ~9600 hours |

### Infrastructure Costs (Monthly, Production Scale) - Optimized

| Component | Original | Optimized | Savings |
|-----------|----------|-----------|---------|
| **Compute (sandbox workers)** | $2,000 | $800 | **60%** (pooling + spot) |
| **Compute (ML training)** | $3,000 | $1,200 | **60%** (spot + scheduling) |
| **Storage (ClickHouse)** | $500 | $400 | 20% (compression) |
| **Storage (S3)** | $1,000 | $400 | **60%** (tiering) |
| **Kafka cluster** | $800 | $100 | **87.5%** (right-sized) |
| **Network** | $500 | $200 | 60% (compression) |
| **Monitoring & observability** | $300 | $150 | 50% (efficient metrics) |
| **Total** | **~$8,100/month** | **~$3,250/month** | **60% reduction** |

## Future Considerations

### Extensibility

**Additional Sandbox Types** (Phase 5+):
- Game environment simulators (for RL research)
- Financial trading simulators
- Healthcare decision environments
- Scientific experiment simulators

**Advanced Quality Filtering**:
- Self-supervised trajectory quality assessment
- Multi-objective optimization (diversity + quality)
- Domain-specific quality models

**Data Products**:
- Pre-trained reward models for specific domains
- Agent benchmarking as a service
- Trajectory-based agent evaluation suite

### Long-Term Vision

1. **Platform**: Become the de facto standard for agent trajectory data
2. **Ecosystem**: Open-source tooling builds community while proprietary data monetizes
3. **Data moat**: Accumulate largest, highest-quality trajectory dataset
4. **Exit**: Acquisition by foundation model company (OpenAI, Anthropic, Google) or standalone data platform

## Documentation Plan

### Technical Documentation

- **Architecture diagrams**: System design, data flows, component interactions
- **API documentation**: FastAPI auto-docs + detailed guides
- **Sandbox development guide**: How to add new sandbox types
- **Agent adapter guide**: How to integrate new frameworks
- **ATIF specification reference**: Internal ATIF v1.6 guide
- **Agent-native patterns**: How to compose primitives via prompts

### User Documentation

- **Getting started**: Quick start for customers
- **Data catalog**: Browseable trajectory collections
- **Quality methodology**: How we filter and score data
- **Pricing guide**: Transparent pricing model
- **Licensing terms**: Clear usage rights and restrictions

### Developer Documentation

- **Contributing guide**: For open-source components
- **Development setup**: Local development environment
- **Testing guide**: How to run and extend tests
- **Deployment guide**: Production deployment procedures
- **Security hardening**: Sandbox security checklist

## Sources & References

### External References

**Standards & Specifications**:
- [Agent Trajectory Interchange Format (ATIF) v1.6 Specification](https://raw.githubusercontent.com/laude-institute/harbor/main/docs/rfcs/0001-trajectory-format.md) — Core data format standard
- [ReAct: Synergizing Reasoning and Acting in Language Models](https://arxiv.org/abs/2210.03629) — Foundational Thought-Action-Observation pattern

**Trajectory Data Research**:
- [A Study of Thought-Action-Result Trajectories](https://www.arxiv.org/pdf/2506.18824) — Academic research on trajectory analysis
- [Scaling Data Collection for Training Software Engineering Agents](https://nebius.com/blog/posts/scaling-data-collection-for-training-swe-agents) — Production-scale collection insights
- [TrajAD: Trajectory Anomaly Detection for Trustworthy LLM Agents](https://arxiv.org/html/2602.06443v1) — Quality filtering techniques

**Market Analysis**:
- [AI Training in 2026: Anchoring Synthetic Data in Human Truth](https://invisibletech.ai/blog/ai-training-in-2026-anchoring-synthetic-data-in-human-truth) — Market timing and synthetic data trends
- [Synthetic Data Platform Market Analysis](https://www.linkedin.com/pulse/synthetic-data-platform-market-cagr-expansion-trajectory-gatlf) — Market size and growth projections
- [Do Data Valuations Make Good Data Prices?](https://arxiv.org/html/2504.05563v2) — Data valuation methodologies

**Agent Frameworks**:
- [LangChain Agent Documentation](https://docs.langchain.com/) — Primary integration target
- [AutoGen Documentation](https://microsoft.github.io/autogen/stable/) — Multi-agent orchestration
- [CrewAI Documentation](https://docs.crewai.com) — Production agent framework
- [MetaGPT GitHub](https://github.com/geekan/MetaGPT) — Software company simulation

**Infrastructure Tools**:
- [Temporal Documentation](https://docs.temporal.io/) — Workflow orchestration
- [Gymnasium Documentation](https://gymnasium.farama.org/) — Environment API standard
- [OpenEnv GitHub](https://github.com/meta-pytorch/OpenEnv) — Agentic RL framework
- [Langfuse Documentation](https://langfuse.com/docs) — Observability platform
- [Firecracker GitHub](https://github.com/firecracker-microvm/firecracker) — MicroVM isolation
- [ClickHouse Time-Series](https://clickhouse.com/docs/use-cases/time-series) — Trajectory storage

**Reward Models & RLHF**:
- [RLHF Book - Reward Models Chapter](https://rlhfbook.com/c/05-reward-models) — Reward modeling fundamentals
- [Active RLHF via Best Policy Learning from Trajectory Preference](https://arxiv.org/html/2501.18873v2) — Active learning approaches
- [RLHF Reward Modeling Recipes](https://github.com/RLHFlow/RLHF-Reward-Modeling) — Implementation patterns

**Agent-Native Architecture**:
- [Agent-Native Architecture Skill](~/.claude/plugins/cache/compound-engineering-plugin/compound-engineering/2.38.1/skills/agent-native-architecture/SKILL.md) — Core principles and patterns
- [Claude Code Architecture Patterns](https://github.com/anthropics/claude-code) — Reference implementation

### Industry Context

**Data Exhaustion Timeline**:
- Multiple sources confirm 2026-2027 as critical juncture for human-generated data scarcity
- Synthetic data positioned as primary solution, especially for complex reasoning tasks
- Trajectory data specifically valuable for next-generation reasoning models

**Competitive Landscape**:
- Observability platforms (LangSmith, Langfuse, Braintrust) focus on debugging, not training data
- No end-to-end platform connecting sandbox → trajectory → filtered data → marketplace
- First-mover advantage possible through execution and data quality

**Technology Trends**:
- ATIF v1.6 emerging as de facto standard (October 2025)
- LLM-as-judge becoming standard for trajectory quality assessment
- Multi-agent systems gaining enterprise adoption
- Docker microVM sandboxes enabling safe code execution
- Agent-native architecture emerging as new paradigm (2024-2026)

---

## Appendix: Deepening Research Sources

### Research Agents Launched

1. **Sandbox Isolation Research** - Docker vs Firecracker, deterministic reset, security hardening
2. **ATIF v1.6 Research** - Schema implementation, Pydantic patterns, framework integration
3. **Agent Framework Adapters** - LangChain, AutoGen, CrewAI integration patterns
4. **LLM-as-Judge Research** - Best practices, cost optimization, agreement rates
5. **Trajectory Anomaly Detection** - TrajAD implementation, Bradley-Terry models
6. **Kafka/ClickHouse Pipeline** - Schema design, optimization, production patterns
7. **Security Research** - Sandbox isolation, PII scanning, compliance

### Review Agents Launched

1. **Architecture Strategist** - System design, scalability concerns
2. **Security Sentinel** - Vulnerability assessment, hardening strategies
3. **Performance Oracle** - Bottleneck analysis, cost optimization
4. **Agent-Native Reviewer** - Architecture principles, anti-pattern detection
5. **Python Code Review** - Pydantic v2, async patterns, testing strategy

### Key Improvements Applied

1. **Added Orchestration Layer** - Critical missing component for workflow coordination
2. **Simplified MVP Stack** - Redis Streams instead of Kafka, Docker-only initially
3. **Agent-Native Refactoring** - Atomic primitives instead of hardcoded pipelines
4. **Performance Optimizations** - Container pooling, batch LLM, ClickHouse compression
5. **Security Hardening** - Firecracker microVMs, PII/secret scanning, mTLS
6. **Cost Reduction** - 60% infrastructure savings through optimization strategies
7. **Python Best Practices** - Pydantic v2 strict mode, async patterns, comprehensive testing

### Documentation References

All research findings have been integrated into the relevant sections above with specific implementation details, code examples, and source citations.

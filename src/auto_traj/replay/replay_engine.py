"""
Deterministic Trajectory Replay Engine.

Research insights from deepened plan:
- Replay trajectories for debugging
- Deterministic execution
- State snapshot and restore
- Step-by-step execution control
- Deviation detection

Phase 2 capabilities:
- Stub replay engine
- Trajectory replay orchestration
- Step execution hooks
- State management
- Deviation tracking
"""

import asyncio
from typing import Any, Dict, List, Optional, Callable, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from contextlib import contextmanager


class ReplayMode(str, Enum):
    """Replay execution modes."""
    FULL = "full"  # Execute all steps automatically
    STEP = "step"  # Pause at each step
    BREAKPOINT = "breakpoint"  # Pause at breakpoints
    INTERACTIVE = "interactive"  # User controls execution


class ReplayStatus(str, Enum):
    """Replay status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    DEVIATED = "deviated"


@dataclass
class ReplaySnapshot:
    """Snapshot of replay state."""
    step_number: int
    timestamp: datetime
    state: Dict[str, Any]
    memory: Dict[str, Any] = field(default_factory=dict)
    call_stack: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class ReplayDeviation:
    """Deviation from original trajectory."""
    step_number: int
    expected: Any
    actual: Any
    deviation_type: str
    timestamp: datetime


@dataclass
class ReplayBreakpoint:
    """Breakpoint for step-based debugging."""
    step_number: int
    condition: Optional[Callable[[ReplaySnapshot], bool]] = None
    action: Optional[Callable] = None


@dataclass
class ReplayConfig:
    """Replay configuration."""
    mode: ReplayMode = ReplayMode.FULL
    stop_on_deviation: bool = True
    capture_snapshots: bool = True
    max_steps: Optional[int] = None
    timeout_seconds: int = 300
    compare_observations: bool = True
    compare_tool_results: bool = True


class ReplayEngine:
    """
    Deterministic trajectory replay engine.

    Phase 2: Stub implementation
    Phase 3+: Real replay execution with environment isolation
    """

    def __init__(self, config: Optional[ReplayConfig] = None):
        self._config = config or ReplayConfig()
        self._status = ReplayStatus.PENDING
        self._current_step = 0
        self._snapshots: List[ReplaySnapshot] = []
        self._deviations: List[ReplayDeviation] = []
        self._breakpoints: List[ReplayBreakpoint] = []

    async def replay(
        self,
        trajectory: Dict[str, Any],
        step_executor: Optional[Callable] = None,
    ) -> Tuple[ReplayStatus, List[ReplayDeviation]]:
        """
        Replay trajectory.

        Args:
            trajectory: Trajectory data to replay
            step_executor: Optional custom step executor

        Returns:
            Tuple of (final_status, deviations)
        """
        self._status = ReplayStatus.IN_PROGRESS
        self._current_step = 0
        self._deviations.clear()
        self._snapshots.clear()

        steps = trajectory.get("steps", [])

        for step_data in steps:
            if self._config.max_steps and self._current_step >= self._config.max_steps:
                break

            # Check for breakpoints
            if self._should_pause_at_step(self._current_step):
                self._status = ReplayStatus.PAUSED
                # In real implementation, would wait for resume
                await asyncio.sleep(0.01)
                self._status = ReplayStatus.IN_PROGRESS

            # Execute step
            try:
                deviation = await self._execute_step(step_data, step_executor)
                if deviation:
                    self._deviations.append(deviation)
                    if self._config.stop_on_deviation:
                        self._status = ReplayStatus.DEVIATED
                        break

                # Capture snapshot
                if self._config.capture_snapshots:
                    snapshot = self._capture_snapshot(self._current_step)
                    self._snapshots.append(snapshot)

            except Exception as e:
                self._status = ReplayStatus.FAILED
                raise

            self._current_step += 1

        if self._status == ReplayStatus.IN_PROGRESS:
            self._status = ReplayStatus.COMPLETED

        return self._status, self._deviations

    async def _execute_step(
        self,
        step_data: Dict[str, Any],
        step_executor: Optional[Callable],
    ) -> Optional[ReplayDeviation]:
        """
        Execute single step.

        Args:
            step_data: Step data from trajectory
            step_executor: Custom executor

        Returns:
            Deviation if detected, None otherwise
        """
        # Phase 2: Stub - simulate step execution
        await asyncio.sleep(0.001)

        # In real implementation, would:
        # 1. Execute the action
        # 2. Compare result with expected observation
        # 3. Return deviation if mismatch

        return None

    def _should_pause_at_step(self, step_number: int) -> bool:
        """Check if should pause at this step."""
        for bp in self._breakpoints:
            if bp.step_number == step_number:
                if bp.condition is None or bp.condition(self._get_current_snapshot()):
                    if bp.action:
                        bp.action()
                    return True
        return False

    def _capture_snapshot(self, step_number: int) -> ReplaySnapshot:
        """Capture current state snapshot."""
        return ReplaySnapshot(
            step_number=step_number,
            timestamp=datetime.utcnow(),
            state={},
        )

    def _get_current_snapshot(self) -> ReplaySnapshot:
        """Get current snapshot."""
        if self._snapshots:
            return self._snapshots[-1]
        return ReplaySnapshot(
            step_number=self._current_step,
            timestamp=datetime.utcnow(),
            state={},
        )

    def add_breakpoint(
        self,
        step_number: int,
        condition: Optional[Callable[[ReplaySnapshot], bool]] = None,
        action: Optional[Callable] = None,
    ) -> None:
        """Add breakpoint."""
        self._breakpoints.append(ReplayBreakpoint(
            step_number=step_number,
            condition=condition,
            action=action,
        ))

    def clear_breakpoints(self) -> None:
        """Clear all breakpoints."""
        self._breakpoints.clear()

    def pause(self) -> None:
        """Pause replay."""
        if self._status == ReplayStatus.IN_PROGRESS:
            self._status = ReplayStatus.PAUSED

    def resume(self) -> None:
        """Resume paused replay."""
        if self._status == ReplayStatus.PAUSED:
            self._status = ReplayStatus.IN_PROGRESS

    def stop(self) -> None:
        """Stop replay."""
        self._status = ReplayStatus.COMPLETED

    @property
    def status(self) -> ReplayStatus:
        """Get current replay status."""
        return self._status

    @property
    def current_step(self) -> int:
        """Get current step number."""
        return self._current_step

    @property
    def snapshots(self) -> List[ReplaySnapshot]:
        """Get captured snapshots."""
        return self._snapshots.copy()

    @property
    def deviations(self) -> List[ReplayDeviation]:
        """Get detected deviations."""
        return self._deviations.copy()


class ReplayOrchestrator:
    """Orchestrate replay with environment setup."""

    def __init__(self):
        self._engines: Dict[str, ReplayEngine] = {}

    async def replay_trajectory(
        self,
        trajectory: Dict[str, Any],
        config: Optional[ReplayConfig] = None,
    ) -> Tuple[str, ReplayStatus, List[ReplayDeviation]]:
        """
        Replay a trajectory.

        Args:
            trajectory: Trajectory data
            config: Replay configuration

        Returns:
            Tuple of (replay_id, status, deviations)
        """
        import uuid

        replay_id = str(uuid.uuid4())
        engine = ReplayEngine(config)

        self._engines[replay_id] = engine

        status, deviations = await engine.replay(trajectory)

        return replay_id, status, deviations

    def get_engine(self, replay_id: str) -> Optional[ReplayEngine]:
        """Get replay engine by ID."""
        return self._engines.get(replay_id)

    def list_replays(self) -> List[str]:
        """List all replay IDs."""
        return list(self._engines.keys())


class DeviationAnalyzer:
    """Analyze replay deviations."""

    @staticmethod
    def analyze_deviation(deviation: ReplayDeviation) -> str:
        """
        Analyze deviation and provide diagnosis.

        Args:
            deviation: Deviation to analyze

        Returns:
            Diagnosis message
        """
        if deviation.deviation_type == "observation_mismatch":
            return f"Observation mismatch at step {deviation.step_number}: expected {deviation.expected}, got {deviation.actual}"
        elif deviation.deviation_type == "timeout":
            return f"Timeout at step {deviation.step_number}"
        elif deviation.deviation_type == "execution_error":
            return f"Execution error at step {deviation.step_number}: {deviation.actual}"
        else:
            return f"Unknown deviation at step {deviation.step_number}"

    @staticmethod
    def suggest_fix(deviation: ReplayDeviation) -> List[str]:
        """
        Suggest fixes for deviation.

        Args:
            deviation: Deviation to analyze

        Returns:
            List of suggested fixes
        """
        suggestions = []

        if deviation.deviation_type == "observation_mismatch":
            suggestions.append("Check if external dependencies changed")
            suggestions.append("Verify environment configuration matches original")
            suggestions.append("Consider updating expected observations")
        elif deviation.deviation_type == "timeout":
            suggestions.append("Increase timeout for this operation")
            suggestions.append("Check network connectivity")
        elif deviation.deviation_type == "execution_error":
            suggestions.append("Review error logs for root cause")
            suggestions.append("Verify required resources are available")

        return suggestions


# Convenience functions

async def replay_trajectory_simple(
    trajectory: Dict[str, Any],
) -> Tuple[ReplayStatus, List[ReplayDeviation]]:
    """
    Simple replay with default configuration.

    Args:
        trajectory: Trajectory data

    Returns:
        Tuple of (status, deviations)
    """
    engine = ReplayEngine()
    return await engine.replay(trajectory)


def create_step_breakpoint(step_number: int) -> ReplayBreakpoint:
    """Create a simple breakpoint at a step."""
    return ReplayBreakpoint(step_number=step_number)

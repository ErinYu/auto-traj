"""Tests for replay engine."""

import pytest
import asyncio

from auto_traj.replay.replay_engine import (
    ReplayMode,
    ReplayStatus,
    ReplaySnapshot,
    ReplayDeviation,
    ReplayBreakpoint,
    ReplayConfig,
    ReplayEngine,
    ReplayOrchestrator,
    DeviationAnalyzer,
    replay_trajectory_simple,
    create_step_breakpoint,
)


class TestReplaySnapshot:
    """Test replay snapshot."""

    def test_create_snapshot(self):
        """Test creating snapshot."""
        snapshot = ReplaySnapshot(
            step_number=5,
            timestamp=None,
            state={"key": "value"},
        )

        assert snapshot.step_number == 5
        assert snapshot.state == {"key": "value"}
        assert snapshot.memory == {}

    def test_snapshot_with_memory(self):
        """Test snapshot with memory state."""
        snapshot = ReplaySnapshot(
            step_number=1,
            timestamp=None,
            state={},
            memory={"var": 42},
        )

        assert snapshot.memory["var"] == 42


class TestReplayDeviation:
    """Test replay deviation."""

    def test_create_deviation(self):
        """Test creating deviation."""
        deviation = ReplayDeviation(
            step_number=10,
            expected="result",
            actual="different",
            deviation_type="mismatch",
            timestamp=None,
        )

        assert deviation.step_number == 10
        assert deviation.expected == "result"
        assert deviation.actual == "different"


class TestReplayBreakpoint:
    """Test replay breakpoint."""

    def test_create_breakpoint(self):
        """Test creating breakpoint."""
        bp = ReplayBreakpoint(step_number=5)

        assert bp.step_number == 5
        assert bp.condition is None
        assert bp.action is None

    def test_breakpoint_with_condition(self):
        """Test breakpoint with condition."""
        condition = lambda snap: snap.step_number > 3
        bp = ReplayBreakpoint(step_number=5, condition=condition)

        assert bp.condition is not None

    def test_breakpoint_with_action(self):
        """Test breakpoint with action."""
        action = lambda: print("Breakpoint hit")
        bp = ReplayBreakpoint(step_number=5, action=action)

        assert bp.action is not None


class TestReplayConfig:
    """Test replay configuration."""

    def test_default_config(self):
        """Test default configuration."""
        config = ReplayConfig()

        assert config.mode == ReplayMode.FULL
        assert config.stop_on_deviation is True
        assert config.capture_snapshots is True

    def test_custom_config(self):
        """Test custom configuration."""
        config = ReplayConfig(
            mode=ReplayMode.STEP,
            stop_on_deviation=False,
            max_steps=10,
        )

        assert config.mode == ReplayMode.STEP
        assert config.stop_on_deviation is False
        assert config.max_steps == 10


@pytest.mark.asyncio
class TestReplayEngine:
    """Test replay engine."""

    async def test_initialization(self):
        """Test engine initialization."""
        engine = ReplayEngine()

        assert engine.status == ReplayStatus.PENDING
        assert engine.current_step == 0

    async def test_replay_empty_trajectory(self):
        """Test replaying empty trajectory."""
        engine = ReplayEngine()
        trajectory = {"steps": []}

        status, deviations = await engine.replay(trajectory)

        assert status == ReplayStatus.COMPLETED
        assert len(deviations) == 0

    async def test_replay_with_steps(self):
        """Test replaying trajectory with steps."""
        engine = ReplayEngine()
        trajectory = {
            "steps": [
                {"step_id": 1, "action": "test1"},
                {"step_id": 2, "action": "test2"},
            ]
        }

        status, deviations = await engine.replay(trajectory)

        assert status == ReplayStatus.COMPLETED
        assert engine.current_step == 2

    async def test_replay_with_max_steps(self):
        """Test replaying with max steps limit."""
        config = ReplayConfig(max_steps=2)
        engine = ReplayEngine(config)
        trajectory = {
            "steps": [
                {"step_id": 1},
                {"step_id": 2},
                {"step_id": 3},
            ]
        }

        status, deviations = await engine.replay(trajectory)

        assert status == ReplayStatus.COMPLETED
        assert engine.current_step == 2

    async def test_add_breakpoint(self):
        """Test adding breakpoint."""
        engine = ReplayEngine()

        engine.add_breakpoint(step_number=5)

        assert len(engine._breakpoints) == 1
        assert engine._breakpoints[0].step_number == 5

    async def test_clear_breakpoints(self):
        """Test clearing breakpoints."""
        engine = ReplayEngine()
        engine.add_breakpoint(step_number=5)
        engine.add_breakpoint(step_number=10)

        engine.clear_breakpoints()

        assert len(engine._breakpoints) == 0

    async def test_pause_resume(self):
        """Test pausing and resuming."""
        engine = ReplayEngine()

        engine.pause()
        assert engine.status != ReplayStatus.IN_PROGRESS

        engine.resume()
        # Status depends on current state

    async def test_snapshots_captured(self):
        """Test snapshots are captured."""
        config = ReplayConfig(capture_snapshots=True)
        engine = ReplayEngine(config)
        trajectory = {
            "steps": [
                {"step_id": 1},
                {"step_id": 2},
            ]
        }

        await engine.replay(trajectory)

        assert len(engine.snapshots) == 2

    async def test_snapshots_not_captured_when_disabled(self):
        """Test snapshots not captured when disabled."""
        config = ReplayConfig(capture_snapshots=False)
        engine = ReplayEngine(config)
        trajectory = {
            "steps": [
                {"step_id": 1},
            ]
        }

        await engine.replay(trajectory)

        assert len(engine.snapshots) == 0


@pytest.mark.asyncio
class TestReplayOrchestrator:
    """Test replay orchestrator."""

    async def test_replay_trajectory(self):
        """Test replaying trajectory through orchestrator."""
        orchestrator = ReplayOrchestrator()
        trajectory = {
            "steps": [
                {"step_id": 1},
            ]
        }

        replay_id, status, deviations = await orchestrator.replay_trajectory(trajectory)

        assert replay_id in orchestrator.list_replays()
        assert status == ReplayStatus.COMPLETED

    async def test_get_engine(self):
        """Test getting engine by ID."""
        orchestrator = ReplayOrchestrator()
        trajectory = {"steps": []}

        replay_id, _, _ = await orchestrator.replay_trajectory(trajectory)

        engine = orchestrator.get_engine(replay_id)

        assert engine is not None
        assert isinstance(engine, ReplayEngine)

    async def test_get_nonexistent_engine(self):
        """Test getting nonexistent engine returns None."""
        orchestrator = ReplayOrchestrator()

        engine = orchestrator.get_engine("nonexistent")

        assert engine is None

    async def test_list_replays(self):
        """Test listing replays."""
        orchestrator = ReplayOrchestrator()
        trajectory = {"steps": []}

        await orchestrator.replay_trajectory(trajectory)
        await orchestrator.replay_trajectory(trajectory)

        replays = orchestrator.list_replays()

        assert len(replays) == 2


class TestDeviationAnalyzer:
    """Test deviation analyzer."""

    def test_analyze_observation_mismatch(self):
        """Test analyzing observation mismatch."""
        deviation = ReplayDeviation(
            step_number=5,
            expected="expected_value",
            actual="actual_value",
            deviation_type="observation_mismatch",
            timestamp=None,
        )

        diagnosis = DeviationAnalyzer.analyze_deviation(deviation)

        assert "Observation mismatch" in diagnosis
        assert "expected_value" in diagnosis
        assert "actual_value" in diagnosis

    def test_analyze_timeout(self):
        """Test analyzing timeout."""
        deviation = ReplayDeviation(
            step_number=10,
            expected=None,
            actual=None,
            deviation_type="timeout",
            timestamp=None,
        )

        diagnosis = DeviationAnalyzer.analyze_deviation(deviation)

        assert "Timeout" in diagnosis
        assert "step 10" in diagnosis

    def test_suggest_fixes_for_observation_mismatch(self):
        """Test suggesting fixes for observation mismatch."""
        deviation = ReplayDeviation(
            step_number=1,
            expected="x",
            actual="y",
            deviation_type="observation_mismatch",
            timestamp=None,
        )

        suggestions = DeviationAnalyzer.suggest_fix(deviation)

        assert len(suggestions) > 0
        assert any("dependencies" in s.lower() for s in suggestions)

    def test_suggest_fixes_for_timeout(self):
        """Test suggesting fixes for timeout."""
        deviation = ReplayDeviation(
            step_number=1,
            expected=None,
            actual=None,
            deviation_type="timeout",
            timestamp=None,
        )

        suggestions = DeviationAnalyzer.suggest_fix(deviation)

        assert len(suggestions) > 0
        assert any("timeout" in s.lower() for s in suggestions)


@pytest.mark.asyncio
@pytest.mark.asyncio
class TestConvenienceFunctions:
    """Test convenience functions."""

    async def test_replay_trajectory_simple(self):
        """Test simple replay function."""
        trajectory = {"steps": []}

        status, deviations = await replay_trajectory_simple(trajectory)

        assert status == ReplayStatus.COMPLETED

    def test_create_step_breakpoint(self):
        """Test creating step breakpoint."""
        bp = create_step_breakpoint(5)

        assert bp.step_number == 5
        assert bp.condition is None
        assert bp.action is None

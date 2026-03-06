"""
OpenTelemetry Integration for tracing and metrics.

Research insights from deepened plan:
- OpenTelemetry for observability
- Distributed tracing for trajectory execution
- Metrics for performance monitoring
- Export to backends (Jaeger, Prometheus, OTLP)

Phase 2 capabilities:
- Stub OpenTelemetry SDK
- Span creation for trajectory steps
- Metric recording
- Simple trace export
"""

import asyncio
from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from contextlib import contextmanager


class SpanKind(str, Enum):
    """Span kinds."""
    INTERNAL = "internal"
    SERVER = "server"
    CLIENT = "client"
    PRODUCER = "producer"
    CONSUMER = "consumer"


class StatusCode(str, Enum):
    """Span status codes."""
    OK = "ok"
    ERROR = "error"
    UNSET = "unset"


@dataclass
class Span:
    """OpenTelemetry span."""
    name: str
    span_id: str
    trace_id: str
    parent_span_id: Optional[str] = None
    kind: SpanKind = SpanKind.INTERNAL
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    status: StatusCode = StatusCode.UNSET
    attributes: Dict[str, Any] = field(default_factory=dict)
    events: List[Dict[str, Any]] = field(default_factory=list)

    def set_attribute(self, key: str, value: Any) -> None:
        """Set span attribute."""
        self.attributes[key] = value

    def add_event(self, name: str, attributes: Optional[Dict[str, Any]] = None) -> None:
        """Add event to span."""
        event = {
            "name": name,
            "timestamp": datetime.utcnow(),
            "attributes": attributes or {},
        }
        self.events.append(event)

    def set_status(self, status: StatusCode, description: Optional[str] = None) -> None:
        """Set span status."""
        self.status = status


@dataclass
class Metric:
    """OpenTelemetry metric."""
    name: str
    value: float
    attributes: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class TelemetryConfig:
    """OpenTelemetry configuration."""
    service_name: str = "auto-traj"
    service_version: str = "0.1.0"
    environment: str = "development"
    # Tracing
    trace_exporter: str = "console"  # console, jaeger, otlp
    jaeger_endpoint: Optional[str] = None
    otlp_endpoint: Optional[str] = None
    # Metrics
    metric_exporter: str = "console"  # console, prometheus, otlp
    prometheus_port: int = 9464


class Tracer:
    """
    OpenTelemetry tracer.

    Phase 2: Stub implementation
    Phase 3+: Real opentelemetry-api library integration
    """

    def __init__(self, name: str, config: TelemetryConfig):
        self._name = name
        self._config = config
        self._spans: List[Span] = []
        self._current_span: Optional[Span] = None

    def start_span(
        self,
        name: str,
        kind: SpanKind = SpanKind.INTERNAL,
        attributes: Optional[Dict[str, Any]] = None,
    ) -> Span:
        """
        Start a new span.

        Args:
            name: Span name
            kind: Span kind
            attributes: Initial attributes

        Returns:
            Started span
        """
        import uuid

        span = Span(
            name=name,
            span_id=str(uuid.uuid4()),
            trace_id=str(uuid.uuid4()),
            parent_span_id=self._current_span.span_id if self._current_span else None,
            kind=kind,
            start_time=datetime.utcnow(),
            attributes=attributes or {},
        )

        self._spans.append(span)
        self._current_span = span
        return span

    def end_span(self, span: Span) -> None:
        """
        End a span.

        Args:
            span: Span to end
        """
        span.end_time = datetime.utcnow()
        if self._current_span == span:
            self._current_span = None

    @contextmanager
    def span(
        self,
        name: str,
        kind: SpanKind = SpanKind.INTERNAL,
        attributes: Optional[Dict[str, Any]] = None,
    ):
        """
        Context manager for automatic span lifecycle.

        Args:
            name: Span name
            kind: Span kind
            attributes: Initial attributes

        Yields:
            Started span
        """
        s = self.start_span(name, kind, attributes)
        try:
            yield s
        except Exception as e:
            s.set_status(StatusCode.ERROR, str(e))
            raise
        finally:
            self.end_span(s)

    def get_spans(self) -> List[Span]:
        """Get all recorded spans."""
        return self._spans.copy()

    def clear_spans(self) -> None:
        """Clear recorded spans."""
        self._spans.clear()


class Meter:
    """
    OpenTelemetry meter.

    Phase 2: Stub implementation
    Phase 3+: Real opentelemetry-api library integration
    """

    def __init__(self, name: str, config: TelemetryConfig):
        self._name = name
        self._config = config
        self._metrics: List[Metric] = []

    def record_counter(
        self,
        name: str,
        value: float,
        attributes: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Record counter metric.

        Args:
            name: Metric name
            value: Metric value
            attributes: Metric attributes
        """
        metric = Metric(
            name=name,
            value=value,
            attributes=attributes or {},
        )
        self._metrics.append(metric)

    def record_gauge(
        self,
        name: str,
        value: float,
        attributes: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Record gauge metric.

        Args:
            name: Metric name
            value: Metric value
            attributes: Metric attributes
        """
        metric = Metric(
            name=name,
            value=value,
            attributes=attributes or {},
        )
        self._metrics.append(metric)

    def record_histogram(
        self,
        name: str,
        value: float,
        attributes: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Record histogram metric.

        Args:
            name: Metric name
            value: Metric value
            attributes: Metric attributes
        """
        metric = Metric(
            name=name,
            value=value,
            attributes=attributes or {},
        )
        self._metrics.append(metric)

    def get_metrics(self) -> List[Metric]:
        """Get all recorded metrics."""
        return self._metrics.copy()

    def clear_metrics(self) -> None:
        """Clear recorded metrics."""
        self._metrics.clear()


class OpenTelemetry:
    """
    OpenTelemetry integration for auto-traj.

    Provides singleton access to tracer and meter.
    """

    _instance: Optional["OpenTelemetry"] = None
    _tracer: Optional[Tracer] = None
    _meter: Optional[Meter] = None

    def __new__(cls) -> "OpenTelemetry":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, "_initialized"):
            self._config = TelemetryConfig()
            self._initialized = True
            self._is_started = False

    async def start(self, config: Optional[TelemetryConfig] = None) -> None:
        """
        Start OpenTelemetry.

        Args:
            config: Optional configuration
        """
        if config:
            self._config = config

        self._tracer = Tracer("auto-traj", self._config)
        self._meter = Meter("auto-traj", self._config)
        self._is_started = True

    async def shutdown(self) -> None:
        """Shutdown OpenTelemetry."""
        self._is_started = False
        self._tracer = None
        self._meter = None

    def reset(self) -> None:
        """Reset singleton state (for testing)."""
        self._tracer = None
        self._meter = None
        self._initialized = False
        self._is_started = False

    @property
    def tracer(self) -> Tracer:
        """Get tracer."""
        if self._tracer is None:
            raise RuntimeError("OpenTelemetry not started. Call start() first.")
        return self._tracer

    @property
    def meter(self) -> Meter:
        """Get meter."""
        if self._meter is None:
            raise RuntimeError("OpenTelemetry not started. Call start() first.")
        return self._meter


class TrajectoryTracer:
    """Helper for tracing trajectory execution."""

    def __init__(self, otel: OpenTelemetry):
        self._otel = otel

    @contextmanager
    def trace_trajectory(self, trajectory_id: str, agent_id: str, task_description: str):
        """Trace trajectory execution."""
        with self._otel.tracer.span(
            name="trajectory.execute",
            kind=SpanKind.INTERNAL,
            attributes={
                "trajectory.id": trajectory_id,
                "agent.id": agent_id,
                "task.description": task_description,
            },
        ) as span:
            yield span

    @contextmanager
    def trace_step(self, trajectory_id: str, step_id: int, action_type: str):
        """Trace trajectory step."""
        with self._otel.tracer.span(
            name=f"step.{action_type}",
            kind=SpanKind.INTERNAL,
            attributes={
                "trajectory.id": trajectory_id,
                "step.id": str(step_id),
                "action.type": action_type,
            },
        ) as span:
            yield span

    @contextmanager
    def trace_tool_call(self, trajectory_id: str, step_id: int, tool_name: str):
        """Trace tool call."""
        with self._otel.tracer.span(
            name=f"tool.{tool_name}",
            kind=SpanKind.CLIENT,
            attributes={
                "trajectory.id": trajectory_id,
                "step.id": str(step_id),
                "tool.name": tool_name,
            },
        ) as span:
            yield span


class TrajectoryMetrics:
    """Helper for recording trajectory metrics."""

    def __init__(self, otel: OpenTelemetry):
        self._otel = otel

    def record_trajectory_started(self, trajectory_id: str, agent_id: str) -> None:
        """Record trajectory started metric."""
        self._otel.meter.record_counter(
            name="trajectory.started",
            value=1.0,
            attributes={
                "agent.id": agent_id,
            },
        )

    def record_trajectory_completed(
        self,
        trajectory_id: str,
        agent_id: str,
        duration_ms: float,
        status: str,
    ) -> None:
        """Record trajectory completed metric."""
        self._otel.meter.record_counter(
            name="trajectory.completed",
            value=1.0,
            attributes={
                "agent.id": agent_id,
                "status": status,
            },
        )
        self._otel.meter.record_histogram(
            name="trajectory.duration_ms",
            value=duration_ms,
            attributes={
                "agent.id": agent_id,
            },
        )

    def record_step_completed(
        self,
        trajectory_id: str,
        step_id: int,
        duration_ms: float,
        status: str,
    ) -> None:
        """Record step completed metric."""
        self._otel.meter.record_histogram(
            name="step.duration_ms",
            value=duration_ms,
            attributes={
                "status": status,
            },
        )


# Convenience functions

async def init_telemetry(config: Optional[TelemetryConfig] = None) -> OpenTelemetry:
    """Initialize OpenTelemetry."""
    otel = OpenTelemetry()
    await otel.start(config)
    return otel


def get_tracer() -> Tracer:
    """Get global tracer."""
    otel = OpenTelemetry()
    return otel.tracer


def get_meter() -> Meter:
    """Get global meter."""
    otel = OpenTelemetry()
    return otel.meter

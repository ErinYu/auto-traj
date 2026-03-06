"""Tests for OpenTelemetry integration."""

import pytest
import asyncio

from auto_traj.observability.opentelemetry import (
    SpanKind,
    StatusCode,
    Span,
    Metric,
    TelemetryConfig,
    Tracer,
    Meter,
    OpenTelemetry,
    TrajectoryTracer,
    TrajectoryMetrics,
    init_telemetry,
    get_tracer,
    get_meter,
)


class TestSpan:
    """Test span."""

    def test_create_span(self):
        """Test creating span."""
        span = Span(
            name="test-span",
            span_id="span-123",
            trace_id="trace-456",
        )

        assert span.name == "test-span"
        assert span.span_id == "span-123"
        assert span.trace_id == "trace-456"
        assert span.status == StatusCode.UNSET

    def test_set_attribute(self):
        """Test setting span attribute."""
        span = Span(
            name="test",
            span_id="1",
            trace_id="2",
        )

        span.set_attribute("key", "value")
        span.set_attribute("number", 42)

        assert span.attributes["key"] == "value"
        assert span.attributes["number"] == 42

    def test_add_event(self):
        """Test adding event to span."""
        span = Span(
            name="test",
            span_id="1",
            trace_id="2",
        )

        span.add_event("log", {"message": "test log"})

        assert len(span.events) == 1
        assert span.events[0]["name"] == "log"
        assert span.events[0]["attributes"]["message"] == "test log"

    def test_set_status(self):
        """Test setting span status."""
        span = Span(
            name="test",
            span_id="1",
            trace_id="2",
        )

        span.set_status(StatusCode.OK)
        assert span.status == StatusCode.OK

        span.set_status(StatusCode.ERROR, "Something went wrong")
        assert span.status == StatusCode.ERROR


class TestMetric:
    """Test metric."""

    def test_create_metric(self):
        """Test creating metric."""
        metric = Metric(
            name="test.metric",
            value=42.0,
        )

        assert metric.name == "test.metric"
        assert metric.value == 42.0
        assert metric.attributes == {}

    def test_metric_with_attributes(self):
        """Test metric with attributes."""
        metric = Metric(
            name="test.metric",
            value=1.0,
            attributes={"agent": "test-agent"},
        )

        assert metric.attributes["agent"] == "test-agent"


class TestTelemetryConfig:
    """Test telemetry configuration."""

    def test_default_config(self):
        """Test default configuration."""
        config = TelemetryConfig()

        assert config.service_name == "auto-traj"
        assert config.environment == "development"
        assert config.trace_exporter == "console"

    def test_custom_config(self):
        """Test custom configuration."""
        config = TelemetryConfig(
            service_name="my-service",
            environment="production",
            trace_exporter="jaeger",
            jaeger_endpoint="http://localhost:14268",
        )

        assert config.service_name == "my-service"
        assert config.environment == "production"
        assert config.trace_exporter == "jaeger"


@pytest.mark.asyncio
class TestTracer:
    """Test tracer."""

    async def test_initialization(self):
        """Test tracer initialization."""
        config = TelemetryConfig()
        tracer = Tracer("test-tracer", config)

        assert tracer._name == "test-tracer"
        assert len(tracer.get_spans()) == 0

    async def test_start_span(self):
        """Test starting a span."""
        config = TelemetryConfig()
        tracer = Tracer("test-tracer", config)

        span = tracer.start_span("test-span")

        assert span.name == "test-span"
        assert span.start_time is not None
        assert len(tracer.get_spans()) == 1

    async def test_end_span(self):
        """Test ending a span."""
        config = TelemetryConfig()
        tracer = Tracer("test-tracer", config)

        span = tracer.start_span("test-span")
        tracer.end_span(span)

        assert span.end_time is not None

    async def test_span_parent_child(self):
        """Test parent-child span relationship."""
        config = TelemetryConfig()
        tracer = Tracer("test-tracer", config)

        parent = tracer.start_span("parent")
        child = tracer.start_span("child")

        assert child.parent_span_id == parent.span_id

    async def test_span_context_manager(self):
        """Test span context manager."""
        config = TelemetryConfig()
        tracer = Tracer("test-tracer", config)

        with tracer.span("test-span") as span:
            assert span.start_time is not None

        assert span.end_time is not None

    async def test_span_context_manager_with_exception(self):
        """Test span context manager records exception."""
        config = TelemetryConfig()
        tracer = Tracer("test-tracer", config)

        with pytest.raises(ValueError):
            with tracer.span("test-span") as span:
                raise ValueError("Test error")

        assert span.status == StatusCode.ERROR

    async def test_clear_spans(self):
        """Test clearing spans."""
        config = TelemetryConfig()
        tracer = Tracer("test-tracer", config)

        tracer.start_span("span-1")
        tracer.start_span("span-2")

        assert len(tracer.get_spans()) == 2

        tracer.clear_spans()

        assert len(tracer.get_spans()) == 0


@pytest.mark.asyncio
class TestMeter:
    """Test meter."""

    async def test_initialization(self):
        """Test meter initialization."""
        config = TelemetryConfig()
        meter = Meter("test-meter", config)

        assert meter._name == "test-meter"
        assert len(meter.get_metrics()) == 0

    async def test_record_counter(self):
        """Test recording counter metric."""
        config = TelemetryConfig()
        meter = Meter("test-meter", config)

        meter.record_counter("test.counter", 1.0)

        metrics = meter.get_metrics()
        assert len(metrics) == 1
        assert metrics[0].name == "test.counter"
        assert metrics[0].value == 1.0

    async def test_record_gauge(self):
        """Test recording gauge metric."""
        config = TelemetryConfig()
        meter = Meter("test-meter", config)

        meter.record_gauge("test.gauge", 42.5)

        metrics = meter.get_metrics()
        assert len(metrics) == 1
        assert metrics[0].name == "test.gauge"

    async def test_record_histogram(self):
        """Test recording histogram metric."""
        config = TelemetryConfig()
        meter = Meter("test-meter", config)

        meter.record_histogram("test.histogram", 100.0)

        metrics = meter.get_metrics()
        assert len(metrics) == 1
        assert metrics[0].name == "test.histogram"

    async def test_record_with_attributes(self):
        """Test recording metric with attributes."""
        config = TelemetryConfig()
        meter = Meter("test-meter", config)

        meter.record_counter("test.counter", 1.0, attributes={"agent": "test"})

        metrics = meter.get_metrics()
        assert metrics[0].attributes["agent"] == "test"

    async def test_clear_metrics(self):
        """Test clearing metrics."""
        config = TelemetryConfig()
        meter = Meter("test-meter", config)

        meter.record_counter("test1", 1.0)
        meter.record_counter("test2", 1.0)

        assert len(meter.get_metrics()) == 2

        meter.clear_metrics()

        assert len(meter.get_metrics()) == 0


@pytest.mark.asyncio
class TestOpenTelemetry:
    """Test OpenTelemetry singleton."""

    async def test_singleton(self):
        """Test singleton pattern."""
        otel1 = OpenTelemetry()
        otel2 = OpenTelemetry()

        assert otel1 is otel2

    async def test_start(self):
        """Test starting OpenTelemetry."""
        otel = OpenTelemetry()
        await otel.start()

        assert otel._is_started is True
        assert otel._tracer is not None
        assert otel._meter is not None

    async def test_start_with_config(self):
        """Test starting with custom config."""
        otel = OpenTelemetry()
        config = TelemetryConfig(service_name="custom")
        await otel.start(config)

        assert otel._config.service_name == "custom"

    async def test_shutdown(self):
        """Test shutting down OpenTelemetry."""
        otel = OpenTelemetry()
        await otel.start()
        await otel.shutdown()

        assert otel._is_started is False
        assert otel._tracer is None

    async def test_tracer_property(self):
        """Test getting tracer property."""
        otel = OpenTelemetry()
        await otel.start()

        tracer = otel.tracer

        assert tracer is not None
        assert isinstance(tracer, Tracer)

    async def test_tracer_without_start_raises_error(self):
        """Test getting tracer without start raises error."""
        otel = OpenTelemetry()
        otel.reset()  # Ensure clean state

        with pytest.raises(RuntimeError, match="not started"):
            _ = otel.tracer

    async def test_meter_property(self):
        """Test getting meter property."""
        otel = OpenTelemetry()
        await otel.start()

        meter = otel.meter

        assert meter is not None
        assert isinstance(meter, Meter)


@pytest.mark.asyncio
class TestTrajectoryTracer:
    """Test trajectory tracer."""

    async def test_trace_trajectory(self):
        """Test tracing trajectory execution."""
        otel = OpenTelemetry()
        await otel.start()

        tracer = TrajectoryTracer(otel)

        with tracer.trace_trajectory("traj-1", "agent-1", "Test task") as span:
            assert span.attributes["trajectory.id"] == "traj-1"
            assert span.attributes["agent.id"] == "agent-1"

        await otel.shutdown()

    async def test_trace_step(self):
        """Test tracing trajectory step."""
        otel = OpenTelemetry()
        await otel.start()

        tracer = TrajectoryTracer(otel)

        with tracer.trace_step("traj-1", 5, "tool_use") as span:
            assert span.attributes["step.id"] == "5"
            assert span.attributes["action.type"] == "tool_use"

        await otel.shutdown()

    async def test_trace_tool_call(self):
        """Test tracing tool call."""
        otel = OpenTelemetry()
        await otel.start()

        tracer = TrajectoryTracer(otel)

        with tracer.trace_tool_call("traj-1", 5, "search") as span:
            assert span.attributes["tool.name"] == "search"
            assert span.kind == SpanKind.CLIENT

        await otel.shutdown()


@pytest.mark.asyncio
class TestTrajectoryMetrics:
    """Test trajectory metrics."""

    async def test_record_trajectory_started(self):
        """Test recording trajectory started."""
        otel = OpenTelemetry()
        await otel.start()

        metrics = TrajectoryMetrics(otel)

        metrics.record_trajectory_started("traj-1", "agent-1")

        recorded = otel.meter.get_metrics()
        assert len(recorded) == 1
        assert recorded[0].name == "trajectory.started"

        await otel.shutdown()

    async def test_record_trajectory_completed(self):
        """Test recording trajectory completed."""
        otel = OpenTelemetry()
        await otel.start()

        metrics = TrajectoryMetrics(otel)

        metrics.record_trajectory_completed("traj-1", "agent-1", 5000.0, "completed")

        recorded = otel.meter.get_metrics()
        assert len(recorded) == 2
        assert any(m.name == "trajectory.completed" for m in recorded)
        assert any(m.name == "trajectory.duration_ms" for m in recorded)

        await otel.shutdown()

    async def test_record_step_completed(self):
        """Test recording step completed."""
        otel = OpenTelemetry()
        await otel.start()

        metrics = TrajectoryMetrics(otel)

        metrics.record_step_completed("traj-1", 5, 250.0, "completed")

        recorded = otel.meter.get_metrics()
        assert len(recorded) == 1
        assert recorded[0].name == "step.duration_ms"

        await otel.shutdown()


@pytest.mark.asyncio
class TestConvenienceFunctions:
    """Test convenience functions."""

    async def test_init_telemetry(self):
        """Test initializing telemetry."""
        config = TelemetryConfig(service_name="test")
        otel = await init_telemetry(config)

        assert isinstance(otel, OpenTelemetry)
        assert otel._is_started is True

        await otel.shutdown()

    async def test_get_tracer(self):
        """Test getting global tracer."""
        otel = OpenTelemetry()
        await otel.start()

        tracer = get_tracer()

        assert isinstance(tracer, Tracer)

        await otel.shutdown()

    async def test_get_meter(self):
        """Test getting global meter."""
        otel = OpenTelemetry()
        await otel.start()

        meter = get_meter()

        assert isinstance(meter, Meter)

        await otel.shutdown()

"""Tests for Kafka integration."""

import pytest
from datetime import datetime

from auto_traj.infrastructure.kafka_integration import (
    KafkaMessageType,
    KafkaMessage,
    KafkaConfig,
    KafkaTopic,
    KafkaProducer,
    KafkaConsumer,
    KafkaTopicManager,
    KafkaIntegration,
    publish_trajectory_started,
    publish_step_added,
)


class TestKafkaMessage:
    """Test Kafka message dataclass."""

    def test_create_message(self):
        """Test creating a message."""
        message = KafkaMessage(
            type=KafkaMessageType.TRAJECTORY_STARTED,
            trajectory_id="test-traj",
            agent_id="test-agent",
            timestamp=datetime.utcnow(),
            payload={"test": "data"},
        )

        assert message.type == KafkaMessageType.TRAJECTORY_STARTED
        assert message.trajectory_id == "test-traj"

    def test_serialize_to_json(self):
        """Test serializing message to JSON."""
        message = KafkaMessage(
            type=KafkaMessageType.STEP_ADDED,
            trajectory_id="traj-1",
            agent_id="agent-1",
            timestamp=datetime(2026, 1, 1, 12, 0, 0),
            payload={"step_id": 1},
        )

        json_str = message.to_json()

        assert "step_added" in json_str  # Enum value, not name
        assert "traj-1" in json_str

    def test_deserialize_from_json(self):
        """Test deserializing message from JSON."""
        json_str = '{"type": "trajectory_completed", "trajectory_id": "traj-2", "agent_id": "agent-2", "timestamp": "2026-01-01T12:00:00", "payload": {"status": "done"}, "partition_key": null}'

        message = KafkaMessage.from_json(json_str)

        assert message.type == KafkaMessageType.TRAJECTORY_COMPLETED
        assert message.trajectory_id == "traj-2"
        assert message.payload == {"status": "done"}


class TestKafkaConfig:
    """Test Kafka configuration."""

    def test_default_config(self):
        """Test default configuration."""
        config = KafkaConfig()

        assert config.bootstrap_servers == "localhost:9092"
        assert config.client_id == "auto-traj-producer"
        assert config.acks == "all"
        assert config.retries == 3

    def test_custom_config(self):
        """Test custom configuration."""
        config = KafkaConfig(
            bootstrap_servers="kafka.example.com:9092",
            client_id="custom-producer",
            retries=5,
        )

        assert config.bootstrap_servers == "kafka.example.com:9092"
        assert config.client_id == "custom-producer"
        assert config.retries == 5


@pytest.mark.asyncio
class TestKafkaProducer:
    """Test Kafka producer."""

    async def test_initialization(self):
        """Test producer initialization."""
        producer = KafkaProducer()

        assert producer._config.bootstrap_servers == "localhost:9092"
        assert producer._is_connected is False

    async def test_connect(self):
        """Test connecting to Kafka."""
        producer = KafkaProducer()
        await producer.connect()

        assert producer._is_connected is True

    async def test_disconnect(self):
        """Test disconnecting from Kafka."""
        producer = KafkaProducer()
        await producer.connect()
        await producer.disconnect()

        assert producer._is_connected is False

    async def test_publish_message(self):
        """Test publishing message."""
        producer = KafkaProducer()
        await producer.connect()

        message = KafkaMessage(
            type=KafkaMessageType.TRAJECTORY_STARTED,
            trajectory_id="test-traj",
            agent_id="test-agent",
            timestamp=datetime.utcnow(),
            payload={"test": "data"},
        )

        result = await producer.publish("trajectories", message)

        assert result is True
        assert len(producer.get_message_log()) == 1

    async def test_publish_without_connection_raises_error(self):
        """Test publishing without connection raises error."""
        producer = KafkaProducer()

        message = KafkaMessage(
            type=KafkaMessageType.TRAJECTORY_STARTED,
            trajectory_id="test",
            agent_id="agent",
            timestamp=datetime.utcnow(),
            payload={},
        )

        with pytest.raises(RuntimeError, match="not connected"):
            await producer.publish("topic", message)

    async def test_publish_trajectory_event(self):
        """Test publishing trajectory event."""
        producer = KafkaProducer()
        await producer.connect()

        result = await producer.publish_trajectory_event(
            trajectory_id="traj-1",
            agent_id="agent-1",
            event_type=KafkaMessageType.TRAJECTORY_STARTED,
            payload={"task": "test task"},
        )

        assert result is True
        log = producer.get_message_log()
        assert len(log) == 1
        assert log[0].trajectory_id == "traj-1"

    async def test_publish_step_event(self):
        """Test publishing step event."""
        producer = KafkaProducer()
        await producer.connect()

        result = await producer.publish_step_event(
            trajectory_id="traj-1",
            agent_id="agent-1",
            step_id=5,
            event_type=KafkaMessageType.STEP_ADDED,
            payload={"action": "test"},
        )

        assert result is True
        log = producer.get_message_log()
        assert len(log) == 1

    async def test_clear_message_log(self):
        """Test clearing message log."""
        producer = KafkaProducer()
        await producer.connect()

        await producer.publish_trajectory_event(
            "traj-1", "agent-1",
            KafkaMessageType.TRAJECTORY_STARTED,
            {},
        )

        assert len(producer.get_message_log()) == 1

        producer.clear_message_log()
        assert len(producer.get_message_log()) == 0


@pytest.mark.asyncio
class TestKafkaConsumer:
    """Test Kafka consumer."""

    async def test_initialization(self):
        """Test consumer initialization."""
        consumer = KafkaConsumer(topics=["trajectories"])

        assert consumer._topics == ["trajectories"]
        assert consumer._is_connected is False

    async def test_connect(self):
        """Test connecting to Kafka."""
        consumer = KafkaConsumer(topics=["trajectories"])
        await consumer.connect()

        assert consumer._is_connected is True

    async def test_register_handler(self):
        """Test registering message handler."""
        consumer = KafkaConsumer(topics=["trajectories"])

        async def handler(message):
            pass

        consumer.register_handler(KafkaMessageType.TRAJECTORY_STARTED, handler)

        assert KafkaMessageType.TRAJECTORY_STARTED in consumer._message_handlers
        assert len(consumer._message_handlers[KafkaMessageType.TRAJECTORY_STARTED]) == 1

    async def test_register_multiple_handlers(self):
        """Test registering multiple handlers for same type."""
        consumer = KafkaConsumer(topics=["trajectories"])

        async def handler1(message):
            pass

        async def handler2(message):
            pass

        consumer.register_handler(KafkaMessageType.STEP_ADDED, handler1)
        consumer.register_handler(KafkaMessageType.STEP_ADDED, handler2)

        assert len(consumer._message_handlers[KafkaMessageType.STEP_ADDED]) == 2

    async def test_consume_batch(self):
        """Test consuming batch of messages."""
        consumer = KafkaConsumer(topics=["trajectories"])
        await consumer.connect()

        messages = await consumer.consume_batch()

        # Phase 2: Stub returns empty list
        assert messages == []

    async def test_consume_without_connection_raises_error(self):
        """Test consuming without connection raises error."""
        consumer = KafkaConsumer(topics=["trajectories"])

        with pytest.raises(RuntimeError, match="not connected"):
            await consumer.consume_batch()


@pytest.mark.asyncio
class TestKafkaTopicManager:
    """Test Kafka topic manager."""

    async def test_initialization(self):
        """Test topic manager initialization."""
        manager = KafkaTopicManager()

        assert manager._config is not None

    async def test_create_topic(self):
        """Test creating topic."""
        manager = KafkaTopicManager()
        topic = KafkaTopic("test-topic", num_partitions=3)

        result = await manager.create_topic(topic)

        assert result is True

    async def test_delete_topic(self):
        """Test deleting topic."""
        manager = KafkaTopicManager()

        result = await manager.delete_topic("test-topic")

        assert result is True

    async def test_list_topics(self):
        """Test listing topics."""
        manager = KafkaTopicManager()

        topics = await manager.list_topics()

        assert len(topics) == 4
        assert "trajectories" in topics
        assert "trajectory-steps" in topics

    async def test_create_standard_topics(self):
        """Test creating standard topics."""
        manager = KafkaTopicManager()

        results = await manager.create_standard_topics()

        assert len(results) == 4
        assert all(results.values())  # All should be True


@pytest.mark.asyncio
class TestKafkaIntegration:
    """Test Kafka integration singleton."""

    async def test_singleton(self):
        """Test singleton pattern."""
        integration1 = KafkaIntegration()
        integration2 = KafkaIntegration()

        assert integration1 is integration2

    async def test_initialize(self):
        """Test initializing Kafka integration."""
        integration = KafkaIntegration()
        await integration.initialize()

        assert integration._producer is not None
        assert integration._producer._is_connected is True

    async def test_shutdown(self):
        """Test shutting down Kafka integration."""
        integration = KafkaIntegration()
        await integration.initialize()
        await integration.shutdown()

        assert integration._producer is None

    async def test_producer_property(self):
        """Test getting producer property."""
        integration = KafkaIntegration()
        await integration.initialize()

        producer = integration.producer

        assert producer is not None
        assert isinstance(producer, KafkaProducer)

    async def test_producer_without_initialization_raises_error(self):
        """Test getting producer without initialization raises error."""
        integration = KafkaIntegration()
        integration.reset()  # Reset to ensure clean state

        with pytest.raises(RuntimeError, match="not initialized"):
            _ = integration.producer

    async def test_create_consumer(self):
        """Test creating consumer."""
        integration = KafkaIntegration()

        consumer = integration.create_consumer(["trajectories"])

        assert consumer is not None
        assert isinstance(consumer, KafkaConsumer)
        assert consumer._topics == ["trajectories"]


@pytest.mark.asyncio
class TestConvenienceFunctions:
    """Test convenience functions."""

    async def test_publish_trajectory_started(self):
        """Test publishing trajectory started event."""
        integration = KafkaIntegration()
        await integration.initialize()

        result = await publish_trajectory_started(
            trajectory_id="traj-1",
            agent_id="agent-1",
            task_description="Test task",
        )

        assert result is True

        # Clean up
        await integration.shutdown()

    async def test_publish_step_added(self):
        """Test publishing step added event."""
        integration = KafkaIntegration()
        await integration.initialize()

        result = await publish_step_added(
            trajectory_id="traj-1",
            agent_id="agent-1",
            step_id=1,
            step_data={"action": "test", "result": "success"},
        )

        assert result is True

        # Clean up
        await integration.shutdown()

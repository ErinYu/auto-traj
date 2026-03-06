"""
Kafka Integration for event streaming trajectory data.

Research insights from deepened plan:
- Kafka for real-time event streaming
- Topic-based organization (trajectories, steps, metrics)
- Producer for publishing trajectory events
- Consumer for real-time analysis pipelines
- Schema registry integration (Phase 3+)

Phase 2 capabilities:
- Stub Kafka producer/consumer
- Topic management utilities
- Event serialization
- Error handling and retry logic
"""

import json
import asyncio
from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path


class KafkaMessageType(str, Enum):
    """Types of Kafka messages for trajectory events."""
    TRAJECTORY_STARTED = "trajectory_started"
    TRAJECTORY_COMPLETED = "trajectory_completed"
    TRAJECTORY_FAILED = "trajectory_failed"
    STEP_ADDED = "step_added"
    STEP_UPDATED = "step_updated"
    AGENT_METADATA = "agent_metadata"
    SYSTEM_METRICS = "system_metrics"


@dataclass
class KafkaMessage:
    """Message sent to Kafka."""
    type: KafkaMessageType
    trajectory_id: str
    agent_id: str
    timestamp: datetime
    payload: Dict[str, Any]
    partition_key: Optional[str] = None

    def to_json(self) -> str:
        """Serialize to JSON."""
        return json.dumps({
            "type": self.type.value,
            "trajectory_id": self.trajectory_id,
            "agent_id": self.agent_id,
            "timestamp": self.timestamp.isoformat(),
            "payload": self.payload,
            "partition_key": self.partition_key,
        })

    @classmethod
    def from_json(cls, data: str) -> "KafkaMessage":
        """Deserialize from JSON."""
        parsed = json.loads(data)
        return cls(
            type=KafkaMessageType(parsed["type"]),
            trajectory_id=parsed["trajectory_id"],
            agent_id=parsed["agent_id"],
            timestamp=datetime.fromisoformat(parsed["timestamp"]),
            payload=parsed["payload"],
            partition_key=parsed.get("partition_key"),
        )


@dataclass
class KafkaConfig:
    """Kafka connection configuration."""
    bootstrap_servers: str = "localhost:9092"
    client_id: str = "auto-traj-producer"
    group_id: str = "auto-traj-consumer-group"
    compression_type: str = "snappy"
    acks: str = "all"  # "all", "1", or "0"
    retries: int = 3
    request_timeout_ms: int = 30000
    # Security (Phase 3+)
    security_protocol: Optional[str] = None  # "SSL", "SASL_SSL"
    sasl_mechanism: Optional[str] = None  # "PLAIN", "SCRAM-SHA-256"
    sasl_username: Optional[str] = None
    sasl_password: Optional[str] = None


@dataclass
class KafkaTopic:
    """Kafka topic configuration."""
    name: str
    num_partitions: int = 3
    replication_factor: int = 2
    retention_ms: int = 604800000  # 7 days in milliseconds

    # Standard topics
    TRAJECTORIES = "trajectories"
    STEPS = "trajectory-steps"
    METRICS = "trajectory-metrics"
    AGENTS = "agent-metadata"


class KafkaProducer:
    """
    Kafka producer for trajectory events.

    Phase 2: Stub implementation that logs messages
    Phase 3+: Real kafka-python library integration
    """

    def __init__(self, config: Optional[KafkaConfig] = None):
        self._config = config or KafkaConfig()
        self._is_connected = False
        self._message_log: List[KafkaMessage] = []

    async def connect(self) -> None:
        """Connect to Kafka cluster."""
        # Phase 2: Stub - just mark as connected
        await asyncio.sleep(0.01)  # Simulate connection
        self._is_connected = True

    async def disconnect(self) -> None:
        """Disconnect from Kafka cluster."""
        self._is_connected = False

    async def publish(
        self,
        topic: str,
        message: KafkaMessage,
    ) -> bool:
        """
        Publish message to Kafka topic.

        Args:
            topic: Topic name
            message: Message to publish

        Returns:
            True if published successfully
        """
        if not self._is_connected:
            raise RuntimeError("Kafka producer not connected")

        # Phase 2: Stub - log message instead of actually publishing
        self._message_log.append(message)
        return True

    async def publish_trajectory_event(
        self,
        trajectory_id: str,
        agent_id: str,
        event_type: KafkaMessageType,
        payload: Dict[str, Any],
    ) -> bool:
        """
        Publish trajectory event.

        Args:
            trajectory_id: Trajectory ID
            agent_id: Agent ID
            event_type: Event type
            payload: Event payload

        Returns:
            True if published successfully
        """
        message = KafkaMessage(
            type=event_type,
            trajectory_id=trajectory_id,
            agent_id=agent_id,
            timestamp=datetime.utcnow(),
            payload=payload,
            partition_key=trajectory_id,  # Partition by trajectory_id
        )

        topic = KafkaTopic.TRAJECTORIES
        return await self.publish(topic, message)

    async def publish_step_event(
        self,
        trajectory_id: str,
        agent_id: str,
        step_id: int,
        event_type: KafkaMessageType,
        payload: Dict[str, Any],
    ) -> bool:
        """
        Publish step event.

        Args:
            trajectory_id: Trajectory ID
            agent_id: Agent ID
            step_id: Step ID
            event_type: Event type
            payload: Event payload

        Returns:
            True if published successfully
        """
        message = KafkaMessage(
            type=event_type,
            trajectory_id=trajectory_id,
            agent_id=agent_id,
            timestamp=datetime.utcnow(),
            payload=payload,
            partition_key=trajectory_id,
        )

        topic = KafkaTopic.STEPS
        return await self.publish(topic, message)

    def get_message_log(self) -> List[KafkaMessage]:
        """Get logged messages (for testing)."""
        return self._message_log.copy()

    def clear_message_log(self) -> None:
        """Clear message log."""
        self._message_log.clear()


class KafkaConsumer:
    """
    Kafka consumer for trajectory events.

    Phase 2: Stub implementation
    Phase 3+: Real kafka-python library integration
    """

    def __init__(
        self,
        topics: List[str],
        config: Optional[KafkaConfig] = None,
    ):
        self._topics = topics
        self._config = config or KafkaConfig()
        self._is_connected = False
        self._message_handlers: Dict[KafkaMessageType, List[Callable]] = {}

    async def connect(self) -> None:
        """Connect to Kafka cluster."""
        # Phase 2: Stub
        await asyncio.sleep(0.01)
        self._is_connected = True

    async def disconnect(self) -> None:
        """Disconnect from Kafka cluster."""
        self._is_connected = False

    def register_handler(
        self,
        message_type: KafkaMessageType,
        handler: Callable,
    ) -> None:
        """
        Register handler for message type.

        Args:
            message_type: Type of message to handle
            handler: Async function to call when message received
        """
        if message_type not in self._message_handlers:
            self._message_handlers[message_type] = []
        self._message_handlers[message_type].append(handler)

    async def start_consuming(self) -> None:
        """
        Start consuming messages.

        Phase 2: Stub - doesn't actually consume
        Phase 3+: Real Kafka consumption loop
        """
        if not self._is_connected:
            raise RuntimeError("Kafka consumer not connected")

        # Phase 2: Stub - just wait forever
        # In real implementation, this would poll Kafka
        try:
            while True:
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            pass

    async def consume_batch(self, timeout_ms: int = 1000) -> List[KafkaMessage]:
        """
        Consume a batch of messages.

        Args:
            timeout_ms: Timeout in milliseconds

        Returns:
            List of messages consumed
        """
        if not self._is_connected:
            raise RuntimeError("Kafka consumer not connected")

        # Phase 2: Stub - return empty list
        await asyncio.sleep(0.01)
        return []


class KafkaTopicManager:
    """Manage Kafka topics."""

    def __init__(self, config: Optional[KafkaConfig] = None):
        self._config = config or KafkaConfig()
        self._admin_client = None  # Phase 3+: Real AdminClient

    async def create_topic(self, topic: KafkaTopic) -> bool:
        """
        Create Kafka topic.

        Args:
            topic: Topic configuration

        Returns:
            True if created successfully
        """
        # Phase 2: Stub - log what would be created
        await asyncio.sleep(0.01)
        return True

    async def delete_topic(self, topic_name: str) -> bool:
        """
        Delete Kafka topic.

        Args:
            topic_name: Name of topic to delete

        Returns:
            True if deleted successfully
        """
        # Phase 2: Stub
        await asyncio.sleep(0.01)
        return True

    async def list_topics(self) -> List[str]:
        """
        List all topics.

        Returns:
            List of topic names
        """
        # Phase 2: Stub - return standard topics
        await asyncio.sleep(0.01)
        return [
            KafkaTopic.TRAJECTORIES,
            KafkaTopic.STEPS,
            KafkaTopic.METRICS,
            KafkaTopic.AGENTS,
        ]

    async def create_standard_topics(self) -> Dict[str, bool]:
        """
        Create standard topics for trajectory events.

        Returns:
            Dict mapping topic name to creation success
        """
        results = {}

        topics = [
            KafkaTopic(KafkaTopic.TRAJECTORIES),
            KafkaTopic(KafkaTopic.STEPS),
            KafkaTopic(KafkaTopic.METRICS),
            KafkaTopic(KafkaTopic.AGENTS),
        ]

        for topic in topics:
            results[topic.name] = await self.create_topic(topic)

        return results


class KafkaIntegration:
    """
    High-level Kafka integration for auto-traj.

    Provides singleton access to producer/consumer.
    """

    _instance: Optional["KafkaIntegration"] = None
    _producer: Optional[KafkaProducer] = None
    _consumer: Optional[KafkaConsumer] = None

    def __new__(cls) -> "KafkaIntegration":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, "_initialized"):
            self._config = KafkaConfig()
            self._initialized = True

    async def initialize(self) -> None:
        """Initialize Kafka connections."""
        if self._producer is None:
            self._producer = KafkaProducer(self._config)
            await self._producer.connect()

    async def shutdown(self) -> None:
        """Shutdown Kafka connections."""
        if self._producer:
            await self._producer.disconnect()
            self._producer = None

        if self._consumer:
            await self._consumer.disconnect()
            self._consumer = None

    def reset(self) -> None:
        """Reset singleton state (for testing)."""
        self._producer = None
        self._consumer = None
        self._initialized = False

    @property
    def producer(self) -> KafkaProducer:
        """Get Kafka producer."""
        if self._producer is None:
            raise RuntimeError("Kafka not initialized. Call initialize() first.")
        return self._producer

    def create_consumer(self, topics: List[str]) -> KafkaConsumer:
        """Create new Kafka consumer."""
        return KafkaConsumer(topics, self._config)


# Convenience functions

async def publish_trajectory_started(
    trajectory_id: str,
    agent_id: str,
    task_description: str,
) -> bool:
    """Publish trajectory started event."""
    integration = KafkaIntegration()
    return await integration.producer.publish_trajectory_event(
        trajectory_id=trajectory_id,
        agent_id=agent_id,
        event_type=KafkaMessageType.TRAJECTORY_STARTED,
        payload={"task_description": task_description},
    )


async def publish_step_added(
    trajectory_id: str,
    agent_id: str,
    step_id: int,
    step_data: Dict[str, Any],
) -> bool:
    """Publish step added event."""
    integration = KafkaIntegration()
    return await integration.producer.publish_step_event(
        trajectory_id=trajectory_id,
        agent_id=agent_id,
        step_id=step_id,
        event_type=KafkaMessageType.STEP_ADDED,
        payload={"step_id": step_id, **step_data},
    )

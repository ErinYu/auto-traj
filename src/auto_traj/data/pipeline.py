"""
Data Pipeline (MVP) - Redis Streams for trajectory streaming.

Research insights:
- Phase 1: Redis Streams (NOT Kafka yet)
- Single-node ClickHouse for storage
- S3 integration for multimodal content
- Simple data retention policy

Phase 2+: Kafka migration for scale
"""

import asyncio
from typing import Any, Dict, Optional, List
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import json
import logging

from auto_traj.trajectory.schemas.atif_v16 import ATIFTrajectory


logger = logging.getLogger(__name__)


# ============================================================================
# Redis Streams Publisher
# ============================================================================


class TrajectoryStreamer:
    """
    Publish trajectories to Redis Streams for real-time processing.

    Phase 1: Uses Redis Streams (XADD, XREAD)
    Phase 2+: Migrate to Kafka for scale

    Stream keys:
    - trajectories:main - All trajectories
    - trajectories:high_priority - High-value trajectories
    - trajectories:anomalies - Detected anomalies
    """

    def __init__(
        self,
        redis_host: str = "localhost",
        redis_port: int = 6379,
        redis_db: int = 0,
        redis_password: Optional[str] = None,
    ):
        self.redis_host = redis_host
        self.redis_port = redis_port
        self.redis_db = redis_db
        self.redis_password = redis_password
        self._redis_client = None

    async def connect(self) -> None:
        """Establish Redis connection."""
        try:
            import redis.asyncio as aioredis

            self._redis_client = await aioredis.from_url(
                f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}",
                password=self.redis_password,
                encoding="utf-8",
            )
            await self._redis_client.ping()
            logger.info(f"Connected to Redis at {self.redis_host}:{self.redis_port}")
        except ImportError:
            logger.warning("redis-py not installed, using mock client")

    async def publish_trajectory(
        self,
        trajectory: ATIFTrajectory,
        stream_key: str = "trajectories:main",
    ) -> str:
        """
        Publish trajectory to Redis Stream.

        Returns:
            The stream entry ID
        """
        if self._redis_client is None:
            logger.warning("Redis client not connected, skipping publish")
            return ""

        # Convert trajectory to dict for JSON serialization
        trajectory_dict = trajectory.model_dump()

        # Publish to stream
        try:
            stream_id = await self._redis_client.xadd(
                stream_key,
                {
                    "trajectory_id": trajectory.trajectory_id,
                    "agent_id": trajectory.agent_id,
                    "agent_framework": trajectory.agent_framework,
                    "task_description": trajectory.task_description,
                    "status": trajectory.status.value,
                    "total_tokens": str(trajectory.total_tokens),
                    "data": json.dumps(trajectory_dict),
                },
            )
            logger.debug(f"Published trajectory {trajectory.trajectory_id} to {stream_key}")
            return stream_id
        except Exception as e:
            logger.error(f"Failed to publish trajectory: {e}")
            return ""

    async def close(self) -> None:
        """Close Redis connection."""
        if self._redis_client:
            await self._redis_client.close()
            logger.info("Redis connection closed")


# ============================================================================
# S3 Integration (Stub for MVP)
# ============================================================================


@dataclass
class MultimodalContent:
    """Multimodal content stored in S3."""
    content_type: str  # "image", "audio", "video", "file"
    trajectory_id: str
    step_id: int
    s3_key: str
    size_bytes: int
    content_hash: str
    timestamp: datetime = field(default_factory=datetime.utcnow)


class S3StorageClient:
    """
    S3-compatible storage for multimodal content.

    Phase 1: Stub implementation (logs only)
    Phase 2+: Actual S3 integration with boto3
    """

    def __init__(
        self,
        endpoint_url: Optional[str] = None,
        bucket_name: str = "autotraj-content",
        access_key: Optional[str] = None,
        secret_key: Optional[str] = None,
    ):
        self.endpoint_url = endpoint_url
        self.bucket_name = bucket_name
        self.access_key = access_key
        self.secret_key = secret_key
        self._s3_client = None

    async def connect(self) -> None:
        """Establish S3 connection."""
        # Phase 1: Just log
        logger.info(f"S3 storage initialized (endpoint: {self.endpoint_url})")

    async def store_content(
        self,
        trajectory_id: str,
        step_id: int,
        content_type: str,
        data: bytes,
        filename: str,
    ) -> Optional[str]:
        """
        Store multimodal content.

        Returns:
            S3 key if successful, None otherwise
        """
        # Phase 1: Stub implementation
        s3_key = f"trajectories/{trajectory_id}/step_{step_id}/{filename}"
        logger.info(f"Would store {len(data)} bytes to S3: {s3_key}")
        return s3_key

    async def get_content(self, s3_key: str) -> Optional[bytes]:
        """Retrieve content from S3."""
        # Phase 1: Stub implementation
        logger.warning(f"S3 get not implemented in Phase 1: {s3_key}")
        return None


# ============================================================================
# Data Retention Policy
# ============================================================================


@dataclass
class RetentionPolicy:
    """Data retention policy configuration."""

    # Hot data (ClickHouse): Recent trajectories
    hot_retention_days: int = 30

    # Warm data (S3): Older compressed trajectories
    warm_retention_days: int = 90

    # Cold data (Archive/Glacier): Long-term storage
    cold_retention_days: int = 365

    # Anomaly data: Keep longer for analysis
    anomaly_retention_days: int = 180


class RetentionManager:
    """
    Manage data retention and archival.

    Phase 1: Simple logging
    Phase 2+: Automated archival to S3, deletion of expired data
    """

    def __init__(self, policy: Optional[RetentionPolicy] = None):
        self.policy = policy or RetentionPolicy()

    async def archive_old_trajectories(self) -> Dict[str, int]:
        """
        Archive trajectories that exceed retention period.

        Phase 1: Just log what would be archived
        Phase 2+: Move data to S3, delete from ClickHouse

        Returns:
            Statistics about archival operation
        """
        # Phase 1: Stub implementation
        logger.info(f"Retention policy: {self.policy.hot_retention_days} days hot, "
                    f"{self.policy.warm_retention_days} days warm, "
                    f"{self.policy.cold_retention_days} days cold")

        return {
            "archived_count": 0,
            "deleted_count": 0,
            "freed_space_bytes": 0,
        }

    def should_archive(self, trajectory: ATIFTrajectory) -> bool:
        """Check if trajectory should be archived based on age."""
        if not trajectory.end_time:
            return False

        age = datetime.utcnow() - trajectory.end_time
        return age > timedelta(days=self.policy.hot_retention_days)


# ============================================================================
# Data Pipeline Orchestrator
# ============================================================================


class DataPipeline:
    """
    Main data pipeline orchestrator.

    Coordinates:
    - Streaming trajectories to Redis
    - Storing in ClickHouse (via TrajectoryStore)
    - Archival to S3
    - Retention policy enforcement
    """

    def __init__(
        self,
        streamer: Optional[TrajectoryStreamer] = None,
        s3_client: Optional[S3StorageClient] = None,
        retention_manager: Optional[RetentionManager] = None,
    ):
        self.streamer = streamer or TrajectoryStreamer()
        self.s3_client = s3_client or S3StorageClient()
        self.retention_manager = retention_manager or RetentionManager()
        self._connected = False

    async def connect(self) -> None:
        """Connect to all pipeline services."""
        await self.streamer.connect()
        await self.s3_client.connect()
        self._connected = True
        logger.info("Data pipeline connected")

    async def process_trajectory(
        self,
        trajectory: ATIFTrajectory,
        streams: List[str] = None,
    ) -> Dict[str, Any]:
        """
        Process a trajectory through the full pipeline.

        Args:
            trajectory: The trajectory to process
            streams: List of stream keys to publish to

        Returns:
            Processing results
        """
        if not self._connected:
            raise RuntimeError("Data pipeline not connected. Call connect() first.")

        results = {
            "stream_ids": [],
            "archived": False,
            "errors": [],
        }

        # Publish to Redis Streams
        streams = streams or ["trajectories:main"]
        for stream in streams:
            try:
                stream_id = await self.streamer.publish_trajectory(trajectory, stream)
                if stream_id:
                    results["stream_ids"].append((stream, stream_id))
            except Exception as e:
                results["errors"].append(f"stream_{stream}: {str(e)}")

        # Check if archival is needed
        if self.retention_manager.should_archive(trajectory):
            archive_stats = await self.retention_manager.archive_old_trajectories()
            results["archived"] = archive_stats["archived_count"] > 0

        return results

    async def close(self) -> None:
        """Close all pipeline connections."""
        await self.streamer.close()
        self._connected = False
        logger.info("Data pipeline closed")

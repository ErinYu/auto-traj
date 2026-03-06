"""Infrastructure module for external integrations."""

from .kafka_integration import (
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

from .clickhouse_integration import (
    ClickHouseDataType,
    ColumnDef,
    TableDef,
    ClickHouseConfig,
    ClickHouseClient,
    ClickHouseSchemaManager,
    ClickHouseQueryBuilder,
    insert_trajectory,
    insert_trajectory_step,
)

from .s3_lifecycle import (
    StorageClass,
    TransitionRule,
    ExpirationRule,
    LifecyclePolicy,
    S3Config,
    S3LifecycleManager,
    LifecyclePolicyBuilder,
    StorageCostEstimator,
    apply_trajectory_policy,
)

__all__ = [
    "KafkaMessageType",
    "KafkaMessage",
    "KafkaConfig",
    "KafkaTopic",
    "KafkaProducer",
    "KafkaConsumer",
    "KafkaTopicManager",
    "KafkaIntegration",
    "publish_trajectory_started",
    "publish_step_added",
    "ClickHouseDataType",
    "ColumnDef",
    "TableDef",
    "ClickHouseConfig",
    "ClickHouseClient",
    "ClickHouseSchemaManager",
    "ClickHouseQueryBuilder",
    "insert_trajectory",
    "insert_trajectory_step",
    "StorageClass",
    "TransitionRule",
    "ExpirationRule",
    "LifecyclePolicy",
    "S3Config",
    "S3LifecycleManager",
    "LifecyclePolicyBuilder",
    "StorageCostEstimator",
    "apply_trajectory_policy",
]

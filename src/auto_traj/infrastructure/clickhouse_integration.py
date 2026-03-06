"""
ClickHouse Integration for analytical storage of trajectory data.

Research insights from deepened plan:
- ClickHouse for fast analytical queries
- Column-oriented storage for trajectory metrics
- Time-series data optimization
- Materialized views for common aggregations

Phase 2 capabilities:
- Stub ClickHouse client
- Schema definition utilities
- Query builders
- Batch insertion helpers
"""

import asyncio
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class ClickHouseDataType(str, Enum):
    """ClickHouse column data types."""
    STRING = "String"
    INT8 = "Int8"
    INT16 = "Int16"
    INT32 = "Int32"
    INT64 = "Int64"
    UINT8 = "UInt8"
    UINT16 = "UInt16"
    UINT32 = "UInt32"
    UINT64 = "UInt64"
    FLOAT32 = "Float32"
    FLOAT64 = "Float64"
    BOOLEAN = "UInt8"
    DATE = "Date"
    DATETIME = "DateTime"
    DATETIME64 = "DateTime64"
    ARRAY = "Array"
    MAP = "Map"
    JSON = "JSON"


@dataclass
class ColumnDef:
    """Column definition for ClickHouse table."""
    name: str
    type: ClickHouseDataType
    nullable: bool = False
    default: Optional[str] = None
    comment: Optional[str] = None

    def to_sql(self) -> str:
        """Generate SQL for column definition."""
        sql = f"{self.name} {self.type.value}"

        if self.nullable:
            sql = f"Nullable({sql})"

        if self.default:
            sql += f" DEFAULT {self.default}"

        if self.comment:
            sql += f" COMMENT '{self.comment}'"

        return sql


@dataclass
class TableDef:
    """Table definition for ClickHouse."""
    name: str
    columns: List[ColumnDef]
    engine: str = "MergeTree()"
    order_by: Optional[List[str]] = None
    partition_by: Optional[List[str]] = None
    primary_key: Optional[List[str]] = None

    def to_create_sql(self) -> str:
        """Generate CREATE TABLE SQL."""
        columns_sql = ",\n    ".join(col.to_sql() for col in self.columns)

        sql = f"CREATE TABLE IF NOT EXISTS {self.name} (\n    {columns_sql}\n)"

        sql += f"\nENGINE = {self.engine}"

        if self.order_by:
            sql += f"\nORDER BY ({', '.join(self.order_by)})"

        if self.partition_by:
            sql += f"\nPARTITION BY ({', '.join(self.partition_by)})"

        if self.primary_key:
            sql += f"\nPRIMARY KEY ({', '.join(self.primary_key)})"

        return sql


@dataclass
class ClickHouseConfig:
    """ClickHouse connection configuration."""
    host: str = "localhost"
    port: int = 9000
    user: str = "default"
    password: str = ""
    database: str = "auto_traj"
    secure: bool = False
    connect_timeout: int = 10
    send_receive_timeout: int = 300


class ClickHouseClient:
    """
    ClickHouse client for trajectory analytics.

    Phase 2: Stub implementation
    Phase 3+: Real clickhouse-connect library integration
    """

    def __init__(self, config: Optional[ClickHouseConfig] = None):
        self._config = config or ClickHouseConfig()
        self._is_connected = False
        self._query_log: List[str] = []

    async def connect(self) -> None:
        """Connect to ClickHouse server."""
        # Phase 2: Stub
        await asyncio.sleep(0.01)
        self._is_connected = True

    async def disconnect(self) -> None:
        """Disconnect from ClickHouse server."""
        self._is_connected = False

    async def execute(self, query: str, params: Optional[Dict[str, Any]] = None) -> bool:
        """
        Execute SQL query.

        Args:
            query: SQL query
            params: Query parameters

        Returns:
            True if executed successfully
        """
        if not self._is_connected:
            raise RuntimeError("ClickHouse client not connected")

        # Phase 2: Stub - log query
        self._query_log.append(query)
        return True

    async def query(self, query: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Execute SELECT query and return results.

        Args:
            query: SQL SELECT query
            params: Query parameters

        Returns:
            List of result rows
        """
        if not self._is_connected:
            raise RuntimeError("ClickHouse client not connected")

        # Phase 2: Stub - log and return empty
        self._query_log.append(query)
        return []

    async def insert(
        self,
        table: str,
        data: List[Dict[str, Any]],
    ) -> bool:
        """
        Insert data into table.

        Args:
            table: Table name
            data: List of rows to insert

        Returns:
            True if inserted successfully
        """
        if not self._is_connected:
            raise RuntimeError("ClickHouse client not connected")

        # Phase 2: Stub
        query = f"INSERT INTO {table} VALUES"
        self._query_log.append(query)
        return True

    def get_query_log(self) -> List[str]:
        """Get query log (for testing)."""
        return self._query_log.copy()

    def clear_query_log(self) -> None:
        """Clear query log."""
        self._query_log.clear()


class ClickHouseSchemaManager:
    """Manage ClickHouse schema for trajectory data."""

    def __init__(self, client: ClickHouseClient):
        self._client = client

    async def create_table(self, table_def: TableDef) -> bool:
        """
        Create table from definition.

        Args:
            table_def: Table definition

        Returns:
            True if created successfully
        """
        sql = table_def.to_create_sql()
        return await self._client.execute(sql)

    async def drop_table(self, table_name: str) -> bool:
        """
        Drop table.

        Args:
            table_name: Name of table to drop

        Returns:
            True if dropped successfully
        """
        sql = f"DROP TABLE IF EXISTS {table_name}"
        return await self._client.execute(sql)

    async def create_trajectory_tables(self) -> Dict[str, bool]:
        """
        Create standard tables for trajectory analytics.

        Returns:
            Dict mapping table name to creation success
        """
        results = {}

        # Trajectories table
        trajectories_table = TableDef(
            name="trajectories",
            columns=[
                ColumnDef("trajectory_id", ClickHouseDataType.STRING, comment="Unique trajectory ID"),
                ColumnDef("agent_id", ClickHouseDataType.STRING, comment="Agent ID"),
                ColumnDef("task_description", ClickHouseDataType.STRING, comment="Task description"),
                ColumnDef("environment_type", ClickHouseDataType.STRING, comment="Environment type"),
                ColumnDef("status", ClickHouseDataType.STRING, comment="Final status"),
                ColumnDef("start_time", ClickHouseDataType.DATETIME, comment="Start timestamp"),
                ColumnDef("end_time", ClickHouseDataType.DATETIME, comment="End timestamp"),
                ColumnDef("duration_ms", ClickHouseDataType.UINT64, comment="Duration in milliseconds"),
                ColumnDef("total_steps", ClickHouseDataType.UINT32, comment="Total number of steps"),
                ColumnDef("created_at", ClickHouseDataType.DATETIME, default="now()"),
            ],
            engine="MergeTree()",
            order_by=["start_time", "agent_id"],
            partition_by=["toYYYYMM(start_time)"],
        )

        # Steps table
        steps_table = TableDef(
            name="trajectory_steps",
            columns=[
                ColumnDef("trajectory_id", ClickHouseDataType.STRING, comment="Trajectory ID"),
                ColumnDef("step_id", ClickHouseDataType.UINT32, comment="Step number"),
                ColumnDef("agent_id", ClickHouseDataType.STRING, comment="Agent ID"),
                ColumnDef("action_type", ClickHouseDataType.STRING, comment="Action type"),
                ColumnDef("action_content", ClickHouseDataType.STRING, comment="Action content"),
                ColumnDef("observation_type", ClickHouseDataType.STRING, comment="Observation type"),
                ColumnDef("observation_content", ClickHouseDataType.STRING, comment="Observation content"),
                ColumnDef("status", ClickHouseDataType.STRING, comment="Step status"),
                ColumnDef("timestamp", ClickHouseDataType.DATETIME, comment="Step timestamp"),
                ColumnDef("duration_ms", ClickHouseDataType.UINT64, comment="Step duration"),
                ColumnDef("created_at", ClickHouseDataType.DATETIME, default="now()"),
            ],
            engine="MergeTree()",
            order_by=["trajectory_id", "step_id"],
            partition_by=["toYYYYMM(timestamp)"],
        )

        # Metrics table
        metrics_table = TableDef(
            name="trajectory_metrics",
            columns=[
                ColumnDef("trajectory_id", ClickHouseDataType.STRING, comment="Trajectory ID"),
                ColumnDef("agent_id", ClickHouseDataType.STRING, comment="Agent ID"),
                ColumnDef("metric_name", ClickHouseDataType.STRING, comment="Metric name"),
                ColumnDef("metric_value", ClickHouseDataType.FLOAT64, comment="Metric value"),
                ColumnDef("timestamp", ClickHouseDataType.DATETIME, comment="Metric timestamp"),
                ColumnDef("created_at", ClickHouseDataType.DATETIME, default="now()"),
            ],
            engine="MergeTree()",
            order_by=["timestamp", "trajectory_id"],
            partition_by=["toYYYYMM(timestamp)"],
        )

        results["trajectories"] = await self.create_table(trajectories_table)
        results["trajectory_steps"] = await self.create_table(steps_table)
        results["trajectory_metrics"] = await self.create_table(metrics_table)

        return results

    async def create_materialized_views(self) -> Dict[str, bool]:
        """
        Create materialized views for common aggregations.

        Returns:
            Dict mapping view name to creation success
        """
        # Phase 2: Stub - return empty results
        await asyncio.sleep(0.01)
        return {}


class ClickHouseQueryBuilder:
    """Build ClickHouse queries for trajectory analytics."""

    @staticmethod
    def get_trajectories_by_agent(
        agent_id: str,
        limit: int = 100,
    ) -> str:
        """Build query to get trajectories by agent."""
        return f"""
        SELECT *
        FROM trajectories
        WHERE agent_id = '{agent_id}'
        ORDER BY start_time DESC
        LIMIT {limit}
        """

    @staticmethod
    def get_trajectory_stats(
        trajectory_id: str,
    ) -> str:
        """Build query to get trajectory statistics."""
        return f"""
        SELECT
            count(*) as total_steps,
            sum(duration_ms) as total_duration_ms,
            avg(duration_ms) as avg_step_duration_ms,
            countIf(status = 'completed') as completed_steps,
            countIf(status = 'failed') as failed_steps
        FROM trajectory_steps
        WHERE trajectory_id = '{trajectory_id}'
        """

    @staticmethod
    def get_daily_trajectories(
        days: int = 30,
    ) -> str:
        """Build query to get daily trajectory counts."""
        return f"""
        SELECT
            toDate(start_time) as date,
            count(*) as total_trajectories,
            countIf(status = 'completed') as completed,
            countIf(status = 'failed') as failed,
            avg(duration_ms) as avg_duration_ms
        FROM trajectories
        WHERE start_time >= now() - INTERVAL {days} DAY
        GROUP BY date
        ORDER BY date DESC
        """

    @staticmethod
    def get_top_agents_by_trajectories(
        limit: int = 10,
    ) -> str:
        """Build query to get top agents by trajectory count."""
        return f"""
        SELECT
            agent_id,
            count(*) as total_trajectories,
            avg(duration_ms) as avg_duration_ms,
            countIf(status = 'completed') as completed,
            countIf(status = 'failed') as failed
        FROM trajectories
        GROUP BY agent_id
        ORDER BY total_trajectories DESC
        LIMIT {limit}
        """


# Convenience functions

async def insert_trajectory(
    client: ClickHouseClient,
    trajectory_data: Dict[str, Any],
) -> bool:
    """Insert trajectory record."""
    return await client.insert("trajectories", [trajectory_data])


async def insert_trajectory_step(
    client: ClickHouseClient,
    step_data: Dict[str, Any],
) -> bool:
    """Insert trajectory step record."""
    return await client.insert("trajectory_steps", [step_data])

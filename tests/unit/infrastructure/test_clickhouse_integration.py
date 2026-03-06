"""Tests for ClickHouse integration."""

import pytest

from auto_traj.infrastructure.clickhouse_integration import (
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


class TestColumnDef:
    """Test column definition."""

    def test_create_column_def(self):
        """Test creating column definition."""
        col = ColumnDef(
            name="test_col",
            type=ClickHouseDataType.STRING,
            nullable=True,
            comment="Test column",
        )

        assert col.name == "test_col"
        assert col.type == ClickHouseDataType.STRING
        assert col.nullable is True
        assert col.comment == "Test column"

    def test_to_sql_simple(self):
        """Test SQL generation for simple column."""
        col = ColumnDef(
            name="id",
            type=ClickHouseDataType.UINT64,
        )

        sql = col.to_sql()

        assert "id" in sql
        assert "UInt64" in sql

    def test_to_sql_nullable(self):
        """Test SQL generation for nullable column."""
        col = ColumnDef(
            name="email",
            type=ClickHouseDataType.STRING,
            nullable=True,
        )

        sql = col.to_sql()

        assert "Nullable" in sql

    def test_to_sql_with_default(self):
        """Test SQL generation with default value."""
        col = ColumnDef(
            name="created_at",
            type=ClickHouseDataType.DATETIME,
            default="now()",
        )

        sql = col.to_sql()

        assert "DEFAULT now()" in sql

    def test_to_sql_complete(self):
        """Test SQL generation with all options."""
        col = ColumnDef(
            name="status",
            type=ClickHouseDataType.STRING,
            nullable=False,
            default="'pending'",
            comment="Status field",
        )

        sql = col.to_sql()

        assert "status" in sql
        assert "String" in sql
        assert "DEFAULT" in sql
        assert "COMMENT" in sql


class TestTableDef:
    """Test table definition."""

    def test_create_table_def(self):
        """Test creating table definition."""
        table = TableDef(
            name="test_table",
            columns=[
                ColumnDef("id", ClickHouseDataType.UINT64),
                ColumnDef("name", ClickHouseDataType.STRING),
            ],
        )

        assert table.name == "test_table"
        assert len(table.columns) == 2
        assert table.engine == "MergeTree()"

    def test_to_create_sql_simple(self):
        """Test CREATE TABLE SQL generation."""
        table = TableDef(
            name="test_table",
            columns=[
                ColumnDef("id", ClickHouseDataType.UINT64),
                ColumnDef("name", ClickHouseDataType.STRING),
            ],
        )

        sql = table.to_create_sql()

        assert "CREATE TABLE IF NOT EXISTS test_table" in sql
        assert "id" in sql
        assert "UInt64" in sql
        assert "MergeTree()" in sql

    def test_to_create_sql_with_order_by(self):
        """Test CREATE TABLE with ORDER BY."""
        table = TableDef(
            name="test_table",
            columns=[
                ColumnDef("timestamp", ClickHouseDataType.DATETIME),
                ColumnDef("value", ClickHouseDataType.FLOAT64),
            ],
            order_by=["timestamp"],
        )

        sql = table.to_create_sql()

        assert "ORDER BY (timestamp)" in sql

    def test_to_create_sql_with_partition_by(self):
        """Test CREATE TABLE with PARTITION BY."""
        table = TableDef(
            name="test_table",
            columns=[
                ColumnDef("date", ClickHouseDataType.DATE),
                ColumnDef("value", ClickHouseDataType.FLOAT64),
            ],
            order_by=["date"],
            partition_by=["date"],
        )

        sql = table.to_create_sql()

        assert "PARTITION BY (date)" in sql

    def test_to_create_sql_complete(self):
        """Test complete CREATE TABLE SQL."""
        table = TableDef(
            name="trajectories",
            columns=[
                ColumnDef("id", ClickHouseDataType.STRING),
                ColumnDef("timestamp", ClickHouseDataType.DATETIME),
            ],
            engine="MergeTree()",
            order_by=["timestamp", "id"],
            partition_by=["toYYYYMM(timestamp)"],
            primary_key=["id"],
        )

        sql = table.to_create_sql()

        assert "CREATE TABLE IF NOT EXISTS trajectories" in sql
        assert "ORDER BY (timestamp, id)" in sql
        assert "PARTITION BY (toYYYYMM(timestamp))" in sql
        assert "PRIMARY KEY (id)" in sql


class TestClickHouseConfig:
    """Test ClickHouse configuration."""

    def test_default_config(self):
        """Test default configuration."""
        config = ClickHouseConfig()

        assert config.host == "localhost"
        assert config.port == 9000
        assert config.user == "default"
        assert config.database == "auto_traj"

    def test_custom_config(self):
        """Test custom configuration."""
        config = ClickHouseConfig(
            host="clickhouse.example.com",
            port=8123,
            user="admin",
            password="secret",
            database="analytics",
        )

        assert config.host == "clickhouse.example.com"
        assert config.port == 8123
        assert config.user == "admin"
        assert config.database == "analytics"


@pytest.mark.asyncio
class TestClickHouseClient:
    """Test ClickHouse client."""

    async def test_initialization(self):
        """Test client initialization."""
        client = ClickHouseClient()

        assert client._config.host == "localhost"
        assert client._is_connected is False

    async def test_connect(self):
        """Test connecting to ClickHouse."""
        client = ClickHouseClient()
        await client.connect()

        assert client._is_connected is True

    async def test_disconnect(self):
        """Test disconnecting from ClickHouse."""
        client = ClickHouseClient()
        await client.connect()
        await client.disconnect()

        assert client._is_connected is False

    async def test_execute(self):
        """Test executing SQL query."""
        client = ClickHouseClient()
        await client.connect()

        result = await client.execute("SELECT 1")

        assert result is True
        assert len(client.get_query_log()) == 1

    async def test_execute_without_connection_raises_error(self):
        """Test executing without connection raises error."""
        client = ClickHouseClient()

        with pytest.raises(RuntimeError, match="not connected"):
            await client.execute("SELECT 1")

    async def test_query(self):
        """Test SELECT query."""
        client = ClickHouseClient()
        await client.connect()

        results = await client.query("SELECT * FROM test")

        assert results == []
        assert len(client.get_query_log()) == 1

    async def test_insert(self):
        """Test INSERT query."""
        client = ClickHouseClient()
        await client.connect()

        data = [{"id": 1, "name": "test"}]
        result = await client.insert("test_table", data)

        assert result is True

    async def test_clear_query_log(self):
        """Test clearing query log."""
        client = ClickHouseClient()
        await client.connect()
        await client.execute("SELECT 1")

        assert len(client.get_query_log()) == 1

        client.clear_query_log()
        assert len(client.get_query_log()) == 0


@pytest.mark.asyncio
class TestClickHouseSchemaManager:
    """Test ClickHouse schema manager."""

    async def test_initialization(self):
        """Test schema manager initialization."""
        client = ClickHouseClient()
        manager = ClickHouseSchemaManager(client)

        assert manager._client is client

    async def test_create_table(self):
        """Test creating table."""
        client = ClickHouseClient()
        await client.connect()

        manager = ClickHouseSchemaManager(client)

        table = TableDef(
            name="test_table",
            columns=[
                ColumnDef("id", ClickHouseDataType.UINT64),
            ],
        )

        result = await manager.create_table(table)

        assert result is True

    async def test_drop_table(self):
        """Test dropping table."""
        client = ClickHouseClient()
        await client.connect()

        manager = ClickHouseSchemaManager(client)

        result = await manager.drop_table("test_table")

        assert result is True

    async def test_create_trajectory_tables(self):
        """Test creating standard trajectory tables."""
        client = ClickHouseClient()
        await client.connect()

        manager = ClickHouseSchemaManager(client)

        results = await manager.create_trajectory_tables()

        assert len(results) == 3
        assert "trajectories" in results
        assert "trajectory_steps" in results
        assert "trajectory_metrics" in results
        assert all(results.values())

    async def test_create_materialized_views(self):
        """Test creating materialized views."""
        client = ClickHouseClient()
        await client.connect()

        manager = ClickHouseSchemaManager(client)

        results = await manager.create_materialized_views()

        assert isinstance(results, dict)


class TestClickHouseQueryBuilder:
    """Test ClickHouse query builder."""

    def test_get_trajectories_by_agent(self):
        """Test building query for trajectories by agent."""
        query = ClickHouseQueryBuilder.get_trajectories_by_agent("agent-123", 50)

        assert "SELECT" in query
        assert "FROM trajectories" in query
        assert "agent_id = 'agent-123'" in query
        assert "LIMIT 50" in query

    def test_get_trajectory_stats(self):
        """Test building query for trajectory statistics."""
        query = ClickHouseQueryBuilder.get_trajectory_stats("traj-456")

        assert "SELECT" in query
        assert "FROM trajectory_steps" in query
        assert "trajectory_id = 'traj-456'" in query
        assert "count(*)" in query

    def test_get_daily_trajectories(self):
        """Test building query for daily trajectory counts."""
        query = ClickHouseQueryBuilder.get_daily_trajectories(7)

        assert "SELECT" in query
        assert "FROM trajectories" in query
        assert "INTERVAL 7 DAY" in query
        assert "GROUP BY date" in query

    def test_get_top_agents_by_trajectories(self):
        """Test building query for top agents."""
        query = ClickHouseQueryBuilder.get_top_agents_by_trajectories(20)

        assert "SELECT" in query
        assert "FROM trajectories" in query
        assert "GROUP BY agent_id" in query
        assert "LIMIT 20" in query


@pytest.mark.asyncio
class TestConvenienceFunctions:
    """Test convenience functions."""

    async def test_insert_trajectory(self):
        """Test inserting trajectory."""
        client = ClickHouseClient()
        await client.connect()

        trajectory_data = {
            "trajectory_id": "traj-1",
            "agent_id": "agent-1",
            "status": "completed",
            "start_time": "2026-01-01 00:00:00",
            "duration_ms": 5000,
        }

        result = await insert_trajectory(client, trajectory_data)

        assert result is True

    async def test_insert_trajectory_step(self):
        """Test inserting trajectory step."""
        client = ClickHouseClient()
        await client.connect()

        step_data = {
            "trajectory_id": "traj-1",
            "step_id": 1,
            "action_type": "tool_use",
            "status": "completed",
        }

        result = await insert_trajectory_step(client, step_data)

        assert result is True

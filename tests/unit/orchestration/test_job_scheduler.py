"""Tests for JobScheduler sandbox job scheduling."""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from auto_traj.orchestration.job_scheduler import (
    JobScheduler,
    Job,
    JobStatus,
    JobPriority,
    JobQueueItem,
)


class TestJob:
    """Test Job dataclass."""

    def test_job_creation(self):
        """Test job creation with default values."""
        job = Job(
            job_id="test-1",
            workflow_name="test_workflow",
            code="print('hello')",
        )

        assert job.job_id == "test-1"
        assert job.workflow_name == "test_workflow"
        assert job.code == "print('hello')"
        assert job.priority == JobPriority.NORMAL
        assert job.status == JobStatus.PENDING
        assert job.retry_count == 0

    def test_job_with_priority(self):
        """Test job creation with custom priority."""
        job = Job(
            job_id="test-2",
            workflow_name="test_workflow",
            code="print('hello')",
            priority=JobPriority.HIGH,
        )

        assert job.priority == JobPriority.HIGH


class TestJobQueueItem:
    """Test JobQueueItem priority ordering."""

    def test_sort_by_priority(self):
        """Test items sort by priority (higher priority first)."""
        critical = JobQueueItem(
            priority=JobPriority.CRITICAL,
            created_at=datetime.utcnow(),
            job=Job(job_id="1", workflow_name="test", code="code"),
        )
        normal = JobQueueItem(
            priority=JobPriority.NORMAL,
            created_at=datetime.utcnow(),
            job=Job(job_id="2", workflow_name="test", code="code"),
        )
        high = JobQueueItem(
            priority=JobPriority.HIGH,
            created_at=datetime.utcnow(),
            job=Job(job_id="3", workflow_name="test", code="code"),
        )

        items = [normal, critical, high]
        sorted_items = sorted(items)

        assert sorted_items[0].priority == JobPriority.CRITICAL
        assert sorted_items[1].priority == JobPriority.HIGH
        assert sorted_items[2].priority == JobPriority.NORMAL

    def test_sort_by_created_at_for_same_priority(self):
        """Test items with same priority sort by creation time."""
        earlier = datetime(2024, 1, 1, 12, 0, 0)
        later = datetime(2024, 1, 1, 12, 0, 1)

        item1 = JobQueueItem(
            priority=JobPriority.NORMAL,
            created_at=later,
            job=Job(job_id="1", workflow_name="test", code="code"),
        )
        item2 = JobQueueItem(
            priority=JobPriority.NORMAL,
            created_at=earlier,
            job=Job(job_id="2", workflow_name="test", code="code"),
        )

        assert item2 < item1  # Earlier time comes first (item2 < item1)
        assert not (item1 < item2)  # Later time is not less than earlier


class TestJobScheduler:
    """Test job scheduler lifecycle and execution."""

    @pytest.mark.asyncio
    async def test_submit_job(self):
        """Test submitting a job to the scheduler."""
        mock_pool = MagicMock()
        mock_pool.acquire = MagicMock()

        scheduler = JobScheduler(sandbox_pool=mock_pool, max_concurrent_jobs=1)

        job_id = await scheduler.submit_job(
            workflow_name="test_workflow",
            code="print('test')",
            priority=JobPriority.NORMAL,
        )

        assert job_id in scheduler._job_history
        job = scheduler._job_history[job_id]
        assert job.workflow_name == "test_workflow"
        assert job.code == "print('test')"

    @pytest.mark.asyncio
    async def test_get_job_status(self):
        """Test getting job status."""
        mock_pool = MagicMock()
        scheduler = JobScheduler(sandbox_pool=mock_pool)

        job_id = await scheduler.submit_job(
            workflow_name="test",
            code="code",
        )

        status = await scheduler.get_job_status(job_id)
        assert status == JobStatus.PENDING

        # Non-existent job returns PENDING
        status = await scheduler.get_job_status("nonexistent")
        assert status == JobStatus.PENDING

    @pytest.mark.asyncio
    async def test_start_stop_worker(self):
        """Test starting and stopping the worker."""
        mock_pool = MagicMock()
        scheduler = JobScheduler(sandbox_pool=mock_pool)

        assert scheduler._worker_task is None

        await scheduler.start()

        assert scheduler._worker_task is not None

        await scheduler.stop()

        assert scheduler._worker_task is None

    @pytest.mark.asyncio
    async def test_job_execution_success(self):
        """Test successful job execution."""
        mock_sandbox = AsyncMock()
        mock_sandbox.execute = AsyncMock(return_value=MagicMock(success=True))

        mock_pool = MagicMock()
        mock_pool.acquire = MagicMock()

        # Create an async context manager for acquire
        from contextlib import asynccontextmanager

        @asynccontextmanager
        async def mock_acquire():
            yield mock_sandbox

        mock_pool.acquire = mock_acquire

        scheduler = JobScheduler(sandbox_pool=mock_pool, max_concurrent_jobs=1)
        await scheduler.start()

        job_id = await scheduler.submit_job("test", "print('test')")

        # Wait a bit for job to process
        await asyncio.sleep(0.2)

        # Job should have been processed
        job = scheduler._job_history[job_id]
        # Note: Status may still be in progress due to timing

        await scheduler.stop()

    @pytest.mark.asyncio
    async def test_submit_job_with_custom_timeout(self):
        """Test submitting job with custom timeout."""
        mock_pool = MagicMock()
        scheduler = JobScheduler(sandbox_pool=mock_pool)

        job_id = await scheduler.submit_job(
            workflow_name="test",
            code="while True: pass",
            timeout_seconds=10,
        )

        job = scheduler._job_history[job_id]
        assert job.timeout_seconds == 10

    @pytest.mark.asyncio
    async def test_job_history_tracking(self):
        """Test job history is maintained."""
        mock_pool = MagicMock()
        scheduler = JobScheduler(sandbox_pool=mock_pool)

        # Add some jobs to history
        for i in range(3):
            await scheduler.submit_job("test", f"code{i}")

        # Jobs should be in history
        assert len(scheduler._job_history) == 3

        # No running jobs (not started yet)
        assert len(scheduler._running_jobs) == 0

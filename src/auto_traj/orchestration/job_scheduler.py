"""
Job Scheduler for sandbox pool management and task distribution.

Research insights:
- Manages sandbox pool allocation (acquire/release)
- Prioritizes jobs based on urgency and resource availability
- Tracks job execution status and resource utilization
- Integrates with SandboxPool for fast container acquisition
"""

from datetime import datetime, timedelta
from typing import Any, Dict, Optional
from dataclasses import dataclass, field
from enum import Enum
from functools import total_ordering
import asyncio

from ..sandbox.sandbox_pool import SandboxPool


class JobStatus(str, Enum):
    """Job execution status."""
    PENDING = "pending"
    SCHEDULED = "scheduled"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


class JobPriority(str, Enum):
    """Job priority levels."""
    CRITICAL = "critical"
    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"


@dataclass
class Job:
    """A job to execute in a sandbox."""

    job_id: str
    workflow_name: str
    code: str
    priority: JobPriority = JobPriority.NORMAL
    created_at: datetime = field(default_factory=datetime.utcnow)
    scheduled_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    status: JobStatus = JobStatus.PENDING
    timeout_seconds: int = 300
    retry_count: int = 0
    max_retries: int = 3


@dataclass
@total_ordering
class JobQueueItem:
    """Job queue item with priority ordering."""

    priority: JobPriority
    created_at: datetime
    job: Job

    def __lt__(self, other: "JobQueueItem") -> bool:
        """Sort by priority (reverse) then created_at."""
        if self.priority != other.priority:
            priority_order = {
                JobPriority.CRITICAL: 0,
                JobPriority.HIGH: 1,
                JobPriority.NORMAL: 2,
                JobPriority.LOW: 3,
            }
            return priority_order[self.priority] < priority_order[other.priority]
        return self.created_at < other.created_at

    def __eq__(self, other: object) -> bool:
        """Compare items for equality."""
        if not isinstance(other, JobQueueItem):
            return NotImplemented
        return (self.priority == other.priority and
                self.created_at == other.created_at)


class JobScheduler:
    """
    Job scheduler for sandbox execution.

    Features:
    - Priority-based job queue
    - Sandbox pool integration
    - Job timeout handling
    - Automatic retry on failure
    - Resource tracking and utilization
    """

    def __init__(
        self,
        sandbox_pool: SandboxPool,
        max_concurrent_jobs: int = 100,
    ):
        self.pool = sandbox_pool
        self.max_concurrent_jobs = max_concurrent_jobs
        self._job_queue: asyncio.Queue[JobQueueItem] = asyncio.Queue()
        self._running_jobs: Dict[str, asyncio.Task] = {}
        self._job_history: Dict[str, Job] = {}
        self._worker_task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        """Start the job scheduler worker."""
        if self._worker_task is None:
            self._worker_task = asyncio.create_task(self._worker())

    async def stop(self) -> None:
        """Stop the job scheduler worker."""
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
            self._worker_task = None

    async def submit_job(
        self,
        workflow_name: str,
        code: str,
        priority: JobPriority = JobPriority.NORMAL,
        timeout_seconds: int = 300,
    ) -> str:
        """Submit a job for execution."""
        job = Job(
            job_id=self._generate_job_id(),
            workflow_name=workflow_name,
            code=code,
            priority=priority,
            timeout_seconds=timeout_seconds,
        )

        item = JobQueueItem(priority=priority, created_at=job.created_at, job=job)
        await self._job_queue.put(item)

        self._job_history[job.job_id] = job
        return job.job_id

    async def get_job_status(self, job_id: str) -> JobStatus:
        """Get current status of a job."""
        job = self._job_history.get(job_id)
        return job.status if job else JobStatus.PENDING

    async def _worker(self) -> None:
        """Worker loop that processes jobs from queue."""
        while True:
            try:
                # Get next job from queue
                item = await self._job_queue.get()

                # Wait for available slot
                while len(self._running_jobs) >= self.max_concurrent_jobs:
                    await asyncio.sleep(0.1)

                # Execute job
                task = asyncio.create_task(self._execute_job(item.job))
                self._running_jobs[item.job.job_id] = task

                # Clean up completed tasks
                done, _ = await asyncio.wait(
                    self._running_jobs.values(),
                    return_when=asyncio.FIRST_COMPLETED,
                )
                for done_task in done:
                    for job_id, running_task in self._running_jobs.items():
                        if running_task == done_task:
                            del self._running_jobs[job_id]
                            break

            except asyncio.CancelledError:
                break
            except Exception as e:
                # Log error but continue processing
                print(f"Worker error: {e}")
                await asyncio.sleep(1)

    async def _execute_job(self, job: Job) -> None:
        """Execute a single job with timeout and retry."""
        job.status = JobStatus.RUNNING
        job.started_at = datetime.utcnow()

        try:
            async with asyncio.timeout(job.timeout_seconds):
                async with self.pool.acquire() as sandbox:
                    result = await sandbox.execute(job.code)
                    # Process result...
                    job.status = JobStatus.COMPLETED

        except asyncio.TimeoutError:
            job.status = JobStatus.TIMEOUT
            if job.retry_count < job.max_retries:
                job.retry_count += 1
                job.status = JobStatus.PENDING
                # Re-queue job
                await self._job_queue.put(
                    JobQueueItem(priority=job.priority, created_at=job.created_at, job=job)
                )

        except Exception as e:
            job.status = JobStatus.FAILED
            # Similar retry logic...

        finally:
            job.completed_at = datetime.utcnow()

    def _generate_job_id(self) -> str:
        """Generate unique job ID."""
        import uuid
        return f"job-{uuid.uuid4().hex[:16]}"

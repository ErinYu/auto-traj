"""
Abstract base class for all sandbox environments.

Research insights from deepened plan:
- All sandboxes must support deterministic reset
- Resource limits enforced via cgroups v2
- Security isolation: Docker (Phase 1) → Firecracker (Phase 2+)
- Factory reset pattern: Fresh containers per session (no reuse)
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Optional
from datetime import datetime
from enum import Enum


class SandboxStatus(str, Enum):
    """Sandbox execution status."""
    IDLE = "idle"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"


@dataclass
class SandboxConfig:
    """Configuration for sandbox execution."""
    # Resource limits (Phase 1 targets)
    memory_limit_mb: int = 512
    cpu_limit: float = 1.0
    timeout_seconds: int = 300
    max_processes: int = 100

    # Security settings
    read_only_fs: bool = False
    network_isolated: bool = False
    enable_seccomp: bool = True

    # Environment
    python_version: str = "3.11"
    working_dir: str = "/workspace"


@dataclass
class EnvironmentState:
    """Snapshot of sandbox environment state."""
    mount_point: str
    snapshot_id: str
    created_at: datetime = field(default_factory=datetime.utcnow)
    is_valid: bool = True


@dataclass
class ExecutionResult:
    """Result of code execution in sandbox."""
    success: bool
    output: str
    error: Optional[str] = None
    exit_code: Optional[int] = None
    duration_ms: Optional[int] = None
    memory_used_mb: Optional[float] = None


class SandboxInterface(ABC):
    """
    Abstract base class for all sandbox types.

    All sandboxes must implement:
    - reset() for deterministic state initialization
    - execute() for running code/commands
    - validate_isolation() for security verification
    """

    @abstractmethod
    async def reset(self, config: SandboxConfig) -> EnvironmentState:
        """
        Initialize sandbox with deterministic state.

        Factory reset pattern: Create fresh snapshot from base template.
        No container reuse to prevent state leakage.
        """
        pass

    @abstractmethod
    async def execute(
        self,
        code: str,
        timeout_seconds: Optional[int] = None,
    ) -> ExecutionResult:
        """Execute code in sandbox and return result."""
        pass

    @abstractmethod
    async def validate_isolation(self) -> Dict[str, bool]:
        """
        Verify sandbox isolation guarantees.

        Returns dict with checks:
        - process_isolation: Can processes escape?
        - network_isolation: Is network restricted?
        - filesystem_isolation: Is fs isolated?
        """
        pass

    @abstractmethod
    async def cleanup(self) -> None:
        """Clean up sandbox resources (terminate container/VM)."""
        pass


class SandboxError(Exception):
    """Base exception for sandbox errors."""
    pass


class SandboxSecurityError(SandboxError):
    """Sandbox isolation breach detected."""
    pass


class SandboxTimeoutError(SandboxError):
    """Code execution exceeded timeout."""
    pass

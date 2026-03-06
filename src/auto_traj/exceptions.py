"""Exception hierarchy for domain-specific error handling."""

from typing import Any, Dict, Optional


class TrajectoryPlatformError(Exception):
    """Base exception for all platform errors."""

    def __init__(self, message: str, context: Optional[Dict[str, Any]] = None):
        self.context = context or {}
        super().__init__(message)


class SandboxSecurityError(TrajectoryPlatformError):
    """Sandbox isolation breach detected."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, context=details or {})


class TrajectoryValidationError(TrajectoryPlatformError):
    """ATIF schema validation failed."""

    def __init__(
        self,
        message: str,
        field: str,
        value: Any,
    ):
        super().__init__(
            message,
            context={"field": field, "value": value},
        )
        self.field = field
        self.value = value


class StorageError(TrajectoryPlatformError):
    """Storage operation failed."""

    pass


class WorkflowExecutionError(TrajectoryPlatformError):
    """Workflow execution failed."""

    pass


class JobExecutionError(TrajectoryPlatformError):
    """Job execution failed."""

    pass

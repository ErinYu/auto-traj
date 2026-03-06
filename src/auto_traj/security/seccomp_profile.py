"""
seccomp Profile Enforcement for syscall filtering.

Research insights from deepened plan:
- seccomp (secure computing mode) filters system calls
- Reduces kernel attack surface
- Whitelist approach: only allow necessary syscalls
- Profile auto-generation from strace analysis
- Integration with Docker/Firecracker sandboxes

Phase 2 capabilities:
- Auto-generate profiles from strace output
- Validate seccomp rules
- Track syscall violations
- Support multiple architectures (x86_64, aarch64)
"""

import json
import re
import datetime as dt
from typing import Any, Dict, List, Optional, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class SyscallArch(str, Enum):
    """System call architectures."""
    X86_64 = "SCMP_ARCH_X86_64"
    AARCH64 = "SCMP_ARCH_AARCH64"
    X86 = "SCMP_ARCH_X86"
    X32 = "SCMP_ARCH_X86_64_X32"


class SeccompAction(str, Enum):
    """seccomp actions."""
    KILL = "SCMP_ACT_KILL"  # Kill thread
    ERRNO = "SCMP_ACT_ERRNO"  # Return error
    TRAP = "SCMP_ACT_TRAP"  # Notify tracer
    ALLOW = "SCMP_ACT_ALLOW"  # Allow syscall
    TRACE = "SCMP_ACT_TRACE"  # Notify tracer
    LOG = "SCMP_ACT_LOG"  # Log and allow


@dataclass
class SyscallRule:
    """Single seccomp syscall rule."""
    name: str
    action: SeccompAction
    arch: Optional[SyscallArch] = None
    args: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to libseccomp format."""
        rule = {
            "names": [self.name],
            "action": self.action.value,
        }
        if self.arch:
            rule["archs"] = [self.arch.value]
        if self.args:
            rule["args"] = self.args
        return rule


@dataclass
class SeccompProfile:
    """
    Complete seccomp profile for sandbox.

    Profiles use whitelist approach: only allow necessary syscalls.
    """

    name: str
    default_action: SeccompAction = SeccompAction.KILL
    arch: Optional[SyscallArch] = None

    # Syscall rules (whitelist)
    allow_rules: List[SyscallRule] = field(default_factory=list)

    # Additional filters (errno, trap, etc.)
    filters: List[Dict[str, Any]] = field(default_factory=list)

    def to_libseccomp(self) -> Dict[str, Any]:
        """Convert to libseccomp JSON format."""
        return {
            "defaultAction": self.default_action.value,
            "architectures": [self.arch.value if self.arch else "SCMP_ARCH_X86_64"],
            "syscalls": [rule.to_dict() for rule in self.allow_rules],
        }

    def to_docker_json(self) -> str:
        """Convert to Docker seccomp JSON format."""
        return json.dumps(self.to_libseccomp(), indent=2)

    def validate(self) -> Dict[str, Any]:
        """Validate seccomp profile."""
        errors = []

        if not self.allow_rules:
            errors.append("No allow rules defined (would block all syscalls)")

        # Check for dangerous allowed syscalls
        dangerous_syscalls = {
            "execve", "fork", "clone", "clone3", "ptrace",
            "kexec_load", "kexec_file_load", "init_module",
            "finit_module", "delete_module", "socketcall",
        }

        allowed_dangerous = []
        for rule in self.allow_rules:
            if rule.name in dangerous_syscalls:
                allowed_dangerous.append(rule.name)

        if allowed_dangerous:
            errors.append(f"Dangerous syscalls allowed: {allowed_dangerous}")

        return {
            "valid": len(errors) == 0,
            "errors": errors,
        }


class SeccompProfileGenerator:
    """
    Auto-generate seccomp profiles from strace analysis.

    Usage:
        generator = SeccompProfileGenerator()

        # Analyze strace output
        profile = generator.from_strace_log(
            "strace_output.log",
            profile_name="python-sandbox",
        )

        # Or from syscall list
        profile = generator.from_syscall_list([
            "read", "write", "open", "close", "mmap", "munmap",
        ])
    """

    # Common syscalls for different workloads
    COMMON_SYSCALLS = {
        "minimal": {
            "read", "write", "open", "openat", "close", "stat",
            "fstat", "lstat", "poll", "lseek", "mmap", "munmap",
            "brk", "rt_sigaction", "rt_sigprocmask", "ioctl",
            "pread64", "pwrite64", "access", "pipe2", "getpid",
        },
        "filesystem": {
            "read", "write", "open", "openat", "close", "stat",
            "fstat", "lstat", "lseek", "mkdir", "mkdirat",
            "rmdir", "unlink", "unlinkat", "rename", "renameat",
            "chmod", "fchmod", "chown", "fchown", "getdents",
            "getdents64", "readlink", "readlinkat", "symlink",
            "symlinkat", "link", "linkat",
        },
        "network": {
            "socket", "connect", "bind", "listen", "accept",
            "sendto", "recvfrom", "sendmsg", "recvmsg",
            "shutdown", "getsockname", "getpeername",
        },
        "python_execution": {
            # File I/O
            "read", "write", "open", "openat", "close", "stat",
            "fstat", "lstat", "lseek", "access",
            # Memory
            "mmap", "munmap", "mprotect", "brk",
            # Process
            "arch_prctl", "prctl", "getpid", "getppid",
            "getuid", "geteuid", "getgid", "getegid",
            # Time
            "clock_gettime", "gettimeofday",
            # Threading
            "futex", "set_robust_list", "get_robust_list",
            "rt_sigaction", "rt_sigprocmask", "sigaltstack",
            # Misc
            "uname", "getrlimit", "setrlimit",
        },
    }

    def __init__(self):
        self._analyzed_syscalls: Set[str] = set()

    def from_strace_log(
        self,
        log_path: str,
        profile_name: str = "generated-profile",
        arch: SyscallArch = SyscallArch.X86_64,
    ) -> SeccompProfile:
        """
        Generate profile from strace log file.

        Parses strace output and extracts unique syscalls.
        """
        log_file = Path(log_path)
        if not log_file.exists():
            raise FileNotFoundError(f"strace log not found: {log_path}")

        syscalls = set()
        with open(log_file) as f:
            for line in f:
                # Parse strace lines like: "open(\"/path\", O_RDONLY) = 3"
                match = re.match(r'(\w+)\(', line)
                if match:
                    syscalls.add(match.group(1))

        return self.from_syscall_list(
            list(syscalls),
            profile_name=profile_name,
            arch=arch,
        )

    def from_syscall_list(
        self,
        syscalls: List[str],
        profile_name: str = "custom-profile",
        arch: Optional[SyscallArch] = None,
    ) -> SeccompProfile:
        """Generate profile from syscall list."""
        rules = [
            SyscallRule(name=syscall, action=SeccompAction.ALLOW)
            for syscall in syscalls
        ]

        profile = SeccompProfile(
            name=profile_name,
            arch=arch,
            allow_rules=rules,
        )

        return profile

    def from_preset(
        self,
        preset: str,
        profile_name: Optional[str] = None,
        arch: Optional[SyscallArch] = None,
    ) -> SeccompProfile:
        """
        Generate profile from preset.

        Available presets:
        - minimal: Minimal syscalls for basic operation
        - filesystem: File I/O operations
        - network: Network operations
        - python_execution: Python code execution
        """
        if preset not in self.COMMON_SYSCALLS:
            raise ValueError(f"Unknown preset: {preset}. Available: {list(self.COMMON_SYSCALLS.keys())}")

        syscalls = self.COMMON_SYSCALLS[preset]

        return self.from_syscall_list(
            list(syscalls),
            profile_name=profile_name or f"{preset}-profile",
            arch=arch,
        )


class SeccompEnforcer:
    """
    Apply and enforce seccomp profiles.

    Integrates with Docker/Firecracker sandboxes.
    """

    def __init__(self):
        self._active_profiles: Dict[str, SeccompProfile] = {}
        self._violations: List[Dict[str, Any]] = []

    def load_profile(self, profile: SeccompProfile) -> None:
        """Load seccomp profile for enforcement."""
        validation = profile.validate()
        if not validation["valid"]:
            raise ValueError(f"Invalid profile: {validation['errors']}")

        self._active_profiles[profile.name] = profile

    def generate_docker_seccomp(
        self,
        profile: SeccompProfile,
        output_path: str,
    ) -> None:
        """Generate Docker-compatible seccomp profile JSON."""
        with open(output_path, 'w') as f:
            f.write(profile.to_docker_json())

    def generate_firecracker_seccomp(
        self,
        profile: SeccompProfile,
        output_path: str,
    ) -> None:
        """Generate Firecracker seccomp configuration."""
        # Firecracker uses JSON with specific format
        config = {
            "seccomp": {
                "defaultAction": profile.default_action.value,
                "architectures": [profile.arch.value if profile.arch else "X86_64"],
                "syscalls": [
                    {
                        "names": [rule.name],
                        "action": rule.action.value,
                    }
                    for rule in profile.allow_rules
                ],
            }
        }

        with open(output_path, 'w') as f:
            json.dump(config, f, indent=2)

    def record_violation(
        self,
        syscall: str,
        pid: int,
        context: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Record seccomp violation."""
        self._violations.append({
            "syscall": syscall,
            "pid": pid,
            "timestamp": str(dt.datetime.utcnow()),
            "context": context or {},
        })

    def get_violations(self) -> List[Dict[str, Any]]:
        """Get all recorded violations."""
        return self._violations.copy()

    def clear_violations(self) -> None:
        """Clear violation log."""
        self._violations.clear()

    def get_active_profiles(self) -> List[str]:
        """Get list of active profile names."""
        return list(self._active_profiles.keys())


# Convenience functions for common profiles

def create_minimal_profile(name: str = "minimal") -> SeccompProfile:
    """Create minimal seccomp profile."""
    generator = SeccompProfileGenerator()
    return generator.from_preset("minimal", profile_name=name)


def create_python_execution_profile(name: str = "python-exec") -> SeccompProfile:
    """Create profile for Python code execution."""
    generator = SeccompProfileGenerator()
    return generator.from_preset("python_execution", profile_name=name)

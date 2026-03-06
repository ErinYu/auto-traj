"""Tests for seccomp profile enforcement."""

import pytest
import json
import tempfile
from pathlib import Path

from auto_traj.security.seccomp_profile import (
    SyscallArch,
    SeccompAction,
    SyscallRule,
    SeccompProfile,
    SeccompProfileGenerator,
    SeccompEnforcer,
    create_minimal_profile,
    create_python_execution_profile,
)


class TestSyscallRule:
    """Test SyscallRule dataclass."""

    def test_default_values(self):
        """Test default syscall rule."""
        rule = SyscallRule(
            name="read",
            action=SeccompAction.ALLOW,
        )

        assert rule.name == "read"
        assert rule.action == SeccompAction.ALLOW
        assert rule.arch is None
        assert rule.args == []

    def test_with_arch(self):
        """Test rule with architecture."""
        rule = SyscallRule(
            name="read",
            action=SeccompAction.ALLOW,
            arch=SyscallArch.X86_64,
        )

        assert rule.arch == SyscallArch.X86_64

    def test_to_dict(self):
        """Test converting rule to dict."""
        rule = SyscallRule(
            name="write",
            action=SeccompAction.ALLOW,
            arch=SyscallArch.X86_64,
        )

        rule_dict = rule.to_dict()

        assert rule_dict["names"] == ["write"]
        assert rule_dict["action"] == "SCMP_ACT_ALLOW"
        assert rule_dict["archs"] == ["SCMP_ARCH_X86_64"]


@pytest.mark.asyncio
class TestSeccompProfile:
    """Test seccomp profile."""

    async def test_initialization(self):
        """Test profile initialization."""
        profile = SeccompProfile(
            name="test-profile",
        )

        assert profile.name == "test-profile"
        assert profile.default_action == SeccompAction.KILL
        assert profile.allow_rules == []
        assert profile.filters == []

    async def test_with_rules(self):
        """Test profile with allow rules."""
        rules = [
            SyscallRule(name="read", action=SeccompAction.ALLOW),
            SyscallRule(name="write", action=SeccompAction.ALLOW),
        ]

        profile = SeccompProfile(
            name="test-profile",
            allow_rules=rules,
        )

        assert len(profile.allow_rules) == 2
        assert profile.allow_rules[0].name == "read"

    async def test_to_libseccomp(self):
        """Test converting to libseccomp format."""
        rules = [
            SyscallRule(name="read", action=SeccompAction.ALLOW),
        ]

        profile = SeccompProfile(
            name="test",
            allow_rules=rules,
            arch=SyscallArch.AARCH64,
        )

        libseccomp = profile.to_libseccomp()

        assert libseccomp["defaultAction"] == "SCMP_ACT_KILL"
        assert libseccomp["architectures"] == ["SCMP_ARCH_AARCH64"]
        assert libseccomp["syscalls"][0]["names"] == ["read"]

    async def test_to_docker_json(self):
        """Test converting to Docker JSON format."""
        rules = [
            SyscallRule(name="open", action=SeccompAction.ALLOW),
        ]

        profile = SeccompProfile(
            name="test",
            allow_rules=rules,
        )

        json_str = profile.to_docker_json()
        parsed = json.loads(json_str)

        assert parsed["defaultAction"] == "SCMP_ACT_KILL"
        assert parsed["syscalls"][0]["names"] == ["open"]

    async def test_validate_empty_profile(self):
        """Test that empty profile fails validation."""
        profile = SeccompProfile(name="empty")

        validation = profile.validate()

        assert validation["valid"] is False
        assert "No allow rules defined" in str(validation["errors"])

    async def test_validate_dangerous_syscalls(self):
        """Test that dangerous syscalls are flagged."""
        rules = [
            SyscallRule(name="read", action=SeccompAction.ALLOW),
            SyscallRule(name="execve", action=SeccompAction.ALLOW),
        ]

        profile = SeccompProfile(
            name="dangerous",
            allow_rules=rules,
        )

        validation = profile.validate()

        assert validation["valid"] is False
        assert "execve" in str(validation["errors"])

    async def test_validate_safe_profile(self):
        """Test that safe profile passes validation."""
        rules = [
            SyscallRule(name="read", action=SeccompAction.ALLOW),
            SyscallRule(name="write", action=SeccompAction.ALLOW),
        ]

        profile = SeccompProfile(
            name="safe",
            allow_rules=rules,
        )

        validation = profile.validate()

        assert validation["valid"] is True
        assert validation["errors"] == []


@pytest.mark.asyncio
class TestSeccompProfileGenerator:
    """Test seccomp profile generator."""

    async def test_initialization(self):
        """Test generator initialization."""
        generator = SeccompProfileGenerator()

        assert generator._analyzed_syscalls == set()

    async def test_from_syscall_list(self):
        """Test generating profile from syscall list."""
        generator = SeccompProfileGenerator()

        profile = generator.from_syscall_list(
            ["read", "write", "open"],
            profile_name="test-profile",
        )

        assert profile.name == "test-profile"
        assert len(profile.allow_rules) == 3
        assert profile.allow_rules[0].name == "read"
        assert profile.allow_rules[0].action == SeccompAction.ALLOW

    async def test_from_preset(self):
        """Test generating profile from preset."""
        generator = SeccompProfileGenerator()

        profile = generator.from_preset("minimal")

        assert profile.name == "minimal-profile"
        assert len(profile.allow_rules) > 0
        # Check for expected syscalls
        syscall_names = {rule.name for rule in profile.allow_rules}
        assert "read" in syscall_names
        assert "write" in syscall_names

    async def test_from_preset_unknown(self):
        """Test that unknown preset raises error."""
        generator = SeccompProfileGenerator()

        with pytest.raises(ValueError, match="Unknown preset"):
            generator.from_preset("unknown-preset")

    async def test_from_strace_log(self):
        """Test generating profile from strace log."""
        generator = SeccompProfileGenerator()

        # Create mock strace log
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.log') as f:
            f.write('open("/path", O_RDONLY) = 3\n')
            f.write('read(3, "data", 4) = 4\n')
            f.write('write(3, "output", 6) = 6\n')
            log_path = f.name

        try:
            profile = generator.from_strace_log(
                log_path,
                profile_name="strace-generated",
            )

            assert profile.name == "strace-generated"
            syscall_names = {rule.name for rule in profile.allow_rules}
            assert "open" in syscall_names
            assert "read" in syscall_names
            assert "write" in syscall_names
        finally:
            Path(log_path).unlink()

    async def test_from_strace_log_missing_file(self):
        """Test that missing strace log raises error."""
        generator = SeccompProfileGenerator()

        with pytest.raises(FileNotFoundError):
            generator.from_strace_log("/nonexistent/path.log")

    async def test_common_syscalls_presets(self):
        """Test that common syscall presets are defined."""
        generator = SeccompProfileGenerator()

        # Test all presets exist
        presets = ["minimal", "filesystem", "network", "python_execution"]
        for preset in presets:
            profile = generator.from_preset(preset)
            assert len(profile.allow_rules) > 0

    async def test_python_execution_preset(self):
        """Test Python execution preset has expected syscalls."""
        generator = SeccompProfileGenerator()

        profile = generator.from_preset("python_execution")

        syscall_names = {rule.name for rule in profile.allow_rules}

        # Check for Python-specific syscalls
        assert "mmap" in syscall_names
        assert "brk" in syscall_names
        assert "getpid" in syscall_names


@pytest.mark.asyncio
class TestSeccompEnforcer:
    """Test seccomp enforcer."""

    async def test_initialization(self):
        """Test enforcer initialization."""
        enforcer = SeccompEnforcer()

        assert enforcer._active_profiles == {}
        assert enforcer._violations == []

    async def test_load_profile(self):
        """Test loading profile."""
        enforcer = SeccompEnforcer()

        profile = create_minimal_profile()
        enforcer.load_profile(profile)

        assert profile.name in enforcer._active_profiles

    async def test_load_invalid_profile_raises_error(self):
        """Test that invalid profile raises error."""
        enforcer = SeccompEnforcer()

        # Empty profile is invalid
        profile = SeccompProfile(name="invalid")

        with pytest.raises(ValueError, match="Invalid profile"):
            enforcer.load_profile(profile)

    async def test_generate_docker_seccomp(self):
        """Test generating Docker seccomp profile."""
        enforcer = SeccompEnforcer()
        profile = create_minimal_profile()

        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.json') as f:
            output_path = f.name

        try:
            enforcer.generate_docker_seccomp(profile, output_path)

            # Verify output
            with open(output_path) as f:
                content = f.read()
                parsed = json.loads(content)

            assert "defaultAction" in parsed
            assert "syscalls" in parsed
        finally:
            Path(output_path).unlink()

    async def test_generate_firecracker_seccomp(self):
        """Test generating Firecracker seccomp config."""
        enforcer = SeccompEnforcer()
        profile = create_minimal_profile()

        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.json') as f:
            output_path = f.name

        try:
            enforcer.generate_firecracker_seccomp(profile, output_path)

            # Verify output
            with open(output_path) as f:
                parsed = json.load(f)

            assert "seccomp" in parsed
            assert parsed["seccomp"]["defaultAction"] == "SCMP_ACT_KILL"
        finally:
            Path(output_path).unlink()

    async def test_record_violation(self):
        """Test recording seccomp violation."""
        enforcer = SeccompEnforcer()

        enforcer.record_violation(
            syscall="execve",
            pid=1234,
            context={"attempted_binary": "/bin/sh"},
        )

        violations = enforcer.get_violations()

        assert len(violations) == 1
        assert violations[0]["syscall"] == "execve"
        assert violations[0]["pid"] == 1234
        assert violations[0]["context"]["attempted_binary"] == "/bin/sh"

    async def test_clear_violations(self):
        """Test clearing violations."""
        enforcer = SeccompEnforcer()

        enforcer.record_violation("execve", 1234)
        assert len(enforcer.get_violations()) == 1

        enforcer.clear_violations()
        assert len(enforcer.get_violations()) == 0

    async def test_get_active_profiles(self):
        """Test getting active profile names."""
        enforcer = SeccompEnforcer()

        profile1 = create_minimal_profile("profile1")
        profile2 = create_python_execution_profile("profile2")

        enforcer.load_profile(profile1)
        enforcer.load_profile(profile2)

        active = enforcer.get_active_profiles()

        assert "profile1" in active
        assert "profile2" in active
        assert len(active) == 2


@pytest.mark.asyncio
class TestConvenienceFunctions:
    """Test convenience functions."""

    async def test_create_minimal_profile(self):
        """Test creating minimal profile."""
        profile = create_minimal_profile()

        assert profile.name == "minimal"
        assert len(profile.allow_rules) > 0
        assert profile.default_action == SeccompAction.KILL

    async def test_create_python_execution_profile(self):
        """Test creating Python execution profile."""
        profile = create_python_execution_profile()

        assert profile.name == "python-exec"
        assert len(profile.allow_rules) > 0

        # Check for Python-specific syscalls
        syscall_names = {rule.name for rule in profile.allow_rules}
        assert "mmap" in syscall_names
        assert "brk" in syscall_names

"""Tests for Firecracker microVM sandbox."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from auto_traj.sandbox.firecracker_sandbox import (
    FirecrackerSandbox,
    FirecrackerConfig,
    FirecrackerStatus,
    VMSnapshot,
    FirecrackerPool,
)
from auto_traj.sandbox.base_sandbox import SandboxConfig, SandboxError


class TestFirecrackerConfig:
    """Test FirecrackerConfig dataclass."""

    def test_default_values(self):
        """Test default Firecracker configuration."""
        config = FirecrackerConfig()

        assert config.vcpu_count == 1
        assert config.mem_size_mib == 512
        assert config.rootfs_readonly is True
        assert config.log_level == "Info"

    def test_custom_values(self):
        """Test custom Firecracker configuration."""
        config = FirecrackerConfig(
            vcpu_count=2,
            mem_size_mib=1024,
            boot_args="console=ttyS0",
            log_level="Debug",
        )

        assert config.vcpu_count == 2
        assert config.mem_size_mib == 1024
        assert config.boot_args == "console=ttyS0"
        assert config.log_level == "Debug"


@pytest.mark.asyncio
class TestFirecrackerSandbox:
    """Test Firecracker sandbox (Phase 1 stub implementation)."""

    async def test_initialization(self):
        """Test sandbox initialization."""
        sandbox = FirecrackerSandbox(
            fc_binary_path="/usr/bin/firecracker",
            socket_path="/tmp/fc.sock",
        )

        assert sandbox.fc_binary_path == "/usr/bin/firecracker"
        assert sandbox.socket_path == "/tmp/fc.sock"
        assert sandbox._status == FirecrackerStatus.STOPPED

    async def test_reset_creates_vm(self):
        """Test that reset creates a new VM."""
        sandbox = FirecrackerSandbox()

        config = SandboxConfig(
            memory_limit_mb=1024,
            read_only_fs=True,
        )

        state = await sandbox.reset(config)

        assert state.snapshot_id.startswith("fc-vm-")
        assert sandbox._status == FirecrackerStatus.RUNNING
        assert sandbox._vm_id is not None
        assert sandbox._snapshot is not None

    async def test_execute_in_running_vm(self):
        """Test executing code in running VM."""
        sandbox = FirecrackerSandbox()

        await sandbox.reset(SandboxConfig())

        result = await sandbox.execute("print('Hello, Firecracker!')")

        assert result.success is True
        assert "Firecracker VM" in result.output
        assert result.duration_ms is not None

    async def test_execute_without_reset_raises_error(self):
        """Test that execute fails without calling reset first."""
        sandbox = FirecrackerSandbox()

        with pytest.raises(SandboxError, match="VM not running"):
            await sandbox.execute("print('test')")

    async def test_validate_isolation(self):
        """Test isolation validation."""
        sandbox = FirecrackerSandbox()

        await sandbox.reset(SandboxConfig())

        isolation = await sandbox.validate_isolation()

        assert isolation["process_isolation"] is True
        assert isolation["filesystem_isolation"] is True
        assert isolation["hardware_isolation"] is True
        assert isolation["kernel_isolation"] is True

    async def test_create_snapshot(self):
        """Test creating VM snapshot."""
        sandbox = FirecrackerSandbox()

        await sandbox.reset(SandboxConfig())

        snapshot = await sandbox.create_snapshot("/tmp/snapshot")

        assert snapshot.snapshot_path == "/tmp/snapshot"
        assert snapshot.state == FirecrackerStatus.RUNNING
        assert sandbox._snapshot is snapshot

    async def test_restore_from_snapshot(self):
        """Test restoring VM from snapshot."""
        sandbox = FirecrackerSandbox()

        await sandbox.reset(SandboxConfig())

        # Create snapshot
        snapshot = await sandbox.create_snapshot("/tmp/snapshot")

        # Mark snapshot as saved
        snapshot.state = FirecrackerStatus.PAUSED

        # Create new sandbox and restore
        new_sandbox = FirecrackerSandbox()
        state = await new_sandbox.restore_from_snapshot(snapshot)

        assert state.snapshot_id.startswith("fc-vm-restored-")
        assert new_sandbox._status == FirecrackerStatus.PAUSED

    async def test_restore_invalid_snapshot_raises_error(self):
        """Test that restoring invalid snapshot raises error."""
        sandbox = FirecrackerSandbox()

        snapshot = VMSnapshot(
            vm_id="invalid",
            snapshot_path="/invalid/path",
            memory_path="/invalid/mem",
            state=FirecrackerStatus.RUNNING,
            is_valid=False,
        )

        with pytest.raises(SandboxError, match="Invalid snapshot"):
            await sandbox.restore_from_snapshot(snapshot)

    async def test_get_metrics(self):
        """Test getting VM metrics."""
        sandbox = FirecrackerSandbox()

        await sandbox.reset(SandboxConfig(
            memory_limit_mb=1024,
        ))

        metrics = await sandbox.get_metrics()

        assert "vm_id" in metrics
        assert "status" in metrics
        assert metrics["cpu_seconds_user"] >= 0
        assert metrics["cpu_seconds_system"] >= 0

    async def test_cleanup_stops_vm(self):
        """Test that cleanup stops the VM."""
        sandbox = FirecrackerSandbox()

        await sandbox.reset(SandboxConfig())
        assert sandbox._status == FirecrackerStatus.RUNNING

        await sandbox.cleanup()

        assert sandbox._status == FirecrackerStatus.STOPPED
        assert sandbox._vm_id is None

    async def test_cleanup_when_stopped_is_noop(self):
        """Test that cleanup when stopped is safe."""
        sandbox = FirecrackerSandbox()

        # Should not raise error
        await sandbox.cleanup()

        assert sandbox._status == FirecrackerStatus.STOPPED


@pytest.mark.asyncio
class TestVMSnapshot:
    """Test VM snapshot dataclass."""

    async def test_default_values(self):
        """Test default snapshot values."""
        snapshot = VMSnapshot(
            vm_id="vm-123",
            snapshot_path="/snapshot/path",
            memory_path="/memory/path",
            state=FirecrackerStatus.RUNNING,
        )

        assert snapshot.vm_id == "vm-123"
        assert snapshot.snapshot_path == "/snapshot/path"
        assert snapshot.state == FirecrackerStatus.RUNNING
        assert snapshot.is_valid is True

    async def test_with_custom_metadata(self):
        """Test snapshot with custom fields."""
        snapshot = VMSnapshot(
            vm_id="vm-456",
            snapshot_path="/path",
            memory_path="/mem",
            state=FirecrackerStatus.PAUSED,
            is_valid=False,
        )

        assert snapshot.vm_id == "vm-456"
        assert snapshot.is_valid is False
        assert snapshot.state == FirecrackerStatus.PAUSED


@pytest.mark.asyncio
class TestFirecrackerPool:
    """Test Firecracker VM pool."""

    async def test_initialization(self):
        """Test pool initialization."""
        pool = FirecrackerPool(pool_size=3)

        assert pool.pool_size == 3
        assert len(pool._pool) == 0
        assert len(pool._available) == 0

    async def test_initialize_creates_vms(self):
        """Test that initialize creates VMs."""
        pool = FirecrackerPool(pool_size=3)

        await pool.initialize(SandboxConfig())

        assert len(pool._pool) == 3
        assert len(pool._available) == 3

    async def test_acquire_from_pool(self):
        """Test acquiring VM from pool."""
        pool = FirecrackerPool(pool_size=3)

        await pool.initialize(SandboxConfig())

        vm = await pool.acquire(SandboxConfig())

        assert vm is not None
        assert len(pool._available) == 2

    async def test_release_to_pool(self):
        """Test releasing VM back to pool."""
        pool = FirecrackerPool(pool_size=3)

        await pool.initialize(SandboxConfig())

        vm = await pool.acquire(SandboxConfig())
        assert len(pool._available) == 2

        await pool.release(vm)
        assert len(pool._available) == 3

    async def test_acquire_when_pool_exhausted(self):
        """Test acquiring VM when pool is exhausted."""
        pool = FirecrackerPool(pool_size=2)

        await pool.initialize(SandboxConfig())

        # Acquire all VMs
        vm1 = await pool.acquire(SandboxConfig())
        vm2 = await pool.acquire(SandboxConfig())

        assert len(pool._available) == 0

        # Third acquisition creates new VM
        vm3 = await pool.acquire(SandboxConfig())

        assert vm3 is not None
        assert len(pool._pool) == 3  # Pool grew

    async def test_cleanup_all(self):
        """Test cleaning up all VMs in pool."""
        pool = FirecrackerPool(pool_size=3)

        await pool.initialize(SandboxConfig())

        # Acquire some VMs
        await pool.acquire(SandboxConfig())
        await pool.acquire(SandboxConfig())

        await pool.cleanup_all()

        assert len(pool._pool) == 0
        assert len(pool._available) == 0

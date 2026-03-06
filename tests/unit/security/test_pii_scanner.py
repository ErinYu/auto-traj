"""Tests for PII/Secret scanning pipeline."""

import pytest
from datetime import datetime

from auto_traj.security.pii_scanner import (
    SensitivityLevel,
    DataLeak,
    ScanResult,
    PIIPattern,
    SecretPattern,
    PIISecretScanner,
    TrajectoryDataScanner,
)


class TestPIIPattern:
    """Test PII pattern constants."""

    def test_email_pattern(self):
        """Test email pattern."""
        assert PIIPattern.EMAIL
        assert '@' in PIIPattern.EMAIL

    def test_ssn_pattern(self):
        """Test SSN pattern."""
        assert PIIPattern.SSN_US
        assert '-' in PIIPattern.SSN_US

    def test_credit_card_pattern(self):
        """Test credit card pattern."""
        assert PIIPattern.CREDIT_CARD
        assert 'd{4}' in PIIPattern.CREDIT_CARD


@pytest.mark.asyncio
class TestPIISecretScanner:
    """Test PII/Secret scanner."""

    async def test_initialization(self):
        """Test scanner initialization."""
        scanner = PIISecretScanner()

        assert scanner._pii_patterns
        assert scanner._secret_patterns

    async def test_scan_email_detection(self):
        """Test email detection."""
        scanner = PIISecretScanner()

        result = scanner.scan_text(
            "Contact us at user@example.com for support",
            location="test",
            check_secrets=False,
        )

        assert result.is_clean is False
        assert len(result.leaks) == 1
        assert result.leaks[0].leak_type == "email"

    async def test_scan_multiple_pii(self):
        """Test detecting multiple PII types."""
        scanner = PIISecretScanner()

        text = """
        Email: user@example.com
        SSN: 123-45-6789
        Credit Card: 4111-1111-1111-1111
        Phone: 555-123-4567
        """

        result = scanner.scan_text(text, location="test", check_secrets=False)

        assert result.is_clean is False
        assert len(result.leaks) == 4

        leak_types = {leak.leak_type for leak in result.leaks}
        assert "email" in leak_types
        assert "ssn" in leak_types
        assert "credit_card" in leak_types
        assert "phone_us" in leak_types

    async def test_scan_aws_access_key(self):
        """Test AWS access key detection."""
        scanner = PIISecretScanner()

        result = scanner.scan_text(
            "AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE",
            location="env",
            check_pii=False,
        )

        assert result.is_clean is False
        assert result.leaks[0].leak_type == "aws_access_key"
        assert result.leaks[0].sensitivity == SensitivityLevel.HIGH

    async def test_scan_github_token(self):
        """Test GitHub token detection."""
        scanner = PIISecretScanner()

        result = scanner.scan_text(
            "token: ghp_1234567890abcdefghijklmnOPQRSTUVwxyz",
            location="config",
            check_pii=False,
        )

        assert result.is_clean is False
        assert result.leaks[0].leak_type == "github_token"

    async def test_scan_clean_text(self):
        """Test scanning clean text."""
        scanner = PIISecretScanner()

        result = scanner.scan_text(
            "No sensitive data here, just regular text.",
            location="test",
        )

        assert result.is_clean is True
        assert len(result.leaks) == 0

    async def test_redact_text(self):
        """Test redacting text."""
        scanner = PIISecretScanner()

        original = "Email: user@example.com, Key: AKIAIOSFODNN7EXAMPLE"
        redacted = scanner.redact_text(original)

        assert "user@example.com" not in redacted
        assert "AKIAIOSFODNN7EXAMPLE" not in redacted
        assert "[REDACTED]" in redacted

    async def test_redact_dict(self):
        """Test redacting dictionary values."""
        scanner = PIISecretScanner()

        data = {
            "user_email": "admin@example.com",
            "api_key": "sk_test_51Hdabcdefghijklmnopqrstuvwx12345",
            "normal_value": "keep this",
        }

        redacted = scanner.redact_dict(data)

        assert redacted["user_email"] != "admin@example.com"
        assert redacted["api_key"] != "sk_test_51Hdabcdefghijklmnopqrstuvwx12345"
        assert redacted["normal_value"] == "keep this"

    async def test_scan_dict_nested(self):
        """Test scanning nested dictionary."""
        scanner = PIISecretScanner()

        data = {
            "user": {
                "email": "user@example.com",
                "profile": {
                    "phone": "555-123-4567",
                }
            }
        }

        result = scanner.scan_dict(data, location="data")

        assert result.is_clean is False
        assert len(result.leaks) == 2


@pytest.mark.asyncio
class TestTrajectoryDataScanner:
    """Test trajectory data scanner."""

    async def test_initialization(self):
        """Test scanner initialization."""
        scanner = TrajectoryDataScanner()

        assert scanner._scanner is not None

    async def test_scan_trajectory_dict(self):
        """Test scanning trajectory dict."""
        scanner = TrajectoryDataScanner()

        trajectory_dict = {
            "agent_id": "test-agent",
            "task_description": "Email user@example.com for info",
            "steps": [
                {
                    "step_id": 1,
                    "action_content": "Call user@example.com",
                    "observation_content": "Done",
                }
            ],
        }

        result = scanner.scan_trajectory_dict(trajectory_dict)

        assert result.is_clean is False
        # Should detect 2 email occurrences
        email_leaks = [l for l in result.leaks if l.leak_type == "email"]
        assert len(email_leaks) >= 1

    async def test_redact_trajectory_dict(self):
        """Test redacting trajectory dict."""
        scanner = TrajectoryDataScanner()

        trajectory_dict = {
            "agent_id": "test-agent",
            "task_description": "Email user@example.com",
            "steps": [
                {
                    "step_id": 1,
                    "action_content": "API key: AKIAIOSFODNN7EXAMPLE",
                    "observation_content": "Success",
                }
            ],
        }

        redacted = scanner.redact_trajectory_dict(trajectory_dict)

        # Check redaction happened
        assert "AKIAIOSFODNN7EXAMPLE" not in str(redacted)
        assert "user@example.com" not in str(redacted)

    async def test_is_safe_to_export(self):
        """Test safety check for export."""
        scanner = TrajectoryDataScanner()

        # Create mock trajectory object
        class MockTrajectory:
            def model_dump(self):
                return {
                    "agent_id": "test-agent",
                    "task_description": "Safe task",
                    "steps": [],
                }

        trajectory = MockTrajectory()

        # Safe trajectory
        is_safe, result = scanner.is_safe_to_export(trajectory)

        assert is_safe is True
        assert result.is_clean is True

    async def test_is_safe_to_export_with_secrets(self):
        """Test safety check with secrets."""
        scanner = TrajectoryDataScanner()

        class MockTrajectory:
            def model_dump(self):
                return {
                    "agent_id": "test-agent",
                    "task_description": "Task with secret",
                    "steps": [
                        {
                            "step_id": 1,
                            "action_content": "Key: AKIAIOSFODNN7EXAMPLE",
                        }
                    ],
                }

        trajectory = MockTrajectory()

        is_safe, result = scanner.is_safe_to_export(trajectory)

        assert is_safe is False  # Has AWS access key
        assert result.is_clean is False


@pytest.mark.asyncio
class TestSensitivityLevel:
    """Test sensitivity level enum."""

    async def test_sensitivity_levels(self):
        """Test all sensitivity levels exist."""
        levels = [
            SensitivityLevel.PUBLIC,
            SensitivityLevel.LOW,
            SensitivityLevel.MEDIUM,
            SensitivityLevel.HIGH,
            SensitivityLevel.CRITICAL,
        ]

        assert len(levels) == 5


@pytest.mark.asyncio
class TestDataLeak:
    """Test DataLeak dataclass."""

    async def test_create_data_leak(self):
        """Test creating data leak."""
        leak = DataLeak(
            leak_type="email",
            value="user@example.com",
            sensitivity=SensitivityLevel.MEDIUM,
            location="test_file",
        )

        assert leak.leak_type == "email"
        assert leak.sensitivity == SensitivityLevel.MEDIUM
        assert leak.location == "test_file"


@pytest.mark.asyncio
class TestScanResult:
    """Test scan result dataclass."""

    async def test_scan_result_summary(self):
        """Test getting leak summary."""
        leaks = [
            DataLeak("email", "x@y.com", SensitivityLevel.MEDIUM, "loc1"),
            DataLeak("email", "a@b.com", SensitivityLevel.MEDIUM, "loc2"),
            DataLeak("api_key", "AKIAIOSFODNN7EXAMPLE", SensitivityLevel.HIGH, "loc3"),
        ]

        result = ScanResult(
            is_clean=False,
            leaks=leaks,
        )

        summary = result.get_summary()

        assert summary["email"] == 2
        assert summary["api_key"] == 1

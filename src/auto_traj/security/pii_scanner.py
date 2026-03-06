"""
PII/Secret Scanning Pipeline for trajectory data protection.

Research insights from deepened plan:
- Scan trajectory data for PII (Personally Identifiable Information)
- Detect secrets (API keys, passwords, tokens)
- Data redaction before export/analysis
- TruffleHog integration for secret detection
- Compliance with data privacy regulations (GDPR, CCPA)

Phase 2 capabilities:
- Regex-based PII detection (emails, SSNs, credit cards, phone numbers)
- Secret pattern detection (AWS keys, GitHub tokens, API keys)
- Redaction engine for masking sensitive data
- Scan results logging and alerting
"""

import re
import base64
from typing import Any, Dict, List, Optional, Set, Tuple, Pattern
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime


class SensitivityLevel(str, Enum):
    """Data sensitivity levels."""
    PUBLIC = "public"  # No sensitive data
    LOW = "low"  # Minimal PII
    MEDIUM = "medium"  # Contains PII requiring protection
    HIGH = "high"  # Contains secrets or extensive PII
    CRITICAL = "critical"  # Production secrets, credentials


@dataclass
class DataLeak:
    """Detected sensitive data leak."""
    leak_type: str  # "email", "api_key", "credit_card", etc.
    value: str  # The detected value (masked if critical)
    sensitivity: SensitivityLevel
    location: str  # Where in the data it was found
    line_number: Optional[int] = None
    context: Optional[str] = None  # Surrounding context
    original_value: Optional[str] = None  # Original unmasked value for redaction


@dataclass
class ScanResult:
    """Result of scanning trajectory data."""
    is_clean: bool
    leaks: List[DataLeak]
    scan_time: datetime = field(default_factory=datetime.utcnow)
    total_items_scanned: int = 0

    def get_summary(self) -> Dict[str, int]:
        """Get summary of detected leaks by type."""
        summary = {}
        for leak in self.leaks:
            summary[leak.leak_type] = summary.get(leak.leak_type, 0) + 1
        return summary


class PIIPattern:
    """PII detection pattern."""

    # Common PII patterns
    EMAIL = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    SSN_US = r'\b\d{3}-\d{2}-\d{4}\b'
    SSN_NO_SPACES = r'\b\d{9}\b'  # Requires context validation
    CREDIT_CARD = r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b'
    PHONE_US = r'\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b'
    IP_ADDRESS = r'\b(?:\d{1,3}\.){3}\d{1,3}\b'
    MAC_ADDRESS = r'\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b'

    # International phone numbers (liberal)
    PHONE_INTL = r'\+?[\d\s\-\(\)]{10,}'


class SecretPattern:
    """Secret detection patterns (inspired by TruffleHog)."""

    # API keys and tokens
    AWS_ACCESS_KEY = r'AKIA[0-9A-Z]{16}'
    AWS_SECRET_KEY = r'[0-9a-zA-Z/+]{40}'
    GITHUB_TOKEN = r'ghp_[a-zA-Z0-9]{36}'
    GITHUB_OAUTH = r'gho_[a-zA-Z0-9]{36}'
    GITHUB_APP = r'(ghu|ghs)_[a-zA-Z0-9]{36}'
    SLACK_TOKEN = r'xox[p|b|ap]-[0-9]{12}-[0-9]{12}-[0-9]{24}'
    SLACK_WEBHOOK = r'https://hooks\.slack\.com/services/[A-Z0-9]{8,}/[A-Za-z0-9]{8}'

    # Database credentials
    MONGODB_URI = r'mongodb://[^:]+:[^@]+@[^:]+:\d+'
    POSTGRES_URI = r'postgres://[^:]+:[^@]+@[^:]+:\d+'
    MYSQL_URI = r'mysql://[^:]+:[^@]+@[^:]+:\d+'

    # API keys
    GOOGLE_API_KEY = r'AIza[A-Za-z0-9\-_]{35}'
    OPENAI_API_KEY = r'sk-[a-zA-Z0-9]{48}'
    STRIPE_KEY = r'sk_(live|test)_[a-zA-Z0-9]{24,}'

    # JWT tokens
    JWT_TOKEN = r'eyJ[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+'


class PIISecretScanner:
    """
    PII and secret scanner for trajectory data.

    Scans for:
    - PII (emails, SSNs, credit cards, phone numbers)
    - Secrets (API keys, tokens, passwords)
    - Credentials (database URIs, access keys)
    """

    def __init__(self):
        self._pii_patterns: Dict[str, Pattern] = {}
        self._secret_patterns: Dict[str, Pattern] = {}
        self._compile_patterns()

    def _compile_patterns(self) -> None:
        """Compile regex patterns for performance."""
        # PII patterns
        self._pii_patterns = {
            "email": re.compile(PIIPattern.EMAIL, re.IGNORECASE),
            "ssn": re.compile(PIIPattern.SSN_US),
            "credit_card": re.compile(PIIPattern.CREDIT_CARD),
            "phone_us": re.compile(PIIPattern.PHONE_US),
            "ip_address": re.compile(PIIPattern.IP_ADDRESS),
            "mac_address": re.compile(PIIPattern.MAC_ADDRESS),
        }

        # Secret patterns
        self._secret_patterns = {
            "aws_access_key": re.compile(SecretPattern.AWS_ACCESS_KEY),
            "aws_secret_key": re.compile(SecretPattern.AWS_SECRET_KEY),
            "github_token": re.compile(SecretPattern.GITHUB_TOKEN),
            "github_oauth": re.compile(SecretPattern.GITHUB_OAUTH),
            "github_app": re.compile(SecretPattern.GITHUB_APP),
            "slack_token": re.compile(SecretPattern.SLACK_TOKEN),
            "slack_webhook": re.compile(SecretPattern.SLACK_WEBHOOK),
            "mongodb_uri": re.compile(SecretPattern.MONGODB_URI),
            "postgres_uri": re.compile(SecretPattern.POSTGRES_URI),
            "mysql_uri": re.compile(SecretPattern.MYSQL_URI),
            "google_api_key": re.compile(SecretPattern.GOOGLE_API_KEY),
            "openai_api_key": re.compile(SecretPattern.OPENAI_API_KEY),
            "stripe_key": re.compile(SecretPattern.STRIPE_KEY),
            "jwt_token": re.compile(SecretPattern.JWT_TOKEN),
        }

    def scan_text(
        self,
        text: str,
        location: str = "unknown",
        check_secrets: bool = True,
        check_pii: bool = True,
    ) -> ScanResult:
        """
        Scan text for PII and secrets.

        Args:
            text: Text to scan
            location: Description of where the text came from
            check_secrets: Whether to check for secrets
            check_pii: Whether to check for PII

        Returns:
            ScanResult with detected leaks
        """
        leaks = []
        total_items = 0

        if check_pii:
            for leak_type, pattern in self._pii_patterns.items():
                matches = pattern.finditer(text)
                for match in matches:
                    original_value = match.group()
                    # Mask sensitive value
                    value = self._mask_value(original_value, leak_type)

                    # Get context
                    start = max(0, match.start() - 20)
                    end = min(len(text), match.end() + 20)
                    context = text[start:end]

                    leaks.append(DataLeak(
                        leak_type=leak_type,
                        value=value,
                        sensitivity=SensitivityLevel.MEDIUM,
                        location=location,
                        context=context,
                        original_value=original_value,
                    ))
                    total_items += 1

        if check_secrets:
            for leak_type, pattern in self._secret_patterns.items():
                matches = pattern.finditer(text)
                for match in matches:
                    original_value = match.group()
                    # Completely mask secrets
                    value = self._mask_secret(original_value)

                    # Get context
                    start = max(0, match.start() - 10)
                    end = min(len(text), match.end() + 10)
                    context = text[start:end]

                    # Determine sensitivity based on secret type
                    sensitivity = self._get_secret_sensitivity(leak_type)

                    leaks.append(DataLeak(
                        leak_type=leak_type,
                        value=value,
                        sensitivity=sensitivity,
                        location=location,
                        context=context,
                        original_value=original_value,
                    ))
                    total_items += 1

        return ScanResult(
            is_clean=len(leaks) == 0,
            leaks=leaks,
            total_items_scanned=total_items,
        )

    def scan_dict(
        self,
        data: Dict[str, Any],
        location: str = "dict",
        **kwargs
    ) -> ScanResult:
        """Scan dictionary values for PII/secrets."""
        all_leaks = []
        total_items = 0

        for key, value in data.items():
            if isinstance(value, str):
                result = self.scan_text(
                    value,
                    location=f"{location}.{key}",
                    **kwargs
                )
                all_leaks.extend(result.leaks)
                total_items += result.total_items_scanned
            elif isinstance(value, dict):
                result = self.scan_dict(
                    value,
                    location=f"{location}.{key}",
                    **kwargs
                )
                all_leaks.extend(result.leaks)
                total_items += result.total_items_scanned
            elif isinstance(value, list):
                for i, item in enumerate(value):
                    if isinstance(item, str):
                        result = self.scan_text(
                            item,
                            location=f"{location}.{key}[{i}]",
                            **kwargs
                        )
                        all_leaks.extend(result.leaks)
                        total_items += result.total_items_scanned

        return ScanResult(
            is_clean=len(all_leaks) == 0,
            leaks=all_leaks,
            total_items_scanned=total_items,
        )

    def redact_text(
        self,
        text: str,
        replacement: str = "[REDACTED]",
    ) -> str:
        """
        Redact all detected PII/secrets from text.

        Args:
            text: Text to redact
            replacement: Replacement string

        Returns:
            Redacted text
        """
        result = self.scan_text(text, check_secrets=True, check_pii=True)

        redacted = text
        for leak in result.leaks:
            # Use original_value for finding and replacing
            original = leak.original_value if leak.original_value else leak.value
            # Escape special regex characters and replace
            pattern = re.compile(re.escape(original))
            redacted = pattern.sub(replacement, redacted)

        return redacted

    def redact_dict(
        self,
        data: Dict[str, Any],
        **kwargs
    ) -> Dict[str, Any]:
        """Redact PII/secrets from dictionary values recursively."""
        redacted = {}

        for key, value in data.items():
            if isinstance(value, str):
                redacted[key] = self.redact_text(value, **kwargs)
            elif isinstance(value, dict):
                redacted[key] = self.redact_dict(value, **kwargs)
            elif isinstance(value, list):
                redacted[key] = [
                    self.redact_text(item, **kwargs) if isinstance(item, str)
                    else self.redact_dict(item, **kwargs) if isinstance(item, dict)
                    else item
                    for item in value
                ]
            else:
                redacted[key] = value

        return redacted

    def _mask_value(self, value: str, leak_type: str) -> str:
        """Mask PII value while preserving format."""
        if leak_type == "email":
            # Show first char and domain
            at_index = value.find('@')
            if at_index > 0:
                return value[0] + '*' * (at_index - 1) + '@' + value[at_index + 1:].split('.')[0] + '.***'
            return '*' * len(value)
        elif leak_type == "ssn":
            # Show last 4 digits
            return '***-**-' + value[-4:]
        elif leak_type == "credit_card":
            # Show last 4 digits
            return '*' * 12 + value[-4:]
        else:
            # Default masking
            return value[:2] + '*' * (len(value) - 4) + value[-2:]

    def _mask_secret(self, value: str) -> str:
        """Completely mask secret value."""
        return '*' * min(len(value), 8) + '...'

    def _get_secret_sensitivity(self, leak_type: str) -> SensitivityLevel:
        """Get sensitivity level for secret type."""
        high_secrets = {
            "aws_access_key", "aws_secret_key",
            "github_token", "github_oauth", "github_app",
            "google_api_key", "openai_api_key",
            "stripe_key", "slack_token",
        }

        critical_secrets = {
            "mongodb_uri", "postgres_uri", "mysql_uri",
        }

        if leak_type in critical_secrets:
            return SensitivityLevel.CRITICAL
        elif leak_type in high_secrets:
            return SensitivityLevel.HIGH
        else:
            return SensitivityLevel.MEDIUM


class TrajectoryDataScanner:
    """
    Scan trajectory data for PII/secrets before export.

    Integrates with trajectory storage and export pipeline.
    """

    def __init__(self):
        self._scanner = PIISecretScanner()

    def scan_trajectory(self, trajectory: Any) -> ScanResult:
        """
        Scan complete trajectory for PII/secrets.

        Args:
            trajectory: ATIFTrajectory object

        Returns:
            ScanResult with all detected leaks
        """
        # Convert trajectory to dict
        trajectory_dict = trajectory.model_dump()

        return self.scan_trajectory_dict(trajectory_dict)

    def scan_trajectory_dict(
        self,
        trajectory_dict: Dict[str, Any],
    ) -> ScanResult:
        """Scan trajectory dict for PII/secrets."""
        all_leaks = []
        total_items = 0

        # Scan metadata
        metadata_fields = [
            "agent_id", "task_description", "environment_type",
        ]

        for field in metadata_fields:
            if field in trajectory_dict:
                value = trajectory_dict[field]
                if isinstance(value, str):
                    result = self._scanner.scan_text(
                        value,
                        location=f"metadata.{field}",
                    )
                    all_leaks.extend(result.leaks)
                    total_items += result.total_items_scanned

        # Scan steps
        for step in trajectory_dict.get("steps", []):
            # Scan action content
            if "action_content" in step:
                result = self._scanner.scan_text(
                    step["action_content"],
                    location=f"step.{step.get('step_id', '?')}.action_content",
                )
                all_leaks.extend(result.leaks)
                total_items += result.total_items_scanned

            # Scan observation content
            if "observation_content" in step:
                result = self._scanner.scan_text(
                    step["observation_content"],
                    location=f"step.{step.get('step_id', '?')}.observation_content",
                )
                all_leaks.extend(result.leaks)
                total_items += result.total_items_scanned

            # Scan parameters
            if "action_parameters" in step:
                result = self._scanner.scan_dict(
                    step["action_parameters"],
                    location=f"step.{step.get('step_id', '?')}.action_parameters",
                )
                all_leaks.extend(result.leaks)
                total_items += result.total_items_scanned

        return ScanResult(
            is_clean=len(all_leaks) == 0,
            leaks=all_leaks,
            total_items_scanned=total_items,
        )

    def redact_trajectory_dict(
        self,
        trajectory_dict: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Redact PII/secrets from trajectory dict."""
        return self._scanner.redact_dict(trajectory_dict)

    def is_safe_to_export(self, trajectory: Any) -> Tuple[bool, ScanResult]:
        """
        Check if trajectory is safe to export.

        Returns:
            Tuple of (is_safe, scan_result)
        """
        result = self.scan_trajectory(trajectory)

        # Consider safe if no HIGH or CRITICAL sensitivity leaks
        has_sensitive_leaks = any(
            leak.sensitivity in (SensitivityLevel.HIGH, SensitivityLevel.CRITICAL)
            for leak in result.leaks
        )

        return (not has_sensitive_leaks, result)

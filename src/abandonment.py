"""Abandonment detection logic for Lab Result Guardian."""

from datetime import datetime, timedelta
from typing import Optional

from src.config import get_config, TimeoutConfig
from src.models import LabResult, LabResultState, UrgencyLevel


class AbandonmentDetector:
    """Detects abandoned lab results based on urgency-dependent timeouts."""

    def __init__(self, timeout_config: Optional[TimeoutConfig] = None):
        """Initialize the detector with timeout configuration.

        Args:
            timeout_config: Timeout thresholds per urgency level.
                           If None, uses config from get_config().
        """
        if timeout_config is None:
            timeout_config = get_config().timeout
        self._timeouts = timeout_config

    def get_timeout_minutes(self, urgency: UrgencyLevel) -> int:
        """Get timeout in minutes for a given urgency level.

        Args:
            urgency: The urgency level.

        Returns:
            Timeout in minutes.
        """
        return getattr(self._timeouts, urgency.name, 120)

    def get_time_since_published(self, result: LabResult, now: Optional[datetime] = None) -> timedelta:
        """Calculate time elapsed since result was published.

        Args:
            result: The lab result to check.
            now: Reference time for calculation. Defaults to current time.

        Returns:
            Time elapsed since publication.
        """
        if now is None:
            now = datetime.now()
        return now - result.published_at

    def get_abandonment_age(self, result: LabResult, now: Optional[datetime] = None) -> Optional[timedelta]:
        """Get the age of abandonment for an abandoned result.

        Args:
            result: The lab result to check.
            now: Reference time for calculation. Defaults to current time.

        Returns:
            Time beyond the timeout threshold, or None if not abandoned.
        """
        if not self.is_abandoned(result, now):
            return None

        timeout = timedelta(minutes=self.get_timeout_minutes(result.urgency))
        elapsed = self.get_time_since_published(result, now)
        return elapsed - timeout

    def is_abandoned(self, result: LabResult, now: Optional[datetime] = None) -> bool:
        """Check if a single result is abandoned.

        A result is considered abandoned if:
        1. It is in PUBLISHED state (not yet acknowledged)
        2. Time since publication exceeds the urgency-dependent timeout

        Args:
            result: The lab result to check.
            now: Reference time for calculation. Defaults to current time.

        Returns:
            True if the result is abandoned, False otherwise.
        """
        # Only PUBLISHED results can be abandoned
        if result.status != LabResultState.PUBLISHED:
            return False

        timeout_minutes = self.get_timeout_minutes(result.urgency)
        timeout_delta = timedelta(minutes=timeout_minutes)
        elapsed = self.get_time_since_published(result, now)

        return elapsed > timeout_delta

    def check_abandonment(
        self,
        results: list[LabResult],
        now: Optional[datetime] = None
    ) -> list[LabResult]:
        """Find all abandoned lab results.

        Args:
            results: List of lab results to check.
            now: Reference time for calculation. Defaults to current time.

        Returns:
            List of abandoned lab results.
        """
        return [r for r in results if self.is_abandoned(r, now)]

    def get_abandonment_summary(
        self,
        results: list[LabResult],
        now: Optional[datetime] = None
    ) -> dict[str, list[LabResult]]:
        """Group abandoned results by urgency level.

        Args:
            results: List of lab results to check.
            now: Reference time for calculation. Defaults to current time.

        Returns:
            Dictionary mapping urgency level names to lists of abandoned results.
        """
        abandoned = self.check_abandonment(results, now)
        summary: dict[str, list[LabResult]] = {}
        for result in abandoned:
            urgency_name = result.urgency.name
            if urgency_name not in summary:
                summary[urgency_name] = []
            summary[urgency_name].append(result)
        return summary

"""Unit tests for abandonment detection logic."""

import pytest
from datetime import datetime, timedelta

from src.abandonment import AbandonmentDetector
from src.config import TimeoutConfig
from src.models import LabResult, LabResultState, UrgencyLevel


def make_result(
    urgency: UrgencyLevel,
    status: LabResultState = LabResultState.PUBLISHED,
    minutes_ago: int = 0
) -> LabResult:
    """Helper to create a lab result for testing."""
    return LabResult(
        id=f"test-{urgency.name.lower()}",
        patient_id="P001",
        test_name="Test",
        value=10.0,
        unit="mg/dL",
        ref_low=5.0,
        ref_high=15.0,
        urgency=urgency,
        ordering_provider="Dr. Smith",
        responsible_provider="Dr. Jones",
        status=status,
        published_at=datetime.now() - timedelta(minutes=minutes_ago)
    )


class TestAbandonmentDetector:
    """Tests for AbandonmentDetector class."""

    def test_get_timeout_minutes_critical(self):
        """CRITICAL urgency should have 15 minute timeout."""
        config = TimeoutConfig()
        detector = AbandonmentDetector(config)
        assert detector.get_timeout_minutes(UrgencyLevel.CRITICAL) == 15

    def test_get_timeout_minutes_high(self):
        """HIGH urgency should have 30 minute timeout."""
        config = TimeoutConfig()
        detector = AbandonmentDetector(config)
        assert detector.get_timeout_minutes(UrgencyLevel.HIGH) == 30

    def test_get_timeout_minutes_medium(self):
        """MEDIUM urgency should have 60 minute timeout."""
        config = TimeoutConfig()
        detector = AbandonmentDetector(config)
        assert detector.get_timeout_minutes(UrgencyLevel.MEDIUM) == 60

    def test_get_timeout_minutes_low(self):
        """LOW urgency should have 120 minute timeout."""
        config = TimeoutConfig()
        detector = AbandonmentDetector(config)
        assert detector.get_timeout_minutes(UrgencyLevel.LOW) == 120

    def test_is_abandoned_critical_within_timeout(self):
        """CRITICAL result within 15 minutes should not be abandoned."""
        result = make_result(UrgencyLevel.CRITICAL, minutes_ago=10)
        detector = AbandonmentDetector()
        assert detector.is_abandoned(result) is False

    def test_is_abandoned_critical_exceeds_timeout(self):
        """CRITICAL result after 15+ minutes should be abandoned."""
        result = make_result(UrgencyLevel.CRITICAL, minutes_ago=20)
        detector = AbandonmentDetector()
        assert detector.is_abandoned(result) is True

    def test_is_abandoned_high_exceeds_timeout(self):
        """HIGH result after 30+ minutes should be abandoned."""
        result = make_result(UrgencyLevel.HIGH, minutes_ago=35)
        detector = AbandonmentDetector()
        assert detector.is_abandoned(result) is True

    def test_is_abandoned_medium_exceeds_timeout(self):
        """MEDIUM result after 60+ minutes should be abandoned."""
        result = make_result(UrgencyLevel.MEDIUM, minutes_ago=65)
        detector = AbandonmentDetector()
        assert detector.is_abandoned(result) is True

    def test_is_abandoned_low_exceeds_timeout(self):
        """LOW result after 120+ minutes should be abandoned."""
        result = make_result(UrgencyLevel.LOW, minutes_ago=125)
        detector = AbandonmentDetector()
        assert detector.is_abandoned(result) is True

    def test_is_abandoned_acknowledged_not_abandoned(self):
        """ACKNOWLEDGED result should never be considered abandoned."""
        result = make_result(UrgencyLevel.CRITICAL, status=LabResultState.ACKNOWLEDGED, minutes_ago=60)
        detector = AbandonmentDetector()
        assert detector.is_abandoned(result) is False

    def test_is_abandoned_actioned_not_abandoned(self):
        """ACTIONED result should never be considered abandoned."""
        result = make_result(UrgencyLevel.CRITICAL, status=LabResultState.ACTIONED, minutes_ago=60)
        detector = AbandonmentDetector()
        assert detector.is_abandoned(result) is False

    def test_is_abandoned_resolved_not_abandoned(self):
        """RESOLVED result should never be considered abandoned."""
        result = make_result(UrgencyLevel.CRITICAL, status=LabResultState.RESOLVED, minutes_ago=60)
        detector = AbandonmentDetector()
        assert detector.is_abandoned(result) is False

    def test_is_abandoned_escalated_not_abandoned(self):
        """ESCALATED result should never be considered abandoned."""
        result = make_result(UrgencyLevel.CRITICAL, status=LabResultState.ESCALATED, minutes_ago=60)
        detector = AbandonmentDetector()
        assert detector.is_abandoned(result) is False

    def test_check_abandonment_mixed_results(self):
        """check_abandonment should return only abandoned results."""
        results = [
            make_result(UrgencyLevel.CRITICAL, minutes_ago=20),  # abandoned
            make_result(UrgencyLevel.HIGH, minutes_ago=10),       # not abandoned
            make_result(UrgencyLevel.MEDIUM, minutes_ago=65),    # abandoned
            make_result(UrgencyLevel.LOW, minutes_ago=125),       # abandoned
            make_result(UrgencyLevel.CRITICAL, status=LabResultState.ACKNOWLEDGED, minutes_ago=60),  # not abandoned
        ]
        detector = AbandonmentDetector()
        abandoned = detector.check_abandonment(results)
        assert len(abandoned) == 3

    def test_check_abandonment_empty_list(self):
        """check_abandonment with empty list should return empty list."""
        detector = AbandonmentDetector()
        abandoned = detector.check_abandonment([])
        assert abandoned == []

    def test_check_abandonment_no_abandoned(self):
        """check_abandonment when no results are abandoned."""
        results = [
            make_result(UrgencyLevel.CRITICAL, minutes_ago=10),
            make_result(UrgencyLevel.HIGH, minutes_ago=20),
        ]
        detector = AbandonmentDetector()
        abandoned = detector.check_abandonment(results)
        assert abandoned == []

    def test_get_abandonment_age_not_abandoned(self):
        """get_abandonment_age should return None for non-abandoned result."""
        result = make_result(UrgencyLevel.CRITICAL, minutes_ago=10)
        detector = AbandonmentDetector()
        age = detector.get_abandonment_age(result)
        assert age is None

    def test_get_abandonment_age_abandoned(self):
        """get_abandonment_age should return correct age beyond timeout."""
        result = make_result(UrgencyLevel.CRITICAL, minutes_ago=25)
        detector = AbandonmentDetector()
        age = detector.get_abandonment_age(result)
        assert age is not None
        # 25 minutes - 15 minute timeout = 10 minutes beyond
        assert age.total_seconds() >= 590  # approximately 10 minutes

    def test_get_abandonment_summary(self):
        """get_abandonment_summary should group results by urgency."""
        results = [
            make_result(UrgencyLevel.CRITICAL, minutes_ago=20),
            make_result(UrgencyLevel.CRITICAL, minutes_ago=30),
            make_result(UrgencyLevel.HIGH, minutes_ago=35),
            make_result(UrgencyLevel.MEDIUM, minutes_ago=65),
        ]
        detector = AbandonmentDetector()
        summary = detector.get_abandonment_summary(results)
        assert len(summary["CRITICAL"]) == 2
        assert len(summary["HIGH"]) == 1
        assert len(summary["MEDIUM"]) == 1

    def test_get_time_since_published(self):
        """get_time_since_published should return correct timedelta."""
        result = make_result(UrgencyLevel.CRITICAL, minutes_ago=30)
        detector = AbandonmentDetector()
        elapsed = detector.get_time_since_published(result)
        # Should be approximately 30 minutes
        assert elapsed.total_seconds() >= 1790  # ~30 minutes
        assert elapsed.total_seconds() <= 1810  # ~30 minutes

    def test_custom_timeout_config(self):
        """Should use custom timeout configuration when provided."""
        config = TimeoutConfig(CRITICAL=5, HIGH=10, MEDIUM=20, LOW=30)
        detector = AbandonmentDetector(config)
        assert detector.get_timeout_minutes(UrgencyLevel.CRITICAL) == 5
        assert detector.get_timeout_minutes(UrgencyLevel.HIGH) == 10
        assert detector.get_timeout_minutes(UrgencyLevel.MEDIUM) == 20
        assert detector.get_timeout_minutes(UrgencyLevel.LOW) == 30

    def test_is_abandoned_boundary_condition(self):
        """Test exact boundary - just at timeout should not be abandoned."""
        result = make_result(UrgencyLevel.CRITICAL, minutes_ago=15)
        detector = AbandonmentDetector()
        # Exactly at timeout should not be abandoned (must exceed)
        assert detector.is_abandoned(result) is False

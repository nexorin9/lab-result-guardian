"""Unit tests for Lab Result State Machine."""

from datetime import datetime, timedelta
import pytest

from src.models import LabResult, LabResultState, UrgencyLevel
from src.state_machine import LabResultStateMachine, TransitionError, STATE_TRANSITIONS


def create_test_result(
    status: LabResultState = LabResultState.PUBLISHED,
    published_at: datetime = None
) -> LabResult:
    """Create a test lab result with default values."""
    if published_at is None:
        published_at = datetime.now() - timedelta(minutes=30)

    return LabResult(
        id="TEST-001",
        patient_id="P001",
        test_name="Potassium",
        value=6.5,
        unit="mmol/L",
        ref_low=3.5,
        ref_high=5.0,
        urgency=UrgencyLevel.HIGH,
        ordering_provider="Dr. Smith",
        responsible_provider="Dr. Jones",
        status=status,
        published_at=published_at,
    )


class TestStateTransitions:
    """Test valid state transitions."""

    def test_published_to_acknowledged(self):
        """Test PUBLISHED -> ACKNOWLEDGED transition."""
        result = create_test_result(LabResultState.PUBLISHED)
        sm = LabResultStateMachine(result)

        assert sm.can_transition(LabResultState.ACKNOWLEDGED) is True
        assert sm.transition(LabResultState.ACKNOWLEDGED) is True
        assert result.status == LabResultState.ACKNOWLEDGED

    def test_published_to_escalated(self):
        """Test PUBLISHED -> ESCALATED transition."""
        result = create_test_result(LabResultState.PUBLISHED)
        sm = LabResultStateMachine(result)

        assert sm.can_transition(LabResultState.ESCALATED) is True
        assert sm.transition(LabResultState.ESCALATED) is True
        assert result.status == LabResultState.ESCALATED

    def test_acknowledged_to_actioned(self):
        """Test ACKNOWLEDGED -> ACTIONED transition."""
        result = create_test_result(LabResultState.ACKNOWLEDGED)
        sm = LabResultStateMachine(result)

        assert sm.can_transition(LabResultState.ACTIONED) is True
        assert sm.transition(LabResultState.ACTIONED) is True
        assert result.status == LabResultState.ACTIONED

    def test_acknowledged_to_escalated(self):
        """Test ACKNOWLEDGED -> ESCALATED transition."""
        result = create_test_result(LabResultState.ACKNOWLEDGED)
        sm = LabResultStateMachine(result)

        assert sm.can_transition(LabResultState.ESCALATED) is True
        assert sm.transition(LabResultState.ESCALATED) is True
        assert result.status == LabResultState.ESCALATED

    def test_actioned_to_resolved(self):
        """Test ACTIONED -> RESOLVED transition."""
        result = create_test_result(LabResultState.ACTIONED)
        sm = LabResultStateMachine(result)

        assert sm.can_transition(LabResultState.RESOLVED) is True
        assert sm.transition(LabResultState.RESOLVED) is True
        assert result.status == LabResultState.RESOLVED

    def test_escalated_to_acknowledged(self):
        """Test ESCALATED -> ACKNOWLEDGED transition (after intervention)."""
        result = create_test_result(LabResultState.ESCALATED)
        sm = LabResultStateMachine(result)

        assert sm.can_transition(LabResultState.ACKNOWLEDGED) is True
        assert sm.transition(LabResultState.ACKNOWLEDGED) is True
        assert result.status == LabResultState.ACKNOWLEDGED

    def test_escalated_to_actioned(self):
        """Test ESCALATED -> ACTIONED transition."""
        result = create_test_result(LabResultState.ESCALATED)
        sm = LabResultStateMachine(result)

        assert sm.can_transition(LabResultState.ACTIONED) is True
        assert sm.transition(LabResultState.ACTIONED) is True
        assert result.status == LabResultState.ACTIONED


class TestInvalidTransitions:
    """Test invalid state transitions."""

    def test_published_cannot_go_to_actioned(self):
        """Test PUBLISHED -> ACTIONED is invalid."""
        result = create_test_result(LabResultState.PUBLISHED)
        sm = LabResultStateMachine(result)

        assert sm.can_transition(LabResultState.ACTIONED) is False

    def test_published_cannot_go_to_resolved(self):
        """Test PUBLISHED -> RESOLVED is invalid."""
        result = create_test_result(LabResultState.PUBLISHED)
        sm = LabResultStateMachine(result)

        assert sm.can_transition(LabResultState.RESOLVED) is False

    def test_acknowledged_cannot_go_to_published(self):
        """Test ACKNOWLEDGED -> PUBLISHED is invalid."""
        result = create_test_result(LabResultState.ACKNOWLEDGED)
        sm = LabResultStateMachine(result)

        assert sm.can_transition(LabResultState.PUBLISHED) is False

    def test_resolved_is_terminal(self):
        """Test RESOLVED is a terminal state with no transitions."""
        result = create_test_result(LabResultState.RESOLVED)
        sm = LabResultStateMachine(result)

        assert sm.can_transition(LabResultState.PUBLISHED) is False
        assert sm.can_transition(LabResultState.ACKNOWLEDGED) is False
        assert sm.can_transition(LabResultState.ACTIONED) is False
        assert sm.can_transition(LabResultState.ESCALATED) is False

    def test_invalid_transition_raises_error(self):
        """Test that invalid transition raises TransitionError."""
        result = create_test_result(LabResultState.PUBLISHED)
        sm = LabResultStateMachine(result)

        with pytest.raises(TransitionError) as exc_info:
            sm.transition(LabResultState.RESOLVED)

        assert "Invalid transition" in str(exc_info.value)
        assert "PUBLISHED" in str(exc_info.value)
        assert "RESOLVED" in str(exc_info.value)


class TestGetAvailableTransitions:
    """Test get_available_transitions method."""

    def test_published_transitions(self):
        """Test available transitions from PUBLISHED."""
        result = create_test_result(LabResultState.PUBLISHED)
        sm = LabResultStateMachine(result)

        available = sm.get_available_transitions()
        assert LabResultState.ACKNOWLEDGED in available
        assert LabResultState.ESCALATED in available
        assert len(available) == 2

    def test_acknowledged_transitions(self):
        """Test available transitions from ACKNOWLEDGED."""
        result = create_test_result(LabResultState.ACKNOWLEDGED)
        sm = LabResultStateMachine(result)

        available = sm.get_available_transitions()
        assert LabResultState.ACTIONED in available
        assert LabResultState.ESCALATED in available
        assert len(available) == 2

    def test_actioned_transitions(self):
        """Test available transitions from ACTIONED."""
        result = create_test_result(LabResultState.ACTIONED)
        sm = LabResultStateMachine(result)

        available = sm.get_available_transitions()
        assert LabResultState.RESOLVED in available
        assert len(available) == 1

    def test_escalated_transitions(self):
        """Test available transitions from ESCALATED."""
        result = create_test_result(LabResultState.ESCALATED)
        sm = LabResultStateMachine(result)

        available = sm.get_available_transitions()
        assert LabResultState.ACKNOWLEDGED in available
        assert LabResultState.ACTIONED in available
        assert len(available) == 2

    def test_resolved_transitions(self):
        """Test no transitions from RESOLVED (terminal state)."""
        result = create_test_result(LabResultState.RESOLVED)
        sm = LabResultStateMachine(result)

        available = sm.get_available_transitions()
        assert len(available) == 0


class TestTransitionTimestamps:
    """Test timestamp recording during transitions."""

    def test_acknowledged_timestamp(self):
        """Test acknowledged_at is set on transition to ACKNOWLEDGED."""
        result = create_test_result(LabResultState.PUBLISHED)
        sm = LabResultStateMachine(result)

        assert result.acknowledged_at is None

        before = datetime.now()
        sm.transition(LabResultState.ACKNOWLEDGED)
        after = datetime.now()

        assert result.acknowledged_at is not None
        assert before <= result.acknowledged_at <= after

    def test_actioned_timestamp(self):
        """Test actioned_at is set on transition to ACTIONED."""
        result = create_test_result(LabResultState.ACKNOWLEDGED)
        sm = LabResultStateMachine(result)

        assert result.actioned_at is None

        sm.transition(LabResultState.ACTIONED)

        assert result.actioned_at is not None

    def test_resolved_timestamp(self):
        """Test resolved_at is set on transition to RESOLVED."""
        result = create_test_result(LabResultState.ACTIONED)
        sm = LabResultStateMachine(result)

        assert result.resolved_at is None

        sm.transition(LabResultState.RESOLVED)

        assert result.resolved_at is not None

    def test_custom_timestamp(self):
        """Test transition with custom timestamp."""
        result = create_test_result(LabResultState.PUBLISHED)
        sm = LabResultStateMachine(result)

        custom_time = datetime.now() - timedelta(hours=1)
        sm.transition(LabResultState.ACKNOWLEDGED, timestamp=custom_time)

        assert result.acknowledged_at == custom_time


class TestTransitionHistory:
    """Test transition history recording."""

    def test_history_records_transitions(self):
        """Test that transition history is recorded."""
        result = create_test_result(LabResultState.PUBLISHED)
        sm = LabResultStateMachine(result)

        sm.transition(LabResultState.ACKNOWLEDGED)
        sm.transition(LabResultState.ACTIONED)
        sm.transition(LabResultState.RESOLVED)

        history = sm.get_transition_history()

        assert len(history) == 3
        assert history[0] == (LabResultState.PUBLISHED, LabResultState.ACKNOWLEDGED, result.acknowledged_at)
        assert history[1] == (LabResultState.ACKNOWLEDGED, LabResultState.ACTIONED, result.actioned_at)
        assert history[2] == (LabResultState.ACTIONED, LabResultState.RESOLVED, result.resolved_at)

    def test_history_is_copied(self):
        """Test that get_transition_history returns a copy."""
        result = create_test_result(LabResultState.PUBLISHED)
        sm = LabResultStateMachine(result)

        sm.transition(LabResultState.ACKNOWLEDGED)

        history1 = sm.get_transition_history()
        history2 = sm.get_transition_history()

        assert history1 is not history2
        assert history1 == history2


class TestResetToPublished:
    """Test reset_to_published method."""

    def test_reset_clears_timestamps(self):
        """Test reset clears all state timestamps."""
        result = create_test_result(LabResultState.PUBLISHED)
        sm = LabResultStateMachine(result)

        sm.transition(LabResultState.ACKNOWLEDGED)
        sm.transition(LabResultState.ACTIONED)
        sm.transition(LabResultState.RESOLVED)

        assert result.acknowledged_at is not None
        assert result.actioned_at is not None
        assert result.resolved_at is not None

        sm.reset_to_published()

        assert result.status == LabResultState.PUBLISHED
        assert result.acknowledged_at is None
        assert result.actioned_at is None
        assert result.resolved_at is None

    def test_reset_records_history(self):
        """Test reset is recorded in transition history."""
        result = create_test_result(LabResultState.RESOLVED)
        sm = LabResultStateMachine(result)

        initial_history_len = len(sm.get_transition_history())

        sm.reset_to_published()

        assert len(sm.get_transition_history()) == initial_history_len + 1


class TestStateTransitionMap:
    """Test STATE_TRANSITIONS map is correctly defined."""

    def test_all_states_have_transitions_defined(self):
        """Test all states have entries in STATE_TRANSITIONS."""
        for state in LabResultState:
            assert state in STATE_TRANSITIONS

    def test_transitions_match_spec(self):
        """Test transitions match the specification."""
        assert STATE_TRANSITIONS[LabResultState.PUBLISHED] == [
            LabResultState.ACKNOWLEDGED,
            LabResultState.ESCALATED,
        ]
        assert STATE_TRANSITIONS[LabResultState.ACKNOWLEDGED] == [
            LabResultState.ACTIONED,
            LabResultState.ESCALATED,
        ]
        assert STATE_TRANSITIONS[LabResultState.ACTIONED] == [
            LabResultState.RESOLVED,
        ]
        assert STATE_TRANSITIONS[LabResultState.ESCALATED] == [
            LabResultState.ACKNOWLEDGED,
            LabResultState.ACTIONED,
        ]
        assert STATE_TRANSITIONS[LabResultState.RESOLVED] == []

"""State machine for lab result lifecycle management."""

from datetime import datetime
from typing import Optional

from src.models import LabResultState, LabResult


# Valid state transitions
STATE_TRANSITIONS: dict[LabResultState, list[LabResultState]] = {
    LabResultState.PUBLISHED: [
        LabResultState.ACKNOWLEDGED,
        LabResultState.ESCALATED,
    ],
    LabResultState.ACKNOWLEDGED: [
        LabResultState.ACTIONED,
        LabResultState.ESCALATED,
    ],
    LabResultState.ACTIONED: [
        LabResultState.RESOLVED,
    ],
    LabResultState.ESCALATED: [
        LabResultState.ACKNOWLEDGED,
        LabResultState.ACTIONED,
    ],
    LabResultState.RESOLVED: [],  # Terminal state
}


class TransitionError(Exception):
    """Raised when an invalid state transition is attempted."""
    pass


class LabResultStateMachine:
    """State machine for managing lab result lifecycle transitions."""

    def __init__(self, result: LabResult):
        self.result = result
        self._transition_history: list[tuple[LabResultState, LabResultState, datetime]] = []

    def can_transition(self, target_state: LabResultState) -> bool:
        """Check if transition to target state is valid."""
        current = self.result.status
        if target_state in STATE_TRANSITIONS.get(current, []):
            return True
        return False

    def get_available_transitions(self) -> list[LabResultState]:
        """Get list of valid transitions from current state."""
        return STATE_TRANSITIONS.get(self.result.status, [])

    def transition(self, target_state: LabResultState, timestamp: Optional[datetime] = None) -> bool:
        """
        Attempt to transition to target state.

        Args:
            target_state: The state to transition to
            timestamp: Optional timestamp for the transition (defaults to now)

        Returns:
            True if transition was successful

        Raises:
            TransitionError: If transition is not valid
        """
        if timestamp is None:
            timestamp = datetime.now()

        if not self.can_transition(target_state):
            raise TransitionError(
                f"Invalid transition: {self.result.status.value} -> {target_state.value}"
            )

        old_state = self.result.status
        self.result.status = target_state
        self._transition_history.append((old_state, target_state, timestamp))

        # Update timestamps based on new state
        if target_state == LabResultState.ACKNOWLEDGED:
            self.result.acknowledged_at = timestamp
        elif target_state == LabResultState.ACTIONED:
            self.result.actioned_at = timestamp
        elif target_state == LabResultState.RESOLVED:
            self.result.resolved_at = timestamp

        return True

    def get_transition_history(self) -> list[tuple[LabResultState, LabResultState, datetime]]:
        """Get the history of state transitions."""
        return self._transition_history.copy()

    def reset_to_published(self) -> None:
        """Reset result to PUBLISHED state (for testing)."""
        old_state = self.result.status
        self.result.status = LabResultState.PUBLISHED
        self.result.acknowledged_at = None
        self.result.actioned_at = None
        self.result.resolved_at = None
        self._transition_history.append((old_state, LabResultState.PUBLISHED, datetime.now()))

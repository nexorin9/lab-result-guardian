"""Escalation chain management for Lab Result Guardian."""

from datetime import datetime
from pathlib import Path
from typing import Optional

from src.models import EscalationEvent, UrgencyLevel


# Default escalation chain (in order of escalation)
DEFAULT_ESCALATION_CHAIN = [
    "nurse",
    "resident",
    "attending",
    "department_head"
]


class EscalationChain:
    """Manages escalation chain for abandoned lab results."""

    def __init__(
        self,
        chain: Optional[list[str]] = None,
        department_overrides: Optional[dict[str, list[str]]] = None
    ):
        """
        Initialize escalation chain.

        Args:
            chain: Default escalation chain (level names in order)
            department_overrides: Per-department chain overrides
        """
        self._chain = chain or DEFAULT_ESCALATION_CHAIN.copy()
        self._department_overrides = department_overrides or {}
        self._escalation_history: list[EscalationEvent] = []

    @classmethod
    def from_config(cls, config_path: Path) -> "EscalationChain":
        """Load escalation chain from JSON config file."""
        import json
        with open(config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls(
            chain=data.get("default_chain", DEFAULT_ESCALATION_CHAIN),
            department_overrides=data.get("department_overrides", {})
        )

    def get_chain_for_department(self, department: str) -> list[str]:
        """Get escalation chain for a specific department."""
        return self._department_overrides.get(department, self._chain)

    def get_escalation_level(self, role_or_level: str | int) -> int:
        """
        Get numeric escalation level for a role or level index.

        Args:
            role_or_level: Either a role name (e.g., 'nurse') or level index (int)

        Returns:
            Numeric level (0-indexed), or -1 if not found
        """
        if isinstance(role_or_level, int):
            return role_or_level
        try:
            return self._chain.index(role_or_level)
        except ValueError:
            return -1

    def get_next_responsible(
        self,
        current_level: int,
        department: Optional[str] = None
    ) -> Optional[str]:
        """
        Get the next responsible party at the given level.

        Args:
            current_level: Current escalation level (0-indexed)
            department: Optional department for chain override

        Returns:
            Role name at next level, or None if at max level
        """
        chain = self.get_chain_for_department(department or "")
        if current_level < len(chain) - 1:
            return chain[current_level + 1]
        return None

    def get_escalation_target(
        self,
        current_level: int,
        department: Optional[str] = None
    ) -> tuple[Optional[str], int]:
        """
        Get the next escalation target and its level.

        Returns:
            Tuple of (role_name, level_index), or (None, -1) if at max
        """
        next_role = self.get_next_responsible(current_level, department)
        if next_role:
            return next_role, self.get_escalation_level(next_role)
        return None, -1

    def record_escalation(
        self,
        result_id: str,
        escalated_to: str,
        escalation_level: int,
        reason: str = "",
        timestamp: Optional[datetime] = None
    ) -> EscalationEvent:
        """
        Record an escalation event.

        Args:
            result_id: ID of the lab result
            escalated_to: Role/person escalated to
            escalation_level: Numeric escalation level
            reason: Reason for escalation
            timestamp: Optional timestamp (defaults to now)

        Returns:
            The created EscalationEvent
        """
        if timestamp is None:
            timestamp = datetime.now()

        event = EscalationEvent(
            result_id=result_id,
            escalated_at=timestamp,
            escalated_to=escalated_to,
            escalation_level=escalation_level,
            reason=reason
        )
        self._escalation_history.append(event)
        return event

    def get_escalation_history(
        self,
        result_id: Optional[str] = None
    ) -> list[EscalationEvent]:
        """
        Get escalation history, optionally filtered by result ID.

        Args:
            result_id: Optional result ID to filter by

        Returns:
            List of escalation events
        """
        if result_id is None:
            return self._escalation_history.copy()
        return [e for e in self._escalation_history if e.result_id == result_id]

    def get_current_level_for_result(
        self,
        result_id: str,
        default_level: int = 0
    ) -> int:
        """
        Get the current escalation level for a result.

        Args:
            result_id: ID of the lab result
            default_level: Default level if no escalation found

        Returns:
            Current escalation level
        """
        events = self.get_escalation_history(result_id)
        if not events:
            return default_level
        return max(e.escalation_level for e in events)

"""Data models for Lab Result Guardian."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class UrgencyLevel(Enum):
    """Lab result urgency levels."""
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class LabResultState(Enum):
    """Lab result lifecycle states."""
    PUBLISHED = "PUBLISHED"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    ACTIONED = "ACTIONED"
    RESOLVED = "RESOLVED"
    ESCALATED = "ESCALATED"


@dataclass
class Clinician:
    """Clinician information."""
    id: str
    name: str
    role: str  # nurse, resident, attending, department_head
    department: str
    contact: str = ""


@dataclass
class LabResult:
    """Lab result data model."""
    id: str
    patient_id: str
    test_name: str
    value: float
    unit: str
    ref_low: float
    ref_high: float
    urgency: UrgencyLevel
    ordering_provider: str
    responsible_provider: str
    status: LabResultState
    published_at: datetime
    acknowledged_at: Optional[datetime] = None
    actioned_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None

    @property
    def is_abnormal(self) -> bool:
        """Check if result is outside reference range."""
        return self.value < self.ref_low or self.value > self.ref_high

    @property
    def deviation_from_ref(self) -> float:
        """Calculate deviation from reference range center."""
        ref_center = (self.ref_low + self.ref_high) / 2
        return abs(self.value - ref_center)


@dataclass
class EscalationEvent:
    """Escalation event record."""
    result_id: str
    escalated_at: datetime
    escalated_to: str
    escalation_level: int
    reason: str = ""


class LabResultManager:
    """Manager for lab result instances."""

    def __init__(self):
        self._results: dict[str, LabResult] = {}

    def add_result(self, result: LabResult) -> None:
        """Add a lab result."""
        self._results[result.id] = result

    def get_result(self, result_id: str) -> Optional[LabResult]:
        """Get a lab result by ID."""
        return self._results.get(result_id)

    def get_all_results(self) -> list[LabResult]:
        """Get all lab results."""
        return list(self._results.values())

    def get_results_by_state(self, state: LabResultState) -> list[LabResult]:
        """Get all results in a specific state."""
        return [r for r in self._results.values() if r.status == state]

    def get_results_by_urgency(self, urgency: UrgencyLevel) -> list[LabResult]:
        """Get all results with a specific urgency level."""
        return [r for r in self._results.values() if r.urgency == urgency]

    def update_result_status(self, result_id: str, new_status: LabResultState) -> bool:
        """Update a result's status."""
        if result_id in self._results:
            self._results[result_id].status = new_status
            return True
        return False

    def clear(self) -> None:
        """Clear all results."""
        self._results.clear()

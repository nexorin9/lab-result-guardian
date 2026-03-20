"""Unit tests for Escalation Chain."""

from datetime import datetime, timedelta
from pathlib import Path
import json
import pytest
import tempfile

from src.models import EscalationEvent
from src.escalation import EscalationChain, DEFAULT_ESCALATION_CHAIN


class TestDefaultEscalationChain:
    """Test default escalation chain behavior."""

    def test_default_chain_is_nurse_resident_attending_head(self):
        """Test default chain has correct order."""
        chain = EscalationChain()
        assert chain._chain == ["nurse", "resident", "attending", "department_head"]

    def test_custom_chain_can_be_provided(self):
        """Test custom chain can override default."""
        custom_chain = ["tech", "supervisor", "manager"]
        chain = EscalationChain(chain=custom_chain)
        assert chain._chain == custom_chain

    def test_chain_is_copied_not_reference(self):
        """Test default chain is copied, not referenced."""
        chain = EscalationChain()
        chain._chain.append("extra")
        assert DEFAULT_ESCALATION_CHAIN == ["nurse", "resident", "attending", "department_head"]


class TestGetChainForDepartment:
    """Test department-specific chain overrides."""

    def test_unknown_department_uses_default(self):
        """Test unknown department falls back to default chain."""
        chain = EscalationChain()
        result = chain.get_chain_for_department("UnknownDept")
        assert result == DEFAULT_ESCALATION_CHAIN

    def test_department_override(self):
        """Test department override is used when available."""
        overrides = {"ICU": ["charge_nurse", "fellow", "attending", "director"]}
        chain = EscalationChain(department_overrides=overrides)

        assert chain.get_chain_for_department("ICU") == ["charge_nurse", "fellow", "attending", "director"]
        assert chain.get_chain_for_department("Unknown") == DEFAULT_ESCALATION_CHAIN

    def test_empty_string_department_uses_default(self):
        """Test empty string department uses default chain."""
        chain = EscalationChain()
        assert chain.get_chain_for_department("") == DEFAULT_ESCALATION_CHAIN


class TestGetEscalationLevel:
    """Test escalation level lookup."""

    def test_role_name_returns_correct_index(self):
        """Test role name maps to correct 0-indexed level."""
        chain = EscalationChain()
        assert chain.get_escalation_level("nurse") == 0
        assert chain.get_escalation_level("resident") == 1
        assert chain.get_escalation_level("attending") == 2
        assert chain.get_escalation_level("department_head") == 3

    def test_invalid_role_returns_minus_one(self):
        """Test invalid role name returns -1."""
        chain = EscalationChain()
        assert chain.get_escalation_level("invalid_role") == -1
        assert chain.get_escalation_level("") == -1

    def test_integer_level_passed_through(self):
        """Test integer level is returned as-is."""
        chain = EscalationChain()
        assert chain.get_escalation_level(0) == 0
        assert chain.get_escalation_level(2) == 2
        assert chain.get_escalation_level(99) == 99


class TestGetNextResponsible:
    """Test next responsible party lookup."""

    def test_next_responsible_at_each_level(self):
        """Test get_next_responsible at each escalation level."""
        chain = EscalationChain()
        assert chain.get_next_responsible(0) == "resident"
        assert chain.get_next_responsible(1) == "attending"
        assert chain.get_next_responsible(2) == "department_head"
        assert chain.get_next_responsible(3) is None

    def test_next_responsible_respects_department_override(self):
        """Test department override affects next responsible."""
        overrides = {"ICU": ["charge_nurse", "fellow", "attending", "director"]}
        chain = EscalationChain(department_overrides=overrides)

        assert chain.get_next_responsible(0, "ICU") == "fellow"
        assert chain.get_next_responsible(1, "ICU") == "attending"
        assert chain.get_next_responsible(2, "ICU") == "director"
        assert chain.get_next_responsible(3, "ICU") is None

    def test_next_responsible_unknown_department_uses_default(self):
        """Test unknown department uses default chain."""
        chain = EscalationChain()
        assert chain.get_next_responsible(0, "UnknownDept") == "resident"


class TestGetEscalationTarget:
    """Test get_escalation_target method."""

    def test_returns_tuple_of_role_and_level(self):
        """Test returns (role_name, level_index) tuple."""
        chain = EscalationChain()
        role, level = chain.get_escalation_target(0)
        assert role == "resident"
        assert level == 1

    def test_at_max_level_returns_none_and_minus_one(self):
        """Test at max level returns (None, -1)."""
        chain = EscalationChain()
        role, level = chain.get_escalation_target(3)
        assert role is None
        assert level == -1


class TestRecordEscalation:
    """Test escalation event recording."""

    def test_records_event_with_all_fields(self):
        """Test event is recorded with all provided fields."""
        chain = EscalationChain()
        timestamp = datetime.now()

        event = chain.record_escalation(
            result_id="RESULT-001",
            escalated_to="resident",
            escalation_level=1,
            reason="Patient in distress",
            timestamp=timestamp
        )

        assert event.result_id == "RESULT-001"
        assert event.escalated_to == "resident"
        assert event.escalation_level == 1
        assert event.reason == "Patient in distress"
        assert event.escalated_at == timestamp

    def test_records_event_with_default_timestamp(self):
        """Test event timestamp defaults to now if not provided."""
        chain = EscalationChain()
        before = datetime.now()

        event = chain.record_escalation(
            result_id="RESULT-001",
            escalated_to="nurse",
            escalation_level=0
        )

        after = datetime.now()
        assert before <= event.escalated_at <= after

    def test_records_event_with_default_reason(self):
        """Test event reason defaults to empty string."""
        chain = EscalationChain()
        event = chain.record_escalation(
            result_id="RESULT-001",
            escalated_to="nurse",
            escalation_level=0
        )
        assert event.reason == ""

    def test_event_added_to_history(self):
        """Test recorded event appears in escalation history."""
        chain = EscalationChain()
        chain.record_escalation("RESULT-001", "nurse", 0)
        chain.record_escalation("RESULT-001", "resident", 1)

        history = chain.get_escalation_history()
        assert len(history) == 2


class TestGetEscalationHistory:
    """Test escalation history retrieval."""

    def test_returns_all_events_when_no_filter(self):
        """Test returns all events when no result_id filter."""
        chain = EscalationChain()
        chain.record_escalation("RESULT-001", "nurse", 0)
        chain.record_escalation("RESULT-002", "nurse", 0)

        history = chain.get_escalation_history()
        assert len(history) == 2

    def test_filters_by_result_id(self):
        """Test returns only events for specified result_id."""
        chain = EscalationChain()
        chain.record_escalation("RESULT-001", "nurse", 0)
        chain.record_escalation("RESULT-001", "resident", 1)
        chain.record_escalation("RESULT-002", "nurse", 0)

        history = chain.get_escalation_history("RESULT-001")
        assert len(history) == 2
        assert all(e.result_id == "RESULT-001" for e in history)

    def test_returns_empty_list_for_unknown_result(self):
        """Test returns empty list for unknown result_id."""
        chain = EscalationChain()
        chain.record_escalation("RESULT-001", "nurse", 0)

        history = chain.get_escalation_history("UNKNOWN")
        assert len(history) == 0

    def test_returns_copy_of_history(self):
        """Test get_escalation_history returns a copy."""
        chain = EscalationChain()
        chain.record_escalation("RESULT-001", "nurse", 0)

        history1 = chain.get_escalation_history()
        history2 = chain.get_escalation_history()

        assert history1 is not history2
        assert history1 == history2


class TestGetCurrentLevelForResult:
    """Test current escalation level lookup for result."""

    def test_no_escalations_returns_default(self):
        """Test returns default level when no escalations recorded."""
        chain = EscalationChain()
        assert chain.get_current_level_for_result("RESULT-001") == 0
        assert chain.get_current_level_for_result("RESULT-001", default_level=2) == 2

    def test_returns_max_escalation_level(self):
        """Test returns maximum escalation level recorded."""
        chain = EscalationChain()
        chain.record_escalation("RESULT-001", "nurse", 0)
        chain.record_escalation("RESULT-001", "resident", 1)
        chain.record_escalation("RESULT-001", "attending", 2)

        assert chain.get_current_level_for_result("RESULT-001") == 2


class TestFromConfig:
    """Test loading escalation chain from config file."""

    def test_loads_default_chain_from_json(self):
        """Test loads default_chain from JSON config."""
        config_data = {
            "default_chain": ["tier1", "tier2", "tier3"],
            "department_overrides": {}
        }

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(config_data, f)
            config_path = Path(f.name)

        try:
            chain = EscalationChain.from_config(config_path)
            assert chain._chain == ["tier1", "tier2", "tier3"]
        finally:
            config_path.unlink()

    def test_loads_department_overrides_from_json(self):
        """Test loads department_overrides from JSON config."""
        config_data = {
            "default_chain": ["nurse", "resident"],
            "department_overrides": {
                "ER": ["er_tech", "er_attending", "er_director"]
            }
        }

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(config_data, f)
            config_path = Path(f.name)

        try:
            chain = EscalationChain.from_config(config_path)
            assert chain._department_overrides == {"ER": ["er_tech", "er_attending", "er_director"]}
            assert chain.get_chain_for_department("ER") == ["er_tech", "er_attending", "er_director"]
        finally:
            config_path.unlink()

    def test_uses_default_when_key_missing(self):
        """Test uses default values when keys are missing from config."""
        config_data = {"some_other_key": "value"}

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(config_data, f)
            config_path = Path(f.name)

        try:
            chain = EscalationChain.from_config(config_path)
            assert chain._chain == DEFAULT_ESCALATION_CHAIN
            assert chain._department_overrides == {}
        finally:
            config_path.unlink()


class TestEscalationChainIntegration:
    """Integration tests for escalation chain workflow."""

    def test_full_escalation_workflow(self):
        """Test complete escalation from nurse to department head."""
        chain = EscalationChain()

        # Escalate through all levels
        result_id = "RESULT-CRITICAL-001"

        # Level 0: nurse -> resident
        event1 = chain.record_escalation(result_id, "nurse", 0)
        assert chain.get_current_level_for_result(result_id) == 0

        # Level 1: resident -> attending
        event2 = chain.record_escalation(result_id, "resident", 1)
        assert chain.get_current_level_for_result(result_id) == 1

        # Level 2: attending -> department_head
        event3 = chain.record_escalation(result_id, "attending", 2)
        assert chain.get_current_level_for_result(result_id) == 2

        # Level 3: department_head (max level)
        event4 = chain.record_escalation(result_id, "department_head", 3)
        assert chain.get_current_level_for_result(result_id) == 3

        # History should have 4 events
        history = chain.get_escalation_history(result_id)
        assert len(history) == 4

    def test_multi_result_tracking(self):
        """Test tracking multiple results independently."""
        chain = EscalationChain()

        chain.record_escalation("RESULT-001", "resident", 1)
        chain.record_escalation("RESULT-002", "nurse", 0)
        chain.record_escalation("RESULT-002", "resident", 1)
        chain.record_escalation("RESULT-003", "attending", 2)

        assert chain.get_current_level_for_result("RESULT-001") == 1
        assert chain.get_current_level_for_result("RESULT-002") == 1
        assert chain.get_current_level_for_result("RESULT-003") == 2
        assert chain.get_current_level_for_result("RESULT-UNKNOWN") == 0

        assert len(chain.get_escalation_history("RESULT-001")) == 1
        assert len(chain.get_escalation_history("RESULT-002")) == 2
        assert len(chain.get_escalation_history("RESULT-003")) == 1

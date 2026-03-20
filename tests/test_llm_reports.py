"""Unit tests for LLM Report Generator."""

from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch
import pytest

from src.models import LabResult, LabResultState, UrgencyLevel
from src.llm_reports import LLMReportGenerator


def create_test_result(
    patient_id: str = "P001",
    test_name: str = "Potassium",
    value: float = 6.5,
    urgency: UrgencyLevel = UrgencyLevel.HIGH,
    status: LabResultState = LabResultState.PUBLISHED,
    minutes_ago: int = 30
) -> LabResult:
    """Create a test lab result."""
    return LabResult(
        id=f"TEST-{patient_id}-{test_name}",
        patient_id=patient_id,
        test_name=test_name,
        value=value,
        unit="mmol/L",
        ref_low=3.5,
        ref_high=5.0,
        urgency=urgency,
        ordering_provider="Dr. Smith",
        responsible_provider="Dr. Jones",
        status=status,
        published_at=datetime.now() - timedelta(minutes=minutes_ago),
    )


class TestFormatResultSummary:
    """Test format_result_summary method."""

    def test_format_normal_result(self):
        """Test formatting a normal result."""
        result = create_test_result(value=4.5, status=LabResultState.ACKNOWLEDGED)
        gen = LLMReportGenerator()

        summary = gen.format_result_summary(result)

        assert "Potassium" in summary
        assert "P001" in summary
        assert "4.5" in summary
        assert "mmol/L" in summary
        assert "3.5-5.0" in summary
        assert "Normal" in summary
        assert "Dr. Smith" in summary

    def test_format_abnormal_result(self):
        """Test formatting an abnormal result with high value."""
        result = create_test_result(value=6.5, urgency=UrgencyLevel.CRITICAL)
        gen = LLMReportGenerator()

        summary = gen.format_result_summary(result)

        assert "CRITICAL" in summary
        assert "⚠️ ABNORMAL" in summary
        assert "6.5" in summary

    def test_format_abnormal_result_low(self):
        """Test formatting an abnormal result with low value."""
        result = create_test_result(value=2.5, urgency=UrgencyLevel.HIGH)
        gen = LLMReportGenerator()

        summary = gen.format_result_summary(result)

        assert "⚠️ ABNORMAL" in summary
        assert "ABNORMAL" in summary


class TestGenerateRescueReport:
    """Test generate_rescue_report method."""

    def test_empty_results_returns_no_abandoned_message(self):
        """Test empty list returns appropriate message."""
        gen = LLMReportGenerator()
        result = gen.generate_rescue_report([])

        assert "No abandoned" in result

    def test_mock_report_when_no_api_key(self):
        """Test mock report is generated when no API key is set."""
        gen = LLMReportGenerator(api_key="")
        results = [create_test_result()]

        report = gen.generate_rescue_report(results)

        assert "Lab Result Guardian" in report
        assert "Rescue Report" in report
        assert "P001" in report
        assert "Potassium" in report

    def test_mock_report_when_client_unavailable(self):
        """Test mock report when client is not initialized."""
        gen = LLMReportGenerator()
        gen.client = None
        results = [create_test_result()]

        report = gen.generate_rescue_report(results)

        assert "Lab Result Guardian" in report
        assert "P001" in report

    def test_mock_report_includes_all_results(self):
        """Test mock report includes multiple results."""
        gen = LLMReportGenerator(api_key="")
        results = [
            create_test_result(patient_id="P001", value=6.5, urgency=UrgencyLevel.CRITICAL),
            create_test_result(patient_id="P002", value=2.0, urgency=UrgencyLevel.HIGH, test_name="Glucose"),
        ]

        report = gen.generate_rescue_report(results)

        assert "P001" in report
        assert "P002" in report
        assert "Potassium" in report
        assert "Glucose" in report

    def test_mock_report_includes_urgency(self):
        """Test mock report includes urgency levels."""
        gen = LLMReportGenerator(api_key="")
        results = [create_test_result(urgency=UrgencyLevel.CRITICAL)]

        report = gen.generate_rescue_report(results)

        assert "CRITICAL" in report


class TestGenerateEscalationMessage:
    """Test generate_escalation_message method."""

    def test_mock_escalation_when_no_client(self):
        """Test mock escalation message when no client."""
        gen = LLMReportGenerator()
        gen.client = None
        result = create_test_result()

        message = gen.generate_escalation_message(result, 2, "attending")

        assert "ESCALATION" in message
        assert "P001" in message
        assert "Potassium" in message
        assert "6.5" in message
        assert "attending" in message
        assert "Level 2" in message

    def test_mock_escalation_message_format(self):
        """Test mock escalation message format is actionable."""
        gen = LLMReportGenerator(api_key="")
        result = create_test_result(urgency=UrgencyLevel.HIGH)

        message = gen.generate_escalation_message(result, 1, "resident")

        assert "HIGH" in message
        assert "unacknowledged" in message.lower()


class TestStreamingOutput:
    """Test streaming output methods."""

    def test_streaming_empty_results(self):
        """Test streaming with empty results."""
        gen = LLMReportGenerator()
        results = []

        chunks = list(gen.generate_rescue_report_streaming(results))

        assert len(chunks) == 1
        assert "No abandoned" in chunks[0]

    def test_streaming_mock_report(self):
        """Test streaming generates mock report."""
        gen = LLMReportGenerator(api_key="")
        results = [create_test_result()]

        chunks = list(gen.generate_rescue_report_streaming(results))

        assert len(chunks) >= 1
        full_report = "".join(chunks)
        assert "Lab Result Guardian" in full_report


class TestLLMReportGeneratorInit:
    """Test LLMReportGenerator initialization."""

    def test_init_with_explicit_api_key(self):
        """Test initialization with explicit API key."""
        gen = LLMReportGenerator(api_key="test-key-123")

        assert gen.api_key == "test-key-123"

    def test_init_loads_from_env(self):
        """Test initialization loads API key from environment."""
        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "env-key-456"}):
            gen = LLMReportGenerator()

        assert gen.api_key == "env-key-456"

    def test_init_default_model_from_config(self):
        """Test default model comes from config."""
        gen = LLMReportGenerator()

        # Model should match the configured default (may be overridden by env)
        assert gen.model is not None
        assert isinstance(gen.model, str)

    def test_init_custom_model(self):
        """Test custom model override."""
        gen = LLMReportGenerator(model="claude-opus-4-6")

        assert gen.model == "claude-opus-4-6"

    def test_client_not_created_without_api_key(self):
        """Test client is None when no API key."""
        gen = LLMReportGenerator(api_key="")

        assert gen.client is None

    def test_client_created_with_api_key_and_anthropic(self):
        """Test client is created when API key is provided."""
        with patch("src.llm_reports.ANTHROPIC_AVAILABLE", True):
            with patch("src.llm_reports.anthropic.Anthropic") as mock_anthropic:
                gen = LLMReportGenerator(api_key="test-key")
                assert gen.client is not None


class TestMockFallback:
    """Test mock fallback behavior."""

    def test_error_fallback_generates_mock(self):
        """Test that API errors fall back to mock report."""
        gen = LLMReportGenerator(api_key="test-key")

        # Create a mock client that raises an exception
        mock_client = MagicMock()
        mock_client.messages.create.side_effect = Exception("API Error")
        gen.client = mock_client

        results = [create_test_result()]
        report = gen.generate_rescue_report(results)

        # Should fall back to mock report
        assert "Lab Result Guardian" in report
        assert "P001" in report

    def test_mock_note_includes_error_info(self):
        """Test mock report notes API error."""
        gen = LLMReportGenerator(api_key="test-key")

        mock_client = MagicMock()
        mock_client.messages.create.side_effect = Exception("Rate limit exceeded")
        gen.client = mock_client

        results = [create_test_result()]
        report = gen.generate_rescue_report(results)

        assert "Rate limit exceeded" in report

"""LLM-powered rescue report generation for Lab Result Guardian."""

import os
from datetime import datetime
from typing import Optional, Iterator

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

from src.models import LabResult, UrgencyLevel
from src.config import get_config


class LLMReportGenerator:
    """Generates LLM-powered rescue reports for abandoned lab results."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        """
        Initialize LLM report generator.

        Args:
            api_key: Anthropic API key (defaults to env ANTHROPIC_API_KEY)
            model: Model to use (defaults to config model)
        """
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY", "")
        config = get_config()
        self.model = model or config.llm.model
        self.client: Optional[anthropic.Anthropic] = None

        if self.api_key and ANTHROPIC_AVAILABLE:
            self.client = anthropic.Anthropic(api_key=self.api_key)

    def format_result_summary(self, result: LabResult) -> str:
        """
        Format a lab result for LLM prompt context.

        Args:
            result: The lab result to format

        Returns:
            Formatted string summary
        """
        abnormal_indicator = "⚠️ ABNORMAL" if result.is_abnormal else "✓ Normal"
        deviation = result.deviation_from_ref
        ref_center = (result.ref_low + result.ref_high) / 2
        deviation_pct = (deviation / ref_center * 100) if ref_center != 0 else 0

        return (
            f"Lab Result: {result.test_name}\n"
            f"  Patient ID: {result.patient_id}\n"
            f"  Value: {result.value} {result.unit} (Ref: {result.ref_low}-{result.ref_high})\n"
            f"  Status: {result.status.value} | Urgency: {result.urgency.value}\n"
            f"  {abnormal_indicator} (deviation: {deviation_pct:.1f}% from reference center)\n"
            f"  Ordering Provider: {result.ordering_provider}\n"
            f"  Responsible Provider: {result.responsible_provider}\n"
            f"  Published: {result.published_at.strftime('%Y-%m-%d %H:%M:%S')}"
        )

    def generate_rescue_report(
        self,
        abandoned_results: list[LabResult],
        include_actions: bool = True
    ) -> str:
        """
        Generate a rescue report summarizing abandoned lab results.

        Args:
            abandoned_results: List of abandoned lab results
            include_actions: Whether to include recommended actions

        Returns:
            Generated rescue report text
        """
        if not abandoned_results:
            return "No abandoned lab results to report."

        # Build context
        result_summaries = "\n\n".join(
            self.format_result_summary(r) for r in abandoned_results
        )

        urgency_breakdown = {}
        for r in abandoned_results:
            urgency_breakdown[r.urgency.value] = urgency_breakdown.get(r.urgency.value, 0) + 1

        urgency_str = ", ".join(
            f"{count} {level}" for level, count in sorted(urgency_breakdown.items())
        )

        prompt = f"""You are a clinical alert assistant helping healthcare providers rescue abandoned critical lab results.

## Context
There are {len(abandoned_results)} abandoned lab result(s) requiring immediate attention.
Urgency breakdown: {urgency_str}

## Abandoned Lab Results
{result_summaries}

## Task
Generate a clear, actionable rescue report in the following format:

### Summary
[2-3 sentence overview of the situation]

### Critical Cases Requiring Immediate Action
[For each CRITICAL/HIGH result, provide:]
- Patient: [patient_id]
- Test: [test_name]
- Value: [value] with interpretation
- Recommended immediate action

### Cases for Review
[For MEDIUM/LOW results, brief summary]

### Recommended Next Steps
[Prioritized action items for the care team]

Please be clinically precise and helpful."""

        if not self.client:
            return self._generate_mock_report(prompt, abandoned_results)

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            return response.content[0].text
        except Exception as e:
            return self._generate_mock_report(prompt, abandoned_results, error=str(e))

    def generate_rescue_report_streaming(
        self,
        abandoned_results: list[LabResult]
    ) -> Iterator[str]:
        """
        Generate a rescue report with streaming output.

        Args:
            abandoned_results: List of abandoned lab results

        Yields:
            Text chunks as they are generated
        """
        if not abandoned_results:
            yield "No abandoned lab results to report."
            return

        result_summaries = "\n\n".join(
            self.format_result_summary(r) for r in abandoned_results
        )

        prompt = f"""Generate a rescue report for {len(abandoned_results)} abandoned lab result(s).

Results:
{result_summaries}

Provide a concise rescue report with summary, critical cases, and recommended actions."""

        if not self.client:
            yield self._generate_mock_report(prompt, abandoned_results)
            return

        try:
            with self.client.messages.stream(
                model=self.model,
                max_tokens=1024,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            ) as stream:
                for text in stream.text_stream:
                    yield text
        except Exception:
            yield self._generate_mock_report(prompt, abandoned_results)

    def generate_escalation_message(
        self,
        result: LabResult,
        escalation_level: int,
        escalation_target: str
    ) -> str:
        """
        Generate an escalation notification message.

        Args:
            result: The lab result being escalated
            escalation_level: Current escalation level
            escalation_target: Role being escalated to

        Returns:
            Escalation message text
        """
        if not self.client:
            return self._generate_mock_escalation_message(result, escalation_level, escalation_target)

        prompt = f"""Generate a brief, urgent escalation notification for a healthcare provider.

Patient ID: {result.patient_id}
Lab Test: {result.test_name}
Value: {result.value} {result.unit} (Ref: {result.ref_low}-{result.ref_high})
Urgency: {result.urgency.value}
Status: ABANDONED (not acknowledged within timeout)
Escalation Level: {escalation_level} ({escalation_target})

Please generate a 2-3 sentence urgent message that:
1. Clearly states the critical lab result requiring attention
2. Indicates the patient and test
3. Requests immediate acknowledgment and action

Keep it concise and actionable for a busy clinician."""

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=256,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            return response.content[0].text
        except Exception:
            return self._generate_mock_escalation_message(result, escalation_level, escalation_target)

    def _generate_mock_report(
        self,
        prompt: str,
        results: list[LabResult],
        error: Optional[str] = None
    ) -> str:
        """Generate a mock report when LLM is not available."""
        if error:
            mock_note = f"\n\n[Note: LLM unavailable ({error}). Displaying structured summary instead.]\n"
        else:
            mock_note = "\n\n[Structured Summary - LLM not configured]\n"

        lines = [
            "## Lab Result Guardian - Rescue Report",
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            mock_note,
            "",
            "### Abandoned Results Summary",
        ]

        for r in results:
            lines.append(f"\n- **{r.test_name}** for Patient {r.patient_id}")
            lines.append(f"  Value: {r.value} {r.unit} (Ref: {r.ref_low}-{r.ref_high})")
            lines.append(f"  Urgency: {r.urgency.value} | Status: {r.status.value}")

        return "\n".join(lines)

    def _generate_mock_escalation_message(
        self,
        result: LabResult,
        level: int,
        target: str
    ) -> str:
        """Generate a mock escalation message."""
        return (
            f"ESCALATION ALERT: Unacknowledged {result.urgency.value} priority "
            f"{result.test_name} result for Patient {result.patient_id}. "
            f"Value: {result.value} {result.unit}. Please acknowledge and take action. "
            f"Escalated to: {target} (Level {level})"
        )

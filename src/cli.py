"""CLI interface for Lab Result Guardian."""

import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.table import Table
from rich import print as rprint

from src.config import get_config, Config, TimeoutConfig
from src.models import (
    LabResult,
    LabResultManager,
    LabResultState,
    UrgencyLevel,
)
from src.state_machine import LabResultStateMachine
from src.escalation import EscalationChain
from src.llm_reports import LLMReportGenerator


console = Console()


def load_lab_results_from_csv(csv_path: Path) -> LabResultManager:
    """Load lab results from CSV file."""
    import pandas as pd

    manager = LabResultManager()
    df = pd.read_csv(csv_path, index_col=False)

    for _, row in df.iterrows():
        result = LabResult(
            id=str(row["id"]),
            patient_id=str(row["patient_id"]),
            test_name=str(row["test_name"]),
            value=float(row["value"]),
            unit=str(row["unit"]),
            ref_low=float(row["ref_low"]),
            ref_high=float(row["ref_high"]),
            urgency=UrgencyLevel[row["urgency_level"]],
            ordering_provider=str(row["ordering_provider"]),
            responsible_provider=str(row["responsible_provider"]),
            status=LabResultState[row["status"]],
            published_at=datetime.fromisoformat(row["published_at"]),
            acknowledged_at=datetime.fromisoformat(row["acknowledged_at"]) if pd.notna(row.get("acknowledged_at")) else None,
            actioned_at=datetime.fromisoformat(row["actioned_at"]) if pd.notna(row.get("actioned_at")) else None,
        )
        manager.add_result(result)

    return manager


def check_abandonment(
    manager: LabResultManager,
    timeout_config: TimeoutConfig
) -> list[tuple[LabResult, float]]:
    """
    Check for abandoned lab results.

    Returns:
        List of (abandoned_result, age_minutes) tuples
    """
    abandoned = []
    now = datetime.now()

    for result in manager.get_results_by_state(LabResultState.PUBLISHED):
        age_minutes = (now - result.published_at).total_seconds() / 60

        timeout_map = {
            UrgencyLevel.CRITICAL: timeout_config.CRITICAL,
            UrgencyLevel.HIGH: timeout_config.HIGH,
            UrgencyLevel.MEDIUM: timeout_config.MEDIUM,
            UrgencyLevel.LOW: timeout_config.LOW,
        }
        timeout = timeout_map[result.urgency]

        if age_minutes > timeout:
            abandoned.append((result, age_minutes))

    return abandoned


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """Lab Result Guardian - Monitor critical lab results and detect abandonment."""
    pass


@cli.command()
@click.option(
    "--data",
    type=click.Path(exists=True, path_type=Path),
    default=Path("data/sample_lab_results.csv"),
    help="Path to lab results CSV file"
)
@click.option(
    "--urgency",
    type=click.Choice(["CRITICAL", "HIGH", "MEDIUM", "LOW", "ALL"], case_sensitive=False),
    default="ALL",
    help="Filter by urgency level"
)
@click.option(
    "--json-output",
    is_flag=True,
    help="Output as JSON"
)
def status(data: Path, urgency: str, json_output: bool):
    """Show current abandoned lab results."""
    config = get_config()

    try:
        manager = load_lab_results_from_csv(data)
    except Exception as e:
        console.print(f"[red]Error loading data: {e}[/red]")
        sys.exit(1)

    abandoned = check_abandonment(manager, config.timeout)

    if urgency != "ALL":
        abandoned = [(r, age) for r, age in abandoned if r.urgency.value == urgency.upper()]

    if json_output:
        output = [
            {
                "id": r.id,
                "patient_id": r.patient_id,
                "test_name": r.test_name,
                "value": r.value,
                "unit": r.unit,
                "urgency": r.urgency.value,
                "age_minutes": round(age, 1),
                "published_at": r.published_at.isoformat(),
            }
            for r, age in abandoned
        ]
        console.print(json.dumps(output, indent=2, ensure_ascii=False))
    else:
        if not abandoned:
            console.print("[green]No abandoned lab results found.[/green]")
            return

        table = Table(title="Abandoned Lab Results")
        table.add_column("ID", style="cyan")
        table.add_column("Patient", style="magenta")
        table.add_column("Test", style="yellow")
        table.add_column("Value", style="red")
        table.add_column("Urgency", style="bold")
        table.add_column("Age (min)", style="red bold")

        for result, age_minutes in abandoned:
            table.add_row(
                result.id,
                result.patient_id,
                result.test_name,
                f"{result.value} {result.unit}",
                result.urgency.value,
                str(round(age_minutes, 1))
            )

        console.print(table)


@cli.command()
@click.option(
    "--data",
    type=click.Path(exists=True, path_type=Path),
    default=Path("data/sample_lab_results.csv"),
    help="Path to lab results CSV file"
)
@click.option(
    "--output",
    type=click.Path(path_type=Path),
    help="Save report to file"
)
@click.option(
    "--urgency",
    type=click.Choice(["CRITICAL", "HIGH", "MEDIUM", "LOW", "ALL"], case_sensitive=False),
    default="ALL",
    help="Filter by urgency level"
)
@click.option(
    "--use-llm",
    is_flag=True,
    default=False,
    help="Use LLM for report generation (requires ANTHROPIC_API_KEY)"
)
@click.option(
    "--streaming",
    is_flag=True,
    help="Stream LLM output"
)
def report(
    data: Path,
    output: Optional[Path],
    urgency: str,
    use_llm: bool,
    streaming: bool
):
    """Generate rescue report for abandoned lab results."""
    config = get_config()

    try:
        manager = load_lab_results_from_csv(data)
    except Exception as e:
        console.print(f"[red]Error loading data: {e}[/red]")
        sys.exit(1)

    abandoned = check_abandonment(manager, config.timeout)

    if urgency != "ALL":
        abandoned = [(r, age) for r, age in abandoned if r.urgency.value == urgency.upper()]

    if not abandoned:
        console.print("[green]No abandoned lab results to report.[/green]")
        return

    results = [r for r, _ in abandoned]

    if use_llm:
        generator = LLMReportGenerator()

        if streaming:
            console.print("[bold blue]Generating rescue report...[/bold blue]")
            full_text = ""
            for chunk in generator.generate_rescue_report_streaming(results):
                print(chunk, end="", flush=True)
                full_text += chunk
            print()
        else:
            full_text = generator.generate_rescue_report(results)
            console.print(full_text)
    else:
        # Structured report without LLM
        console.print("[bold red]=== Rescue Report (Structured Summary) ===[/bold red]\n")
        console.print(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

        critical = [(r, age) for r, age in abandoned if r.urgency == UrgencyLevel.CRITICAL]
        high = [(r, age) for r, age in abandoned if r.urgency == UrgencyLevel.HIGH]

        if critical:
            console.print("[bold red]CRITICAL Cases:[/bold red]")
            for result, age in critical:
                console.print(f"  - {result.test_name}: {result.value} {result.unit}")
                console.print(f"    Patient: {result.patient_id}, Age: {age:.1f} min")
            console.print()

        if high:
            console.print("[bold yellow]HIGH Priority Cases:[/bold yellow]")
            for result, age in high:
                console.print(f"  - {result.test_name}: {result.value} {result.unit}")
                console.print(f"    Patient: {result.patient_id}, Age: {age:.1f} min")
            console.print()

        medium_low = [(r, age) for r, age in abandoned if r.urgency in [UrgencyLevel.MEDIUM, UrgencyLevel.LOW]]
        if medium_low:
            console.print("[bold]Other Abandoned Results:[/bold]")
            for result, age in medium_low:
                console.print(f"  - {result.test_name}: {result.value} {result.unit} ({result.urgency.value})")

        # Build text report for file output
        lines = []
        lines.append("=== Rescue Report (Structured Summary) ===")
        lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

        if critical:
            lines.append("CRITICAL Cases:")
            for result, age in critical:
                lines.append(f"  - {result.test_name}: {result.value} {result.unit}")
                lines.append(f"    Patient: {result.patient_id}, Age: {age:.1f} min")
            lines.append("")

        if high:
            lines.append("HIGH Priority Cases:")
            for result, age in high:
                lines.append(f"  - {result.test_name}: {result.value} {result.unit}")
                lines.append(f"    Patient: {result.patient_id}, Age: {age:.1f} min")
            lines.append("")

        if medium_low:
            lines.append("Other Abandoned Results:")
            for result, age in medium_low:
                lines.append(f"  - {result.test_name}: {result.value} {result.unit} ({result.urgency.value})")

        full_text = "\n".join(lines)

    if output:
        output.write_text(full_text, encoding="utf-8")
        console.print(f"\n[green]Report saved to {output}[/green]")


@cli.command()
@click.option(
    "--data",
    type=click.Path(exists=True, path_type=Path),
    default=Path("data/sample_lab_results.csv"),
    help="Path to lab results CSV file"
)
@click.option(
    "--interval",
    type=int,
    default=60,
    help="Check interval in seconds"
)
@click.option(
    "--max-iterations",
    type=int,
    default=0,
    help="Maximum iterations (0 = infinite)"
)
@click.option(
    "--verbose",
    is_flag=True,
    help="Verbose output"
)
def monitor(data: Path, interval: int, max_iterations: int, verbose: bool):
    """Run continuous monitoring loop."""
    config = get_config()
    console.print(f"[bold green]Lab Result Guardian Monitor Started[/bold green]")
    console.print(f"Checking every {interval} seconds...")
    console.print(f"Data source: {data}")

    iteration = 0

    try:
        while True:
            iteration += 1
            if verbose:
                console.print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Checking...")

            try:
                manager = load_lab_results_from_csv(data)
            except Exception as e:
                console.print(f"[red]Error loading data: {e}[/red]")
                time.sleep(interval)
                continue

            abandoned = check_abandonment(manager, config.timeout)

            if abandoned:
                console.print(
                    f"[red]⚠ Found {len(abandoned)} abandoned result(s)[/red]"
                )
                for result, age in abandoned:
                    console.print(
                        f"  - {result.test_name} ({result.urgency.value}): "
                        f"Patient {result.patient_id}, Age: {age:.1f} min"
                    )
            else:
                if verbose:
                    console.print("[green]✓ No abandoned results[/green]")

            if max_iterations > 0 and iteration >= max_iterations:
                console.print("[bold]Max iterations reached. Exiting.[/bold]")
                break

            time.sleep(interval)

    except KeyboardInterrupt:
        console.print("\n[yellow]Monitoring stopped by user.[/yellow]")


@cli.command()
@click.option("--show", is_flag=True, help="Show current configuration")
@click.option("--timeout-critical", type=int, help="Set CRITICAL timeout in minutes")
@click.option("--timeout-high", type=int, help="Set HIGH timeout in minutes")
@click.option("--timeout-medium", type=int, help="Set MEDIUM timeout in minutes")
@click.option("--timeout-low", type=int, help="Set LOW timeout in minutes")
def config(
    show: bool,
    timeout_critical: Optional[int],
    timeout_high: Optional[int],
    timeout_medium: Optional[int],
    timeout_low: Optional[int]
):
    """Show or edit configuration."""
    cfg = get_config()

    if show or not any([timeout_critical, timeout_high, timeout_medium, timeout_low]):
        console.print("[bold]Current Configuration:[/bold]")
        console.print(f"  Timeout - CRITICAL: {cfg.timeout.CRITICAL} min")
        console.print(f"  Timeout - HIGH: {cfg.timeout.HIGH} min")
        console.print(f"  Timeout - MEDIUM: {cfg.timeout.MEDIUM} min")
        console.print(f"  Timeout - LOW: {cfg.timeout.LOW} min")
        console.print(f"  Check Interval: {cfg.monitor.check_interval} sec")
        console.print(f"  LLM API Key: {'[green]Set[/green]' if cfg.llm.api_key else '[red]Not set[/red]'}")
        console.print(f"  LLM Model: {cfg.llm.model}")

    if timeout_critical is not None:
        cfg.timeout.CRITICAL = timeout_critical
        console.print(f"[green]Updated CRITICAL timeout to {timeout_critical} min[/green]")
    if timeout_high is not None:
        cfg.timeout.HIGH = timeout_high
        console.print(f"[green]Updated HIGH timeout to {timeout_high} min[/green]")
    if timeout_medium is not None:
        cfg.timeout.MEDIUM = timeout_medium
        console.print(f"[green]Updated MEDIUM timeout to {timeout_medium} min[/green]")
    if timeout_low is not None:
        cfg.timeout.LOW = timeout_low
        console.print(f"[green]Updated LOW timeout to {timeout_low} min[/green]")


if __name__ == "__main__":
    cli()

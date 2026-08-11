"""CLI Entrypoint for the Electoral Roll PDF-to-Excel Extraction Pipeline."""

import argparse
import sys
from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeRemainingColumn
from rich.table import Table

from src.config import DEFAULT_CONSTITUENCY, DEFAULT_PART_NO, OUTPUT_DIR
from src.models import ProgressUpdate
from src.pipeline import ElectoralRollPipeline

console = Console()


def main():
    parser = argparse.ArgumentParser(
        description="Extract structured elector records from Indian Form 20 Electoral Roll PDFs."
    )
    parser.add_argument("pdf_path", type=str, help="Path to input Electoral Roll PDF file")
    parser.add_argument(
        "-o", "--output-dir",
        type=str,
        default=str(OUTPUT_DIR),
        help="Directory to save output Excel files (default: ./output)"
    )
    parser.add_argument(
        "--constituency",
        type=str,
        default=DEFAULT_CONSTITUENCY,
        help=f"Assembly Constituency name (default: {DEFAULT_CONSTITUENCY})"
    )
    parser.add_argument(
        "--part-no",
        type=str,
        default=DEFAULT_PART_NO,
        help=f"Part Number (default: {DEFAULT_PART_NO})"
    )
    parser.add_argument(
        "--tier3-gemini-key",
        type=str,
        default=None,
        help="Optional Gemini Vision API key for Tier 3 escalation"
    )

    args = parser.parse_args()

    pdf_file = Path(args.pdf_path)
    if not pdf_file.exists():
        console.print(f"[bold red]Error: PDF file does not exist: {pdf_file}[/bold red]")
        sys.exit(1)

    console.print(Panel.fit(
        f"[bold blue]Electoral Roll PDF-to-Excel Extractor[/bold blue]\n"
        f"[cyan]Input PDF:[/cyan] {pdf_file.resolve()}\n"
        f"[cyan]Output Directory:[/cyan] {Path(args.output_dir).resolve()}\n"
        f"[cyan]Constituency:[/cyan] {args.constituency} | [cyan]Part:[/cyan] {args.part_no}",
        border_style="blue"
    ))

    pipeline = ElectoralRollPipeline(
        constituency=args.constituency,
        part_no=args.part_no
    )

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeRemainingColumn(),
        console=console
    ) as progress:
        task = progress.add_task("[yellow]Initializing extraction...", total=100)

        def progress_cb(update: ProgressUpdate):
            progress.update(
                task,
                completed=update.percentage,
                description=f"[yellow]{update.stage}[/yellow]: {update.message}"
            )

        try:
            result = pipeline.run(
                pdf_path=pdf_file,
                output_dir=args.output_dir,
                progress_callback=progress_cb
            )
        except Exception as e:
            console.print(f"[bold red]Pipeline failed with error:[/bold red] {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)

    # Print summary results table
    report = result["validation_report"]
    table = Table(title="Validation & Closure Report (Page 1/45 Ground Truth Anchor)", border_style="cyan")
    table.add_column("Metric", style="bold")
    table.add_column("Expected", justify="center")
    table.add_column("Extracted", justify="center")
    table.add_column("Match?", justify="center")

    gt = report.expected_totals
    ext = report.extracted_totals

    metrics = [
        ("Total Records", gt.total_electors, ext.get("total_electors", 0), report.match_results.get("total_electors", False)),
        ("Male", gt.male, ext.get("male", 0), report.match_results.get("male", False)),
        ("Female", gt.female, ext.get("female", 0), report.match_results.get("female", False)),
        ("Third Gender", gt.third_gender, ext.get("third_gender", 0), report.match_results.get("third_gender", False)),
        ("Additions", gt.additions, ext.get("additions", 0), report.match_results.get("additions", False)),
        ("Deletions", gt.deletions, ext.get("deletions", 0), report.match_results.get("deletions", False)),
        ("Modifications (#)", gt.modifications, ext.get("modifications", 0), report.match_results.get("modifications", False)),
    ]

    for label, expected, extracted, match in metrics:
        match_str = "[bold green]YES[/bold green]" if match else "[bold red]NO[/bold red]"
        table.add_row(label, str(expected), str(extracted), match_str)

    console.print("\n", table)

    # Closure equation
    closure_str = (
        f"[bold green]PASSED[/bold green]" if report.closure_assertion_passed else "[bold red]FAILED[/bold red]"
    )
    console.print(
        f"\n[bold]Closure Assertion:[/bold] {result['valid_records_count']} (Valid) + {result['errors_count']} (Errors) = {result['total_cards_detected']} (Detected Cards) [{closure_str}]"
    )

    console.print("\n[bold green]Output Excel Files Generated:[/bold green]")
    for key, fpath in result["output_files"].items():
        console.print(f" - [cyan]{key}:[/cyan] {fpath}")


if __name__ == "__main__":
    main()

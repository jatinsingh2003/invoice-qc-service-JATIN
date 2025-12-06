"""
CLI entrypoint for the Invoice QC Service.
"""

import json
import sys
from pathlib import Path
from typing import Optional

import click

from invoice_qc.extractor import InvoiceExtractor
from invoice_qc.validator import InvoiceValidator


@click.group()
def cli():
    """Invoice QC Service - Extract and validate invoice data from PDFs."""
    pass


@cli.command()
@click.option('--pdf-dir', required=True, type=click.Path(exists=True, file_okay=False, dir_okay=True, path_type=Path),
              help='Directory containing PDF invoice files')
@click.option('--output', required=True, type=click.Path(path_type=Path),
              help='Output JSON file path for extracted invoices')
def extract(pdf_dir: Path, output: Path):
    """Extract invoice data from PDFs and save to JSON."""
    click.echo(f"Extracting invoices from {pdf_dir}...")
    
    extractor = InvoiceExtractor()
    invoices = extractor.extract_from_directory(pdf_dir)
    
    if not invoices:
        click.echo("No invoices extracted. Check PDF files and try again.", err=True)
        sys.exit(1)
    
    extractor.save_to_json(invoices, output)
    click.echo(f"✓ Successfully extracted {len(invoices)} invoice(s) to {output}")


@cli.command()
@click.option('--input', required=True, type=click.Path(exists=True, file_okay=True, dir_okay=False, path_type=Path),
              help='Input JSON file containing invoice data')
@click.option('--report', required=True, type=click.Path(path_type=Path),
              help='Output JSON file path for validation report')
def validate(input: Path, report: Path):
    """Validate invoice data from JSON file."""
    click.echo(f"Validating invoices from {input}...")
    
    # Load invoices
    with open(input, 'r', encoding='utf-8') as f:
        invoices = json.load(f)
    
    if not invoices:
        click.echo("No invoices found in input file.", err=True)
        sys.exit(1)
    
    # Validate
    validator = InvoiceValidator()
    results = validator.validate_batch(invoices)
    
    # Save report
    with open(report, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    # Print summary
    _print_validation_summary(results)
    
    # Exit with error code if there are invalid invoices
    if results['invalid_invoices'] > 0:
        sys.exit(1)


@cli.command()
@click.option('--pdf-dir', required=True, type=click.Path(exists=True, file_okay=False, dir_okay=True, path_type=Path),
              help='Directory containing PDF invoice files')
@click.option('--report', required=True, type=click.Path(path_type=Path),
              help='Output JSON file path for validation report')
@click.option('--intermediate-json', type=click.Path(path_type=Path),
              help='Optional: Save intermediate extracted JSON (for debugging)')
def full_run(pdf_dir: Path, report: Path, intermediate_json: Optional[Path]):
    """Extract invoices from PDFs and validate them (end-to-end)."""
    click.echo(f"Running full extraction and validation pipeline...")
    click.echo(f"PDF directory: {pdf_dir}")
    
    # Step 1: Extract
    click.echo("\n[Step 1/2] Extracting invoices from PDFs...")
    extractor = InvoiceExtractor()
    invoices = extractor.extract_from_directory(pdf_dir)
    
    if not invoices:
        click.echo("No invoices extracted. Check PDF files and try again.", err=True)
        sys.exit(1)
    
    click.echo(f"✓ Extracted {len(invoices)} invoice(s)")
    
    # Optionally save intermediate JSON
    if intermediate_json:
        extractor.save_to_json(invoices, intermediate_json)
        click.echo(f"✓ Saved intermediate JSON to {intermediate_json}")
    
    # Step 2: Validate
    click.echo("\n[Step 2/2] Validating invoices...")
    validator = InvoiceValidator()
    results = validator.validate_batch(invoices)
    
    # Save report
    with open(report, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    click.echo(f"✓ Validation complete. Report saved to {report}")
    
    # Print summary
    _print_validation_summary(results)
    
    # Exit with error code if there are invalid invoices
    if results['invalid_invoices'] > 0:
        sys.exit(1)


def _print_validation_summary(results: dict):
    """Print a human-readable validation summary."""
    click.echo("\n" + "="*60)
    click.echo("VALIDATION SUMMARY")
    click.echo("="*60)
    click.echo(f"Total invoices:     {results['total_invoices']}")
    click.echo(f"Valid invoices:     {results['valid_invoices']} ✓")
    click.echo(f"Invalid invoices:   {results['invalid_invoices']} ✗")
    
    if results['error_counts']:
        click.echo("\nTop errors:")
        # Sort by count, descending
        sorted_errors = sorted(
            results['error_counts'].items(),
            key=lambda x: x[1],
            reverse=True
        )
        for error, count in sorted_errors[:10]:  # Show top 10
            click.echo(f"  • {error}: {count}")
    
    click.echo("="*60)


if __name__ == '__main__':
    cli()


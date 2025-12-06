"""
Example test script to demonstrate the Invoice QC Service.
This creates sample invoice data and validates it.
"""

import json
from pathlib import Path
from invoice_qc.validator import InvoiceValidator

# Sample invoice data for testing
sample_invoices = [
    {
        "invoice_number": "INV-001",
        "invoice_date": "2024-01-10",
        "due_date": "2024-01-25",
        "seller_name": "ACME Corporation",
        "seller_address": "123 Business St, City, Country",
        "seller_tax_id": "VAT123456",
        "buyer_name": "Example Ltd",
        "buyer_address": "456 Customer Ave, City, Country",
        "buyer_tax_id": "VAT789012",
        "currency": "EUR",
        "net_total": 1000.0,
        "tax_amount": 200.0,
        "gross_total": 1200.0,
        "payment_terms": "Net 30",
        "line_items": [
            {
                "description": "Product A",
                "quantity": 10,
                "unit_price": 50.0,
                "line_total": 500.0
            },
            {
                "description": "Product B",
                "quantity": 10,
                "unit_price": 50.0,
                "line_total": 500.0
            }
        ]
    },
    {
        "invoice_number": "INV-002",
        "invoice_date": "2024-01-15",
        "seller_name": "Tech Solutions Inc",
        "buyer_name": "Global Corp",
        "currency": "USD",
        "net_total": 500.0,
        "tax_amount": 50.0,
        "gross_total": 550.0,
        "line_items": []
    },
    # Invalid invoice - missing required fields
    {
        "invoice_number": "",
        "invoice_date": "2024-01-20",
        "seller_name": "Bad Company",
        "buyer_name": "Customer",
        "currency": "INVALID",
        "net_total": -100.0,
        "gross_total": 100.0
    }
]


def test_validation():
    """Test the validation system with sample data."""
    print("Testing Invoice Validation System")
    print("=" * 60)
    
    validator = InvoiceValidator()
    results = validator.validate_batch(sample_invoices)
    
    print(f"\nTotal invoices: {results['total_invoices']}")
    print(f"Valid invoices: {results['valid_invoices']}")
    print(f"Invalid invoices: {results['invalid_invoices']}")
    
    if results['error_counts']:
        print("\nError Summary:")
        for error, count in results['error_counts'].items():
            print(f"  • {error}: {count}")
    
    print("\nDetailed Results:")
    for result in results['results']:
        status = "✓ VALID" if result['is_valid'] else "✗ INVALID"
        print(f"\n{status} - Invoice: {result['invoice_id']}")
        if result['errors']:
            for error in result['errors']:
                print(f"    - {error}")
    
    # Save results
    output_file = Path("test_validation_results.json")
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"\n✓ Results saved to {output_file}")


if __name__ == "__main__":
    test_validation()


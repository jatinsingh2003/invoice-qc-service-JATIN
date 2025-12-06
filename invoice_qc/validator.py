"""
Validation core module for validating invoice data against business rules.
"""

from typing import List, Dict, Optional
from datetime import date, datetime
from decimal import Decimal
from collections import defaultdict

# Note: Schema models are available for type hints but validation works with dicts
# from invoice_qc.schema import Invoice, LineItem


class ValidationError:
    """Represents a single validation error."""
    
    def __init__(self, rule_type: str, message: str, field: Optional[str] = None):
        self.rule_type = rule_type  # 'completeness', 'format', 'business', 'anomaly'
        self.message = message
        self.field = field
    
    def __str__(self):
        return f"{self.rule_type}: {self.message}" + (f" (field: {self.field})" if self.field else "")
    
    def to_dict(self):
        return {
            "rule_type": self.rule_type,
            "message": self.message,
            "field": self.field
        }


class InvoiceValidator:
    """Validates invoice data against defined rules."""
    
    VALID_CURRENCIES = {'EUR', 'USD', 'INR', 'GBP', 'CAD', 'AUD', 'JPY', 'CHF'}
    TOLERANCE = Decimal('0.01')  # Tolerance for floating point comparisons
    
    def __init__(self):
        self.seen_invoices = set()  # Track for duplicate detection
    
    def reset(self):
        """Reset the validator state (clears seen invoices for duplicate detection)."""
        self.seen_invoices.clear()
    
    def validate(self, invoice_data: Dict) -> Dict:
        """
        Validate a single invoice and return validation results.
        
        Returns:
            {
                "invoice_id": str,
                "is_valid": bool,
                "errors": List[str]
            }
        """
        errors = []
        invoice_id = invoice_data.get('invoice_number', 'UNKNOWN')
        
        # Completeness rules
        errors.extend(self._validate_completeness(invoice_data))
        
        # Format/type rules
        errors.extend(self._validate_formats(invoice_data))
        
        # Business rules
        errors.extend(self._validate_business_rules(invoice_data))
        
        # Anomaly/duplicate rules
        errors.extend(self._validate_anomalies(invoice_data))
        
        return {
            "invoice_id": invoice_id,
            "is_valid": len(errors) == 0,
            "errors": [str(e) for e in errors],
            "error_details": [e.to_dict() for e in errors]
        }
    
    def validate_batch(self, invoices: List[Dict]) -> Dict:
        """
        Validate a batch of invoices and return aggregated results.
        
        Returns:
            {
                "total_invoices": int,
                "valid_invoices": int,
                "invalid_invoices": int,
                "error_counts": Dict[str, int],
                "results": List[Dict]
            }
        """
        results = []
        error_counts = defaultdict(int)
        
        for invoice_data in invoices:
            result = self.validate(invoice_data)
            results.append(result)
            
            if not result['is_valid']:
                for error in result['errors']:
                    error_counts[error] += 1
        
        valid_count = sum(1 for r in results if r['is_valid'])
        invalid_count = len(results) - valid_count
        
        return {
            "total_invoices": len(invoices),
            "valid_invoices": valid_count,
            "invalid_invoices": invalid_count,
            "error_counts": dict(error_counts),
            "results": results
        }
    
    def _validate_completeness(self, invoice_data: Dict) -> List[ValidationError]:
        """Validate completeness rules - required fields must be present."""
        errors = []
        
        # Rule 1: Invoice number must be present and non-empty
        if not invoice_data.get('invoice_number') or not str(invoice_data['invoice_number']).strip():
            errors.append(ValidationError(
                'completeness',
                'missing_field: invoice_number',
                'invoice_number'
            ))
        
        # Rule 2: Invoice date must be present
        if not invoice_data.get('invoice_date'):
            errors.append(ValidationError(
                'completeness',
                'missing_field: invoice_date',
                'invoice_date'
            ))
        
        # Rule 3: Seller name must be present and non-empty
        if not invoice_data.get('seller_name') or not str(invoice_data['seller_name']).strip():
            errors.append(ValidationError(
                'completeness',
                'missing_field: seller_name',
                'seller_name'
            ))
        
        # Rule 4: Buyer name must be present and non-empty
        if not invoice_data.get('buyer_name') or not str(invoice_data['buyer_name']).strip():
            errors.append(ValidationError(
                'completeness',
                'missing_field: buyer_name',
                'buyer_name'
            ))
        
        # Rule 5: Currency must be present
        if not invoice_data.get('currency'):
            errors.append(ValidationError(
                'completeness',
                'missing_field: currency',
                'currency'
            ))
        
        # Rule 6: Gross total must be present
        if invoice_data.get('gross_total') is None:
            errors.append(ValidationError(
                'completeness',
                'missing_field: gross_total',
                'gross_total'
            ))
        
        return errors
    
    def _validate_formats(self, invoice_data: Dict) -> List[ValidationError]:
        """Validate format and type rules."""
        errors = []
        
        # Rule 1: Currency must be in valid set
        currency = invoice_data.get('currency')
        if currency and currency.upper() not in self.VALID_CURRENCIES:
            errors.append(ValidationError(
                'format',
                f'invalid_currency: {currency} (must be one of {", ".join(self.VALID_CURRENCIES)})',
                'currency'
            ))
        
        # Rule 2: Invoice date must be parseable and within reasonable range
        invoice_date = invoice_data.get('invoice_date')
        if invoice_date:
            try:
                if isinstance(invoice_date, str):
                    dt = datetime.strptime(invoice_date, '%Y-%m-%d').date()
                elif isinstance(invoice_date, date):
                    dt = invoice_date
                else:
                    raise ValueError("Invalid date format")
                
                # Check if date is within reasonable range (e.g., 2000-2100)
                if dt.year < 2000 or dt.year > 2100:
                    errors.append(ValidationError(
                        'format',
                        f'invoice_date out of range: {invoice_date}',
                        'invoice_date'
                    ))
            except (ValueError, TypeError) as e:
                errors.append(ValidationError(
                    'format',
                    f'invalid_date_format: invoice_date ({invoice_date})',
                    'invoice_date'
                ))
        
        # Rule 3: Due date must be parseable if present
        due_date = invoice_data.get('due_date')
        if due_date:
            try:
                if isinstance(due_date, str):
                    datetime.strptime(due_date, '%Y-%m-%d').date()
                elif not isinstance(due_date, date):
                    raise ValueError("Invalid date format")
            except (ValueError, TypeError):
                errors.append(ValidationError(
                    'format',
                    f'invalid_date_format: due_date ({due_date})',
                    'due_date'
                ))
        
        # Rule 4: Totals must be numeric and non-negative
        for field in ['net_total', 'tax_amount', 'gross_total']:
            value = invoice_data.get(field)
            if value is not None:
                try:
                    num_value = Decimal(str(value))
                    if num_value < 0:
                        errors.append(ValidationError(
                            'format',
                            f'negative_value: {field} cannot be negative',
                            field
                        ))
                except (ValueError, InvalidOperation):
                    errors.append(ValidationError(
                        'format',
                        f'invalid_numeric_format: {field} must be a number',
                        field
                    ))
        
        return errors
    
    def _validate_business_rules(self, invoice_data: Dict) -> List[ValidationError]:
        """Validate business logic rules."""
        errors = []
        
        # Rule 1: Sum of line item totals should approximately equal net total
        line_items = invoice_data.get('line_items', [])
        net_total = invoice_data.get('net_total')
        
        if line_items and net_total is not None:
            try:
                line_items_sum = sum(
                    Decimal(str(item.get('line_total', 0)))
                    for item in line_items
                )
                net_total_decimal = Decimal(str(net_total))
                
                if abs(line_items_sum - net_total_decimal) > self.TOLERANCE:
                    errors.append(ValidationError(
                        'business',
                        f'totals_mismatch: sum of line items ({line_items_sum}) does not match net_total ({net_total_decimal})',
                        'line_items'
                    ))
            except (ValueError, InvalidOperation):
                pass  # Already caught in format validation
        
        # Rule 2: net_total + tax_amount should approximately equal gross_total
        net_total = invoice_data.get('net_total')
        tax_amount = invoice_data.get('tax_amount', 0)
        gross_total = invoice_data.get('gross_total')
        
        if net_total is not None and gross_total is not None:
            try:
                net_decimal = Decimal(str(net_total))
                tax_decimal = Decimal(str(tax_amount))
                gross_decimal = Decimal(str(gross_total))
                calculated_gross = net_decimal + tax_decimal
                
                if abs(calculated_gross - gross_decimal) > self.TOLERANCE:
                    errors.append(ValidationError(
                        'business',
                        f'totals_mismatch: net_total ({net_decimal}) + tax_amount ({tax_decimal}) = {calculated_gross}, but gross_total = {gross_decimal}',
                        'gross_total'
                    ))
            except (ValueError, InvalidOperation):
                pass  # Already caught in format validation
        
        # Rule 3: Due date must be on or after invoice date
        invoice_date = invoice_data.get('invoice_date')
        due_date = invoice_data.get('due_date')
        
        if invoice_date and due_date:
            try:
                if isinstance(invoice_date, str):
                    inv_dt = datetime.strptime(invoice_date, '%Y-%m-%d').date()
                else:
                    inv_dt = invoice_date
                
                if isinstance(due_date, str):
                    due_dt = datetime.strptime(due_date, '%Y-%m-%d').date()
                else:
                    due_dt = due_date
                
                if due_dt < inv_dt:
                    errors.append(ValidationError(
                        'business',
                        f'invalid_date_relationship: due_date ({due_date}) must be on or after invoice_date ({invoice_date})',
                        'due_date'
                    ))
            except (ValueError, TypeError):
                pass  # Already caught in format validation
        
        return errors
    
    def _validate_anomalies(self, invoice_data: Dict) -> List[ValidationError]:
        """Validate anomaly and duplicate detection rules."""
        errors = []
        
        # Rule 1: Detect duplicate invoices (same invoice number + seller + date)
        invoice_number = invoice_data.get('invoice_number')
        seller_name = invoice_data.get('seller_name')
        invoice_date = invoice_data.get('invoice_date')
        
        if invoice_number and seller_name and invoice_date:
            try:
                # Normalize for comparison
                if isinstance(invoice_date, str):
                    date_str = invoice_date
                else:
                    date_str = invoice_date.strftime('%Y-%m-%d')
                
                invoice_key = (
                    str(invoice_number).strip().upper(),
                    str(seller_name).strip().upper(),
                    date_str
                )
                
                if invoice_key in self.seen_invoices:
                    errors.append(ValidationError(
                        'anomaly',
                        f'duplicate_invoice: invoice with number {invoice_number}, seller {seller_name}, and date {invoice_date} already exists',
                        'invoice_number'
                    ))
                else:
                    self.seen_invoices.add(invoice_key)
            except Exception:
                pass  # Skip if we can't create a key
        
        # Rule 2: Totals should not be negative (also checked in format, but double-check here)
        for field in ['net_total', 'tax_amount', 'gross_total']:
            value = invoice_data.get(field)
            if value is not None:
                try:
                    if Decimal(str(value)) < 0:
                        errors.append(ValidationError(
                            'anomaly',
                            f'negative_total: {field} is negative ({value})',
                            field
                        ))
                except (ValueError, InvalidOperation):
                    pass
        
        return errors


"""
PDF extraction module for converting invoice PDFs to structured JSON.
"""

import re
import json
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime
from decimal import Decimal, InvalidOperation

import pdfplumber


class InvoiceExtractor:
    """Extracts structured data from invoice PDF files."""
    
    # Common patterns for finding invoice fields (English + German)
    PATTERNS = {
        'invoice_number': [
            # English patterns
            r'invoice\s*(?:number|no|#|num)[\s:]*([A-Z0-9\-]+)',
            r'inv\s*(?:number|no|#|num)[\s:]*([A-Z0-9\-]+)',
            r'invoice[\s:]*([A-Z0-9\-]+)',
            # German patterns
            r'bestellung\s*([A-Z0-9\-]+)',  # "Bestellung AUFNR89493"
            r'(?:rechnung|rechnungsnummer|rn)[\s:]*([A-Z0-9\-]+)',
            r'aufnr\s*([A-Z0-9]+)',  # Order number pattern
        ],
        'invoice_date': [
            # English patterns
            r'invoice\s*date[\s:]*(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})',
            r'date[\s:]*(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})',
            # German patterns (DD.MM.YYYY format)
            r'vom\s*(\d{1,2}\.\d{1,2}\.\d{2,4})',  # "vom 18.08.2025"
            r'datum[\s:]*(\d{1,2}\.\d{1,2}\.\d{2,4})',
            r'rechnungsdatum[\s:]*(\d{1,2}\.\d{1,2}\.\d{2,4})',
            # Generic date patterns
            r'(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{2,4})',
        ],
        'due_date': [
            # English patterns
            r'due\s*date[\s:]*(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})',
            r'payment\s*due[\s:]*(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})',
            # German patterns
            r'fälligkeitsdatum[\s:]*(\d{1,2}\.\d{1,2}\.\d{2,4})',
            r'zahlungsziel[\s:]*(\d{1,2}\.\d{1,2}\.\d{2,4})',
        ],
        'seller_name': [
            # English patterns
            r'(?:from|seller|vendor|supplier)[\s:]*([A-Z][A-Za-z\s&.,]+)',
            # German patterns
            r'(?:von|lieferant|verkäufer)[\s:]*([A-Z][A-Za-z\s&.,]+)',
            r'([A-Z][A-Za-z\s&.,]+)\s*\(Deutschland\)',  # "SuppliesEquip (Deutschland)"
        ],
        'buyer_name': [
            # English patterns
            r'(?:to|buyer|customer|bill\s*to)[\s:]*([A-Z][A-Za-z\s&.,]+)',
            # German patterns
            r'(?:an|kunde|käufer)[\s:]*([A-Z][A-Za-z\s&.,]+)',
            r'kundennachrift[\s:]*([A-Z][A-Za-z\s&.,]+)',
            r'liefern\s*an[\s:]*([A-Z][A-Za-z\s&.,]+)',
        ],
        'tax_id': [
            # English patterns
            r'(?:vat|tax|gst)\s*(?:id|number|no)[\s:]*([A-Z0-9\-]+)',
            r'tax\s*id[\s:]*([A-Z0-9\-]+)',
            # German patterns
            r'ust[\.\-]?id[\s:]*([A-Z0-9\-]+)',
            r'umsatzsteuer[\.\-]?id[\s:]*([A-Z0-9\-]+)',
            r'steuernummer[\s:]*([A-Z0-9\-]+)',
        ],
        'currency': [
            # English patterns
            r'currency[\s:]*([A-Z]{3})',
            r'([A-Z]{3})\s*(?:total|amount)',
            # German patterns
            r'([A-Z]{3})\s*(?:gesamt|betrag|wert)',
            r'preis\s*in\s*([A-Z]{3})',  # "Preis in EUR"
        ],
        'net_total': [
            # English patterns
            r'net\s*(?:total|amount)[\s:]*([\d,]+\.?\d*)',
            r'subtotal[\s:]*([\d,]+\.?\d*)',
            # German patterns
            r'gesamtwert[\s:]*([\d,]+\.?\d*)',  # "Gesamtwert" (before tax)
            r'nettobetrag[\s:]*([\d,]+\.?\d*)',
            r'zwischensumme[\s:]*([\d,]+\.?\d*)',
        ],
        'tax_amount': [
            # English patterns
            r'tax\s*(?:amount|total)[\s:]*([\d,]+\.?\d*)',
            r'vat\s*(?:amount|total)[\s:]*([\d,]+\.?\d*)',
            # German patterns
            r'mwst[\.\s]*\d+[,\s]*%[\s:]*([A-Z]{3})?\s*([\d,]+\.?\d*)',  # "MwSt. 19,00% EUR 50,16"
            r'umsatzsteuer[\s:]*([\d,]+\.?\d*)',
            r'mwst[\s:]*([\d,]+\.?\d*)',
        ],
        'gross_total': [
            # English patterns
            r'gross\s*(?:total|amount)[\s:]*([\d,]+\.?\d*)',
            r'total\s*(?:amount|due|payable)[\s:]*([\d,]+\.?\d*)',
            r'total[\s:]*([\d,]+\.?\d*)',
            # German patterns
            r'gesamtwert\s*inkl[\.]?\s*mwst[\s:]*([A-Z]{3})?\s*([\d,]+\.?\d*)',  # "Gesamtwert inkl. MwSt. EUR 314,16"
            r'endbetrag[\s:]*([\d,]+\.?\d*)',
            r'bruttobetrag[\s:]*([\d,]+\.?\d*)',
        ],
    }
    
    # Known currency codes
    VALID_CURRENCIES = {'EUR', 'USD', 'INR', 'GBP', 'CAD', 'AUD', 'JPY', 'CHF'}
    
    def __init__(self):
        self.extracted_invoices = []
    
    def extract_from_pdf(self, pdf_path: Path) -> Dict:
        """Extract invoice data from a single PDF file."""
        text = self._extract_text_from_pdf(pdf_path)
        if not text:
            return None
        
        invoice_data = {
            'invoice_number': self._extract_invoice_number(text),
            'external_reference': self._extract_external_reference(text),
            'seller_name': self._extract_seller_name(text),
            'seller_address': self._extract_address(text, 'seller'),
            'seller_tax_id': self._extract_tax_id(text, 'seller'),
            'buyer_name': self._extract_buyer_name(text),
            'buyer_address': self._extract_address(text, 'buyer'),
            'buyer_tax_id': self._extract_tax_id(text, 'buyer'),
            'invoice_date': self._extract_date(text, 'invoice_date'),
            'due_date': self._extract_date(text, 'due_date'),
            'currency': self._extract_currency(text),
            'net_total': self._extract_amount(text, 'net_total'),
            'tax_amount': self._extract_amount(text, 'tax_amount'),
            'gross_total': self._extract_amount(text, 'gross_total'),
            'payment_terms': self._extract_payment_terms(text),
            'line_items': self._extract_line_items(text),
        }
        
        return invoice_data
    
    def extract_from_directory(self, pdf_dir: Path) -> List[Dict]:
        """Extract invoice data from all PDFs in a directory."""
        pdf_files = list(pdf_dir.glob("*.pdf"))
        invoices = []
        
        for pdf_path in pdf_files:
            try:
                invoice_data = self.extract_from_pdf(pdf_path)
                if invoice_data:
                    invoices.append(invoice_data)
            except Exception as e:
                print(f"Error processing {pdf_path.name}: {e}")
                continue
        
        return invoices
    
    def _extract_text_from_pdf(self, pdf_path: Path) -> str:
        """Extract all text from a PDF file."""
        text_parts = []
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
        except Exception as e:
            print(f"Error reading PDF {pdf_path}: {e}")
            return ""
        
        return "\n".join(text_parts)
    
    def _extract_invoice_number(self, text: str) -> Optional[str]:
        """Extract invoice number from text."""
        text_upper = text.upper()
        for pattern in self.PATTERNS['invoice_number']:
            match = re.search(pattern, text_upper, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        # Fallback: Look for order number patterns in German invoices
        # "Bestellung AUFNR89493 vom 18.08.2025"
        match = re.search(r'bestellung\s+([A-Z0-9]+)\s+vom', text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        return None
    
    def _extract_external_reference(self, text: str) -> Optional[str]:
        """Extract external reference number."""
        patterns = [
            r'reference[\s:]*([A-Z0-9\-]+)',
            r'ref\s*(?:no|number|#)[\s:]*([A-Z0-9\-]+)',
            r'po\s*(?:number|no|#)[\s:]*([A-Z0-9\-]+)',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return None
    
    def _extract_seller_name(self, text: str) -> Optional[str]:
        """Extract seller name from text."""
        for pattern in self.PATTERNS['seller_name']:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                name = match.group(1).strip()
                # Clean up common suffixes
                name = re.sub(r'\s+(GmbH|Ltd|Inc|LLC|AG|Corp|Corporation).*$', '', name, flags=re.IGNORECASE)
                return name
        
        # Fallback: Look for company name before address in German format
        # Pattern: "Company Name - Address"
        match = re.search(r'^([A-Z][A-Za-z\s&.,]+)\s*-\s*[A-Z]', text, re.MULTILINE | re.IGNORECASE)
        if match:
            return match.group(1).strip()
        
        return None
    
    def _extract_buyer_name(self, text: str) -> Optional[str]:
        """Extract buyer name from text."""
        for pattern in self.PATTERNS['buyer_name']:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                name = match.group(1).strip()
                # Clean up common suffixes
                name = re.sub(r'\s+(GmbH|Ltd|Inc|LLC|AG|Corp|Corporation).*$', '', name, flags=re.IGNORECASE)
                return name
        
        # Fallback for German: Look for "Bitte liefern Sie an:" (Please deliver to:)
        match = re.search(r'liefern\s*an[\s:]*([A-Z][A-Za-z\s&.,]+)', text, re.IGNORECASE | re.MULTILINE)
        if match:
            return match.group(1).strip()
        
        return None
    
    def _extract_address(self, text: str, party: str) -> Optional[str]:
        """Extract address for seller or buyer."""
        # Simple heuristic: look for multi-line address patterns
        patterns = [
            r'(?:seller|from|vendor)[\s:]*\n([A-Z0-9\s,\-\.]+(?:\n[A-Z0-9\s,\-\.]+){1,3})',
            r'(?:buyer|to|customer)[\s:]*\n([A-Z0-9\s,\-\.]+(?:\n[A-Z0-9\s,\-\.]+){1,3})',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
            if match:
                return match.group(1).strip().replace('\n', ', ')
        return None
    
    def _extract_tax_id(self, text: str, party: str) -> Optional[str]:
        """Extract tax/VAT ID."""
        for pattern in self.PATTERNS['tax_id']:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return None
    
    def _extract_date(self, text: str, date_type: str) -> Optional[str]:
        """Extract date and convert to ISO format."""
        patterns = self.PATTERNS.get(date_type, [])
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                date_str = match.group(1).strip()
                # Try to parse and format as ISO date
                # Include German format DD.MM.YYYY
                for fmt in ['%d.%m.%Y', '%d.%m.%y', '%d-%m-%Y', '%d/%m/%Y', '%m-%d-%Y', '%m/%d/%Y', '%Y-%m-%d', '%d-%m-%y', '%d/%m/%y']:
                    try:
                        dt = datetime.strptime(date_str, fmt)
                        return dt.strftime('%Y-%m-%d')
                    except ValueError:
                        continue
        return None
    
    def _extract_currency(self, text: str) -> Optional[str]:
        """Extract currency code."""
        for pattern in self.PATTERNS['currency']:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                currency = match.group(1).strip().upper()
                if currency in self.VALID_CURRENCIES:
                    return currency
        
        # Fallback: check for currency symbols
        if '€' in text or 'EUR' in text.upper():
            return 'EUR'
        elif '$' in text or 'USD' in text.upper():
            return 'USD'
        elif '₹' in text or 'INR' in text.upper():
            return 'INR'
        
        return None
    
    def _extract_amount(self, text: str, amount_type: str) -> Optional[float]:
        """Extract monetary amount."""
        patterns = self.PATTERNS.get(amount_type, [])
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                # Handle German format: comma as decimal separator
                # Pattern might have multiple groups, get the amount group
                if len(match.groups()) > 1:
                    # For patterns like "MwSt. 19,00% EUR 50,16", get the last group
                    amount_str = match.group(match.lastindex).replace('.', '').replace(',', '.').strip()
                else:
                    amount_str = match.group(1).replace('.', '').replace(',', '.').strip()
                
                try:
                    return float(amount_str)
                except ValueError:
                    continue
        
        # Fallback: look for numbers with currency symbols
        if amount_type == 'gross_total':
            # Look for the largest number that might be the total
            # Handle German number format (comma as decimal)
            amounts = re.findall(r'[\d,\.]+', text)
            if amounts:
                try:
                    # Convert German format (1.234,56) to float
                    converted = []
                    for a in amounts:
                        # If contains comma, it's likely German format
                        if ',' in a:
                            num = a.replace('.', '').replace(',', '.')
                        else:
                            num = a.replace(',', '')
                        try:
                            converted.append(float(num))
                        except ValueError:
                            pass
                    if converted:
                        return max(converted)
                except ValueError:
                    pass
        
        return None
    
    def _extract_payment_terms(self, text: str) -> Optional[str]:
        """Extract payment terms."""
        patterns = [
            # English patterns
            r'payment\s*terms[\s:]*([^\n]+)',
            r'terms[\s:]*([^\n]+)',
            # German patterns
            r'zahlungsbedingungen[\s:]*([^\n]+)',  # "Zahlungsbedingungen"
            r'zahlungsweise[\s:]*([^\n]+)',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return None
    
    def _extract_line_items(self, text: str) -> List[Dict]:
        """Extract line items from invoice text."""
        line_items = []
        
        # Try to find table-like structures
        # Look for patterns like: description quantity price total
        lines = text.split('\n')
        in_items_section = False
        
        for i, line in enumerate(lines):
            # Detect start of line items section (English + German)
            if re.search(r'(?:item|description|product|service|qty|quantity|price|total|pos|artikelbeschreibung|menge|preis|bestellwert)', line, re.IGNORECASE):
                in_items_section = True
                continue
            
            if in_items_section:
                # Try to parse line item
                # Pattern: description number number number
                parts = re.split(r'\s{2,}|\t', line.strip())
                if len(parts) >= 2:
                    try:
                        description = parts[0]
                        # Try to extract numbers (handle German format with comma as decimal)
                        numbers = re.findall(r'[\d,\.]+', line)
                        if len(numbers) >= 2:
                            # Handle German number format
                            def parse_german_number(num_str):
                                # If comma present, it's decimal separator (1.234,56)
                                if ',' in num_str:
                                    return float(num_str.replace('.', '').replace(',', '.'))
                                else:
                                    return float(num_str.replace(',', ''))
                            
                            # Extract line total (usually last number in the line)
                            line_total_str = numbers[-1] if len(numbers) > 0 else None
                            line_total = parse_german_number(line_total_str) if line_total_str else None
                            
                            # Try to find quantity and unit price
                            # For German invoices, might be in format: "4 VE" or "16,0000 pro 1 VE"
                            quantity = None
                            unit_price = None
                            
                            # Look for patterns like "64,00" at end (line total)
                            if line_total:
                                line_items.append({
                                    'description': description,
                                    'quantity': quantity,
                                    'unit_price': unit_price,
                                    'line_total': float(line_total)
                                })
                    except (ValueError, IndexError) as e:
                        continue
        
        return line_items
    
    def save_to_json(self, invoices: List[Dict], output_path: Path):
        """Save extracted invoices to JSON file."""
        # Convert dates and decimals to JSON-serializable format
        json_data = []
        for inv in invoices:
            json_inv = {}
            for key, value in inv.items():
                if value is None:
                    json_inv[key] = None
                elif isinstance(value, (int, float, str, list, dict)):
                    json_inv[key] = value
                else:
                    json_inv[key] = str(value)
            json_data.append(json_inv)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, indent=2, ensure_ascii=False)
        
        print(f"Saved {len(json_data)} invoices to {output_path}")


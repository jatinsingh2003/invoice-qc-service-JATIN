# Invoice QC Service

A comprehensive Invoice Extraction & Quality Control Service that reads invoice PDFs, extracts structured data, validates it against business rules, and exposes functionality via CLI and HTTP API.

## Overview

This service provides:
- **PDF Extraction**: Extracts structured data from invoice PDFs using text parsing and pattern matching
- **Data Validation**: Validates extracted data against completeness, format, business, and anomaly rules
- **CLI Tool**: Command-line interface for batch processing
- **HTTP API**: RESTful API for integration with other systems
- **Comprehensive Documentation**: Detailed schema and validation rule documentation

## Schema & Validation Design

### Invoice Schema

The invoice schema includes the following fields:

Core Identifiers
- **invoice_number** (required): Unique invoice identifier (e.g., "INV-001")
- **external_reference** (optional): External reference number (PO number, etc.)

Party Information
- **seller_name** (required): Name of the seller/vendor
- **seller_address** (optional): Seller's physical address
- **seller_tax_id** (optional): Seller's tax/VAT identification number
- **buyer_name** (required): Name of the buyer/customer
- **buyer_address** (optional): Buyer's physical address
- **buyer_tax_id** (optional): Buyer's tax/VAT identification number

Dates
- **invoice_date** (required): Date when the invoice was issued (ISO format: YYYY-MM-DD)
- **due_date** (optional): Payment due date (ISO format: YYYY-MM-DD)

Financial Information
- **currency** (required): Currency code (EUR, USD, INR, GBP, CAD, AUD, JPY, CHF)
- **net_total** (required): Total amount before tax
- **tax_amount** (optional, default: 0.0): Tax/VAT amount
- **gross_total** (required): Total amount including tax
- **payment_terms** (optional): Payment terms description

Line Items
- **line_items** (optional): List of invoice line items, each containing:
  - **description**: Product or service description
  - **quantity**: Quantity of items (optional)
  - **unit_price**: Price per unit (optional)
  - **line_total**: Total for this line item (required)

### Validation Rules

Completeness Rules (6 rules)

1. **Invoice Number Required**: Every invoice must have a non-empty `invoice_number`
   - *Rationale*: Invoice number is the primary identifier for tracking and reference

2. **Invoice Date Required**: Every invoice must have a valid `invoice_date`
   - *Rationale*: Invoice date is essential for accounting, tax, and payment tracking

3. **Seller Name Required**: `seller_name` must be present and non-empty
   - *Rationale*: Seller identification is required for legal and accounting purposes

4. **Buyer Name Required**: `buyer_name` must be present and non-empty
   - *Rationale*: Buyer identification is required for billing and record-keeping

5. **Currency Required**: `currency` must be present
   - *Rationale*: Currency is essential for financial calculations and reporting

6. **Gross Total Required**: `gross_total` must be present
   - *Rationale*: Total amount is critical for payment processing

Format/Type Rules (4 rules)

1. **Valid Currency Code**: Currency must be one of: EUR, USD, INR, GBP, CAD, AUD, JPY, CHF
   - *Rationale*: Ensures consistency and prevents invalid currency codes

2. **Valid Invoice Date Format**: Invoice date must be parseable and within reasonable range (2000-2100)
   - *Rationale*: Prevents invalid dates and ensures data quality

3. **Valid Due Date Format**: If present, due date must be parseable
   - *Rationale*: Ensures date consistency for payment tracking

4. **Non-Negative Totals**: `net_total`, `tax_amount`, and `gross_total` must be numeric and non-negative
   - *Rationale*: Negative amounts are invalid for invoices

Business Rules (3 rules)

1. **Line Items Sum Match**: Sum of line item totals should approximately equal `net_total` (within 0.01 tolerance)
   - *Rationale*: Ensures mathematical consistency between line items and totals

2. **Total Calculation Match**: `net_total + tax_amount` should approximately equal `gross_total` (within 0.01 tolerance)
   - *Rationale*: Validates the fundamental invoice calculation: Net + Tax = Gross

3. **Due Date After Invoice Date**: `due_date` must be on or after `invoice_date`
   - *Rationale*: Business logic - payment cannot be due before invoice is issued

Anomaly/Duplicate Rules (2 rules)

1. **No Duplicate Invoices**: No duplicate invoice (same invoice number + seller name + invoice date)
   - *Rationale*: Prevents duplicate processing and data integrity issues

2. **No Negative Totals**: Totals should not be negative (double-check)
   - *Rationale*: Additional safeguard against invalid financial data

## Architecture

### Folder Structure

```
invoice-qc-service/
├── invoice_qc/
│   ├── __init__.py          # Package initialization
│   ├── schema.py            # Pydantic models for invoice schema
│   ├── extractor.py         # PDF extraction logic
│   ├── validator.py         # Validation core
│   ├── cli.py               # CLI entrypoint
│   └── api.py               # FastAPI HTTP API
├── requirements.txt         # Python dependencies
├── README.md               # This file
└── .env.example            # Example environment variables (if needed)
```

### Component Overview

Extraction Pipeline (`extractor.py`)
- Uses `pdfplumber` to extract text from PDF files
- Applies regex patterns to identify and extract invoice fields
- **Multi-language support**: Handles English and German invoices
- Handles multiple date formats (DD/MM/YYYY, DD.MM.YYYY, etc.) and currency detection
- Supports German number format (comma as decimal separator: 1.234,56)
- Extracts line items from table-like structures
- Produces structured JSON output

Validation Core (`validator.py`)
- Implements all validation rules defined in the schema
- Provides per-invoice and batch validation
- Returns detailed error messages with rule types
- Tracks seen invoices for duplicate detection
- Aggregates validation results with error counts

CLI (`cli.py`)
- Three main commands:
  - `extract`: Extract invoices from PDFs
  - `validate`: Validate existing JSON invoice data
  - `full-run`: End-to-end extraction and validation
- Uses `click` for argument parsing
- Provides human-readable summaries
- Exits with non-zero code on validation failures

API (`api.py`)
- FastAPI-based REST API
- Endpoints:
  - `GET /health`: Health check
  - `POST /validate-json`: Validate invoice JSON objects
  - `POST /extract-pdf`: Extract from single PDF
  - `POST /extract-and-validate-pdfs`: Extract and validate multiple PDFs
- Handles file uploads via multipart form data
- Returns structured JSON responses

### System Flow Diagram

```
┌─────────────┐
│  PDF Files  │
└──────┬──────┘
       │
       ▼
┌─────────────────┐
│  PDF Extractor   │  (extractor.py)
│  - Text extract  │
│  - Pattern match │
│  - Field parse   │
└──────┬──────────┘
       │
       ▼
┌─────────────┐
│  JSON Data  │
└──────┬──────┘
       │
       ├─────────────────┐
       │                 │
       ▼                 ▼
┌──────────────┐  ┌──────────────┐
│  CLI Tool    │  │  HTTP API    │
│  (cli.py)    │  │  (api.py)    │
└──────┬───────┘  └──────┬───────┘
       │                 │
       └────────┬────────┘
                │
                ▼
       ┌─────────────────┐
       │   Validator     │  (validator.py)
       │  - Completeness │
       │  - Format       │
       │  - Business     │
       │  - Anomalies    │
       └────────┬────────┘
                │
                ▼
       ┌─────────────────┐
       │ Validation      │
       │ Report/Results  │
       └─────────────────┘
```

## Setup & Installation

### Prerequisites

- Python 3.8 or higher
- pip (Python package manager)

### Installation Steps

1. **Clone or navigate to the project directory**:
   ```bash
   cd invoice-qc-service
   ```

2. **Create a virtual environment** (recommended):
   ```bash
   python -m venv venv
   ```

3. **Activate the virtual environment**:
   - On Windows:
     ```bash
     venv\Scripts\activate
     ```
   - On Linux/Mac:
     ```bash
     source venv/bin/activate
     ```

4. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

### CLI Usage

Extract invoices from PDFs

```bash
python -m invoice_qc.cli extract --pdf-dir pdfs --output extracted_invoices.json
```

Validate existing invoice JSON

```bash
python -m invoice_qc.cli validate --input extracted_invoices.json --report validation_report.json
```

Full extraction and validation (end-to-end)

```bash
python -m invoice_qc.cli full-run --pdf-dir pdfs --report validation_report.json
```

With intermediate JSON saving (for debugging):

```bash
python -m invoice_qc.cli full-run --pdf-dir pdfs --report validation_report.json --intermediate-json extracted.json
```

### API Usage

Start the API server

```bash
uvicorn invoice_qc.api:app --reload
```

The API will be available at `http://localhost:8000`

API documentation (Swagger UI) is available at `http://localhost:8000/docs`

Example API Calls

**Health Check**:
```bash
curl http://localhost:8000/health
```

**Validate JSON invoices**:
```bash
curl -X POST http://localhost:8000/validate-json \
  -H "Content-Type: application/json" \
  -d '{
    "invoices": [
      {
        "invoice_number": "INV-001",
        "invoice_date": "2024-01-10",
        "seller_name": "ACME Corp",
        "buyer_name": "Example Ltd",
        "currency": "EUR",
        "net_total": 100.0,
        "tax_amount": 20.0,
        "gross_total": 120.0
      }
    ]
  }'
```

**Extract and validate PDFs**:
```bash
curl -X POST http://localhost:8000/extract-and-validate-pdfs \
  -F "files=@invoice1.pdf" \
  -F "files=@invoice2.pdf"
```

**Extract single PDF**:
```bash
curl -X POST http://localhost:8000/extract-pdf \
  -F "file=@invoice.pdf"
```

## AI Usage Notes

### Tools Used

- **ChatGPT/Claude**: Used for:
  - Initial project structure planning
  - Regex pattern suggestions for PDF extraction
  - FastAPI endpoint structure guidance
  - Pydantic model design patterns

### AI Assistance Areas

1. **Regex Patterns**: AI suggested initial regex patterns for invoice field extraction, which were then refined based on actual PDF structure
2. **FastAPI Structure**: AI provided scaffolding for FastAPI endpoints, which was customized for our specific use case
3. **Pydantic Models**: AI suggested base structure for data models, which was extended with our specific schema requirements

### AI Limitations Encountered

1. **PDF Extraction Patterns**: Initial AI-suggested regex patterns were too generic and missed invoice-specific variations. Manual refinement was needed to handle:
   - Different label formats ("Invoice No" vs "Invoice Number" vs "INV #")
   - Various date formats (DD-MM-YYYY, MM/DD/YYYY, etc.)
   - Currency detection with symbols vs codes
   - Multi-language pdf extraction(German)

2. **Validation Rule Implementation**: AI suggested a simple validation approach, but the actual implementation required:
   - Decimal precision handling for financial calculations
   - Duplicate detection with proper key normalization
   - More nuanced error categorization

3. **CLI Design**: AI suggested basic argparse, but `click` was chosen for better UX and maintainability

## Assumptions & Limitations

### Assumptions

1. **PDF Structure**: Assumes invoices have reasonably structured text (not scanned images without OCR)
2. **Language**: Assumes invoices are in English or use English labels
3. **Date Formats**: Supports common date formats but may miss unusual formats
4. **Currency**: Supports major currencies; may need extension for others
5. **Line Items**: Simple table extraction; complex nested structures may not be fully captured

### Limitations

1. **OCR Not Included**: Does not handle scanned PDFs (images). Would need OCR library like Tesseract for that.
2. **Multi-page Line Items**: Line items spanning multiple pages may not be fully captured
3. **Complex Tables**: Very complex or nested table structures may require more sophisticated parsing
4. **Language Support**: Currently supports English and German invoices; other languages would need pattern updates
5. **Partial Extraction**: Some fields may not be found in all PDFs due to format variations
6. **No Machine Learning**: Uses rule-based extraction; ML-based extraction could improve accuracy

### Edge Cases That May Break

1. **Unusual Date Formats**: Dates in non-standard formats may not be parsed correctly
2. **Missing Labels**: PDFs without clear labels (e.g., just numbers) may fail extraction
3. **Handwritten Elements**: Handwritten text in PDFs will not be extracted
4. **Encrypted PDFs**: Password-protected PDFs will fail
5. **Corrupted PDFs**: Malformed PDF files may cause errors
6. **Very Large PDFs**: Extremely large PDFs may have performance issues

## Integration into Larger Systems

### API Integration

The HTTP API can be integrated into larger document processing pipelines:

1. **After Document Processing**: Another service can call `POST /extract-and-validate-pdfs` after receiving invoice PDFs
2. **Queue-Based Processing**: The API can be called from message queue workers (e.g., Celery, RabbitMQ)
3. **Webhook Integration**: Can be triggered via webhooks from document storage systems (S3, Azure Blob, etc.)

### Example Integration Flow

```
Document Storage → Trigger → API Service → Validation → Results → Database/Notification
```

### Containerization

A `Dockerfile` can be added for easy deployment:

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY invoice_qc/ ./invoice_qc/
CMD ["uvicorn", "invoice_qc.api:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Future Enhancements

1. **Database Integration**: Store validation results in a database
2. **Cron Jobs**: Scheduled batch processing of invoice directories
3. **Dashboard**: Real-time monitoring of validation metrics
4. **Webhook Support**: Notify external systems of validation results
5. **Retry Logic**: Handle transient failures in extraction
6. **Caching**: Cache extraction results for duplicate PDFs

## License

This project is created as part of a take-home assignment.


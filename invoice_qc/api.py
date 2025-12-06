"""
FastAPI HTTP API for Invoice QC Service.
"""

import json
from pathlib import Path
from typing import List, Dict, Optional
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from invoice_qc.extractor import InvoiceExtractor
from invoice_qc.validator import InvoiceValidator

app = FastAPI(
    title="Invoice QC Service API",
    description="API for extracting and validating invoice data from PDFs",
    version="0.1.0"
)

extractor = InvoiceExtractor()
validator = InvoiceValidator()


class InvoiceList(BaseModel):
    """Request model for invoice validation."""
    invoices: List[Dict]


class HealthResponse(BaseModel):
    """Health check response."""
    status: str


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return {"status": "ok"}


@app.post("/validate-json")
async def validate_json(invoice_list: InvoiceList):
    """
    Validate a list of invoice JSON objects.
    
    Request body should contain:
    {
        "invoices": [
            {
                "invoice_number": "INV-001",
                "invoice_date": "2024-01-10",
                ...
            },
            ...
        ]
    }
    """
    try:
        results = validator.validate_batch(invoice_list.invoices)
        return results
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Validation error: {str(e)}")


@app.post("/extract-and-validate-pdfs")
async def extract_and_validate_pdfs(files: List[UploadFile] = File(...)):
    """
    Extract invoice data from uploaded PDFs and validate them.
    
    Accepts multiple PDF files via multipart form data.
    Returns both extracted data and validation results.
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")
    
    extracted_invoices = []
    temp_dir = Path("temp_uploads")
    temp_dir.mkdir(exist_ok=True)
    
    try:
        # Save uploaded files temporarily
        saved_files = []
        for file in files:
            if not file.filename.endswith('.pdf'):
                raise HTTPException(status_code=400, detail=f"File {file.filename} is not a PDF")
            
            file_path = temp_dir / file.filename
            with open(file_path, 'wb') as f:
                content = await file.read()
                f.write(content)
            saved_files.append(file_path)
        
        # Extract from all PDFs
        for file_path in saved_files:
            try:
                invoice_data = extractor.extract_from_pdf(file_path)
                if invoice_data:
                    extracted_invoices.append(invoice_data)
            except Exception as e:
                # Continue with other files even if one fails
                print(f"Error processing {file_path.name}: {e}")
        
        # Validate extracted invoices
        validation_results = validator.validate_batch(extracted_invoices)
        
        return {
            "extracted_invoices": extracted_invoices,
            "validation_results": validation_results
        }
    
    finally:
        # Clean up temporary files
        for file_path in saved_files:
            if file_path.exists():
                file_path.unlink()


@app.post("/extract-pdf")
async def extract_pdf(file: UploadFile = File(...)):
    """
    Extract invoice data from a single uploaded PDF.
    
    Returns the extracted invoice data as JSON.
    """
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="File must be a PDF")
    
    temp_dir = Path("temp_uploads")
    temp_dir.mkdir(exist_ok=True)
    file_path = temp_dir / file.filename
    
    try:
        # Save uploaded file
        with open(file_path, 'wb') as f:
            content = await file.read()
            f.write(content)
        
        # Extract
        invoice_data = extractor.extract_from_pdf(file_path)
        
        if not invoice_data:
            raise HTTPException(status_code=400, detail="Failed to extract invoice data from PDF")
        
        return invoice_data
    
    finally:
        # Clean up
        if file_path.exists():
            file_path.unlink()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)


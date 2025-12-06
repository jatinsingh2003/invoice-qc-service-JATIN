"""
Invoice schema definitions and data models.
"""

from typing import List, Optional
from pydantic import BaseModel, Field
from datetime import date
from decimal import Decimal


class LineItem(BaseModel):
    """Represents a single line item in an invoice."""
    description: str = Field(..., description="Product or service description")
    quantity: Optional[float] = Field(None, description="Quantity of items")
    unit_price: Optional[Decimal] = Field(None, description="Price per unit")
    line_total: Decimal = Field(..., description="Total for this line item")


class Invoice(BaseModel):
    """Main invoice data model following the designed schema."""
    
    # Identifiers
    invoice_number: str = Field(..., description="Unique invoice identifier")
    external_reference: Optional[str] = Field(None, description="External reference number")
    
    # Parties
    seller_name: str = Field(..., description="Name of the seller/vendor")
    seller_address: Optional[str] = Field(None, description="Seller's address")
    seller_tax_id: Optional[str] = Field(None, description="Seller's tax/VAT ID")
    buyer_name: str = Field(..., description="Name of the buyer/customer")
    buyer_address: Optional[str] = Field(None, description="Buyer's address")
    buyer_tax_id: Optional[str] = Field(None, description="Buyer's tax/VAT ID")
    
    # Dates
    invoice_date: date = Field(..., description="Date when invoice was issued")
    due_date: Optional[date] = Field(None, description="Payment due date")
    
    # Financial
    currency: str = Field(..., description="Currency code (EUR, USD, INR, etc.)")
    net_total: Decimal = Field(..., description="Total amount before tax")
    tax_amount: Decimal = Field(default=Decimal("0.0"), description="Tax amount")
    gross_total: Decimal = Field(..., description="Total amount including tax")
    payment_terms: Optional[str] = Field(None, description="Payment terms description")
    
    # Line items
    line_items: List[LineItem] = Field(default_factory=list, description="List of invoice line items")


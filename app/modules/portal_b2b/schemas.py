from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


class PortalCustomerProfileResponse(BaseModel):
    id: uuid.UUID
    company_name: str
    contact_name: str
    phone: str
    email: str | None
    industry: str
    packaging_machine_type: str | None
    unwind_direction_standard: int | None
    credit_blocked: bool


class PortalProformaResponse(BaseModel):
    """Customer-facing proforma excluding internal waste, raw cost, and factory margins."""

    id: uuid.UUID
    proforma_number: str
    product_title: str
    product_type: str
    quantity_labels: int
    is_official_vat: bool
    status: str
    finished_net_weight_kg: Decimal
    net_linear_meters: Decimal
    unit_price_per_kg_irr: Decimal
    unit_price_per_label_irr: Decimal
    unit_price_per_meter_irr: Decimal
    subtotal_irr: Decimal
    vat_irr: Decimal
    grand_total_irr: Decimal
    created_at: datetime


class PortalToolingResponse(BaseModel):
    id: uuid.UUID
    code: str
    tool_type: str
    name: str
    health_status: str


class PortalOneClickReorderRequest(BaseModel):
    tooling_id: uuid.UUID
    quantity_labels: int = Field(..., ge=1)
    is_official_vat: bool = True
    notes: str | None = None


class PortalOrderResponse(BaseModel):
    id: uuid.UUID
    order_number: str
    proforma_id: uuid.UUID
    job_type: str
    product_title: str
    product_type: str
    quantity_labels: int
    target_weight_kg: Decimal
    tooling_id: uuid.UUID | None
    station_status: str
    station_label_fa: str
    finance_gate_passed: bool
    proof_approved: bool
    prepress_approved: bool
    created_at: datetime


class PortalOrderTrackingResponse(BaseModel):
    order_id: uuid.UUID
    order_number: str
    current_station: str
    current_station_label_fa: str
    timeline: list[dict[str, Any]]


class PortalProofViewResponse(BaseModel):
    order_id: uuid.UUID
    order_number: str
    artwork_filename: str | None
    preflight_status: str
    preflight_summary: dict[str, Any]
    proof_sheet_filename: str | None
    proof_sheet_sha256: str | None
    proof_notes: str | None
    proof_sent_at: datetime | None
    proof_approved: bool
    customer_signer_name: str | None
    customer_signed_at: datetime | None
    customer_signature_hash: str | None


class PortalProofSignRequest(BaseModel):
    signer_full_name: str = Field(..., min_length=2, max_length=160)
    legal_acknowledgment_accepted: bool = Field(
        ...,
        description="Customer legally confirms text, dimensions, colors, and die lines.",
    )


class PortalCoaRollItem(BaseModel):
    slit_roll_barcode: str
    slit_width_mm: int
    roll_length_m: Decimal
    estimated_label_count: int
    unwind_direction: int
    net_weight_kg: Decimal
    gross_weight_kg: Decimal
    qc_status: str
    coa_certificate_no: str | None
    coa_issued_at: datetime | None
    coa_notes: str | None


class PortalDispatchSummary(BaseModel):
    dispatch_number: str
    total_net_weight_kg: Decimal
    total_gross_weight_kg: Decimal
    roll_count: int
    status: str
    vehicle_plate: str | None
    driver_name: str | None
    waybill_number: str | None
    dispatched_at: datetime | None


class PortalFinancialInvoiceItem(BaseModel):
    id: uuid.UUID
    invoice_number: str
    ledger_type: str
    order_id: uuid.UUID
    status: str
    scale_net_weight_kg: Decimal
    subtotal_irr: Decimal
    vat_irr: Decimal
    grand_total_irr: Decimal
    paid_amount_irr: Decimal
    prepayment_credited_irr: Decimal
    remaining_balance_irr: Decimal
    moadian_status: str
    moadian_tax_id_22: str | None
    issued_at: datetime


class PortalSayadiCheckItem(BaseModel):
    id: uuid.UUID
    sayadi_id_16: str
    bank_name: str
    check_number: str
    amount_irr: Decimal
    due_date: date
    receipt_image_filename: str | None
    status: str
    bounced_reason: str | None
    created_at: datetime


class PortalCheckCreateRequest(BaseModel):
    sayadi_id_16: str = Field(pattern=r"^\d{16}$")
    bank_name: str = Field(min_length=2, max_length=120)
    check_number: str = Field(min_length=2, max_length=48)
    amount_irr: Decimal = Field(gt=0)
    due_date: date
    invoice_id: uuid.UUID | None = None
    order_id: uuid.UUID | None = None
    receipt_image_filename: str | None = Field(default=None, max_length=255)


class PortalOnlinePaymentRequest(BaseModel):
    invoice_id: uuid.UUID
    amount_irr: Decimal = Field(gt=0)
    gateway_name: str = Field(default="SHAPARAK_PORTAL", max_length=64)


class PortalWalletResponse(BaseModel):
    company_name: str
    credit_limit_irr: Decimal
    current_debt_irr: Decimal
    credit_blocked: bool
    total_invoiced_irr: Decimal
    total_paid_irr: Decimal
    invoices: list[PortalFinancialInvoiceItem]
    checks: list[PortalSayadiCheckItem]

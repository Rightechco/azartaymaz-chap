from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class LedgerType(StrEnum):
    OFFICIAL_TAX = "OFFICIAL_TAX"
    MANAGEMENT_INTERNAL = "MANAGEMENT_INTERNAL"


class CheckStatus(StrEnum):
    REGISTERED = "REGISTERED"
    IN_CLEARING = "IN_CLEARING"
    CLEARED = "CLEARED"
    BOUNCED = "BOUNCED"


class TxDirection(StrEnum):
    INFLOW_CUSTOMER = "INFLOW_CUSTOMER"
    OUTFLOW_PURCHASE = "OUTFLOW_PURCHASE"
    OVERHEAD_EXPENSE = "OVERHEAD_EXPENSE"


class TxCategory(StrEnum):
    PREPAYMENT = "PREPAYMENT"
    FINAL_SETTLEMENT = "FINAL_SETTLEMENT"
    ONLINE_PORTAL = "ONLINE_PORTAL"
    CHECK_CLEARANCE = "CHECK_CLEARANCE"
    RAW_MATERIAL_PURCHASE = "RAW_MATERIAL_PURCHASE"
    PAYROLL_INSURANCE = "PAYROLL_INSURANCE"
    OTHER = "OTHER"


class MoadianSubmissionType(StrEnum):
    ORIGINAL = "ORIGINAL"
    CORRECTION = "CORRECTION"
    CANCELLATION = "CANCELLATION"


class InvoiceFromOrderRequest(BaseModel):
    order_id: uuid.UUID
    ledger_type: LedgerType = LedgerType.OFFICIAL_TAX
    commodity_code_13: str | None = Field(default=None, min_length=10, max_length=20)
    notes: str | None = Field(default=None, max_length=1000)


class InvoiceSettleRequest(BaseModel):
    amount_irr: Decimal = Field(gt=0)
    category: TxCategory = TxCategory.FINAL_SETTLEMENT
    reference_no: str | None = Field(default=None, max_length=120)
    description: str = Field(default="تسویه حساب فاکتور", min_length=2, max_length=500)


class FinancialInvoiceResponse(BaseModel):
    id: uuid.UUID
    invoice_number: str
    ledger_type: str
    order_id: uuid.UUID
    order_number: str | None = None
    customer_id: uuid.UUID
    customer_name: str | None = None
    dispatch_note_id: uuid.UUID | None
    status: str
    ordered_weight_kg: Decimal
    scale_net_weight_kg: Decimal
    weight_variance_pct: Decimal
    within_10pct_tolerance: bool
    unit_price_per_kg_irr: Decimal
    subtotal_irr: Decimal
    vat_irr: Decimal
    grand_total_irr: Decimal
    prepayment_credited_irr: Decimal
    paid_amount_irr: Decimal
    remaining_balance_irr: Decimal
    commodity_code_13: str
    buyer_national_id: str | None
    buyer_economic_code: str | None
    moadian_status: str
    moadian_tax_id_22: str | None
    moadian_ref_no: str | None
    issued_at: datetime
    notes: str | None
    created_at: datetime


class MoadianSubmitRequest(BaseModel):
    invoice_id: uuid.UUID
    submission_type: MoadianSubmissionType = MoadianSubmissionType.ORIGINAL
    commodity_code_13: str | None = Field(default=None, min_length=10, max_length=20)
    notes: str | None = Field(default=None, max_length=500)


class MoadianSubmissionResponse(BaseModel):
    id: uuid.UUID
    invoice_id: uuid.UUID
    invoice_number: str | None = None
    submission_type: str
    memory_id_6: str
    tax_id_22: str
    parent_tax_id_22: str | None
    commodity_code_13: str
    buyer_national_id: str | None
    buyer_economic_code: str | None
    signature_digest: str
    reference_number: str | None
    status: str
    error_message: str | None
    payload_json: dict[str, Any]
    submitted_at: datetime


class SayadiCheckCreateRequest(BaseModel):
    customer_id: uuid.UUID
    order_id: uuid.UUID | None = None
    invoice_id: uuid.UUID | None = None
    sayadi_id_16: str = Field(pattern=r"^\d{16}$")
    bank_name: str = Field(min_length=2, max_length=120)
    branch_name: str | None = Field(default=None, max_length=120)
    account_number: str | None = Field(default=None, max_length=64)
    check_number: str = Field(min_length=2, max_length=48)
    amount_irr: Decimal = Field(gt=0)
    due_date: date
    receipt_image_filename: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=1000)


class SayadiCheckStatusRequest(BaseModel):
    status: CheckStatus
    bounced_reason: str | None = Field(default=None, max_length=500)


class SayadiCheckResponse(BaseModel):
    id: uuid.UUID
    sayadi_id_16: str
    customer_id: uuid.UUID
    customer_name: str | None = None
    order_id: uuid.UUID | None
    invoice_id: uuid.UUID | None
    bank_name: str
    branch_name: str | None
    account_number: str | None
    check_number: str
    amount_irr: Decimal
    due_date: date
    receipt_image_filename: str | None
    status: str
    cleared_or_bounced_at: datetime | None
    bounced_reason: str | None
    notes: str | None
    created_at: datetime


class TreasuryTransactionCreateRequest(BaseModel):
    book_type: LedgerType = LedgerType.OFFICIAL_TAX
    direction: TxDirection
    category: TxCategory
    customer_id: uuid.UUID | None = None
    invoice_id: uuid.UUID | None = None
    amount_irr: Decimal = Field(gt=0)
    reference_no: str | None = Field(default=None, max_length=120)
    description: str = Field(min_length=2, max_length=1000)
    transaction_date: date | None = None


class TreasuryTransactionResponse(BaseModel):
    id: uuid.UUID
    transaction_number: str
    book_type: str
    direction: str
    category: str
    customer_id: uuid.UUID | None
    customer_name: str | None = None
    invoice_id: uuid.UUID | None
    amount_irr: Decimal
    reference_no: str | None
    description: str
    transaction_date: date
    created_at: datetime


class JobCostingResponse(BaseModel):
    id: uuid.UUID
    job_card_id: uuid.UUID
    job_card_number: str | None = None
    order_id: uuid.UUID
    order_number: str | None = None
    customer_id: uuid.UUID
    customer_name: str | None = None
    product_title: str | None = None
    estimated_cost_irr: Decimal
    actual_film_kg: Decimal
    actual_film_cost_irr: Decimal
    actual_scrap_meters: Decimal
    actual_scrap_kg: Decimal
    actual_scrap_cost_irr: Decimal
    actual_ink_solvent_kg: Decimal
    actual_ink_solvent_cost_irr: Decimal
    actual_machine_hours: Decimal
    actual_machine_overhead_irr: Decimal
    tooling_amortization_irr: Decimal
    actual_total_cost_irr: Decimal
    cost_variance_irr: Decimal
    recognized_revenue_irr: Decimal
    actual_profit_irr: Decimal
    actual_margin_pct: Decimal
    computed_at: datetime
    breakdown_json: dict[str, Any]


class CustomerCreditStatusResponse(BaseModel):
    customer_id: uuid.UUID
    company_name: str
    credit_limit_irr: Decimal
    current_debt_irr: Decimal
    bounced_checks_count: int
    pending_checks_irr: Decimal
    credit_blocked: bool
    status_reason: str


class CreditUnblockRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)
    new_credit_limit_irr: Decimal | None = Field(default=None, ge=0)


class CustomerProfitabilityItem(BaseModel):
    customer_id: uuid.UUID
    company_name: str
    official_sales_irr: Decimal
    management_sales_irr: Decimal
    total_revenue_irr: Decimal
    actual_production_cost_irr: Decimal
    real_profit_irr: Decimal
    margin_pct: Decimal


class DualLedgerSummaryResponse(BaseModel):
    official_sales_subtotal_irr: Decimal
    official_vat_irr: Decimal
    official_sales_total_irr: Decimal
    official_purchases_and_expenses_irr: Decimal
    official_moadian_accepted_count: int
    management_sales_total_irr: Decimal
    management_expenses_irr: Decimal
    consolidated_revenue_irr: Decimal
    consolidated_actual_production_cost_irr: Decimal
    consolidated_expenses_irr: Decimal
    consolidated_net_profit_irr: Decimal
    total_receivables_irr: Decimal
    checks_pending_clearing_irr: Decimal
    checks_bounced_count: int
    blocked_customers_count: int
    customer_profitability: list[CustomerProfitabilityItem]

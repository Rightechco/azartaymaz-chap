from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field


class LeadSource(StrEnum):
    WEBSITE = "WEBSITE"
    EXHIBITION = "EXHIBITION"
    PHONE = "PHONE"
    FIELD_MARKETER = "FIELD_MARKETER"


class IndustryCategory(StrEnum):
    FOOD = "FOOD"
    PHARMA = "PHARMA"
    COSMETICS = "COSMETICS"
    DETERGENT = "DETERGENT"
    PETROCHEMICAL = "PETROCHEMICAL"
    OTHER = "OTHER"


class LeadStatus(StrEnum):
    NEW = "NEW"
    QUALIFIED = "QUALIFIED"
    OPPORTUNITY = "OPPORTUNITY"
    CONVERTED = "CONVERTED"
    LOST = "LOST"


class SampleMaterialType(StrEnum):
    BOPP = "BOPP"
    METALLIZED = "METALLIZED"
    PEARLIZED = "PEARLIZED"
    GLASSINE = "GLASSINE"
    PP = "PP"
    FREE_TEST_ROLL = "FREE_TEST_ROLL"


class LeadCreate(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=200)
    contact_name: str = Field(..., min_length=2, max_length=160)
    phone: str = Field(..., min_length=5, max_length=32)
    email: str | None = Field(default=None, max_length=255)
    source: LeadSource
    industry: IndustryCategory
    monthly_consumption_kg: Decimal | None = Field(default=None, ge=Decimal("0"))
    monthly_print_run: int | None = Field(default=None, ge=0)
    packaging_machine_type: str | None = Field(default=None, max_length=160)
    current_competitors: str | None = Field(default=None, max_length=255)
    assigned_sales_user_id: uuid.UUID | None = None
    notes: str | None = None


class LeadQualifyUpdate(BaseModel):
    monthly_consumption_kg: Decimal | None = Field(default=None, ge=Decimal("0"))
    monthly_print_run: int | None = Field(default=None, ge=0)
    packaging_machine_type: str | None = Field(default=None, max_length=160)
    current_competitors: str | None = Field(default=None, max_length=255)
    status: LeadStatus | None = None
    notes: str | None = None


class LeadResponse(BaseModel):
    id: uuid.UUID
    company_name: str
    contact_name: str
    phone: str
    email: str | None
    source: str
    industry: str
    monthly_consumption_kg: Decimal | None
    monthly_print_run: int | None
    packaging_machine_type: str | None
    current_competitors: str | None
    qualification_score: int
    status: str
    assigned_sales_user_id: uuid.UUID | None
    converted_customer_id: uuid.UUID | None
    notes: str | None
    created_at: datetime


class CustomerCreate(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=200)
    contact_name: str = Field(..., min_length=2, max_length=160)
    phone: str = Field(..., min_length=5, max_length=32)
    email: str | None = Field(default=None, max_length=255)
    national_id: str | None = Field(default=None, max_length=32)
    economic_code: str | None = Field(default=None, max_length=32)
    industry: IndustryCategory = IndustryCategory.FOOD
    packaging_machine_type: str | None = Field(default=None, max_length=160)
    unwind_direction_standard: int | None = Field(default=None, ge=1, le=8)
    assigned_sales_user_id: uuid.UUID | None = None
    credit_limit_irr: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    reorder_cycle_days: int | None = Field(default=None, ge=1, le=365)
    reorder_alert_lead_days: int = Field(default=15, ge=1, le=90)
    avg_order_kg: Decimal | None = Field(default=None, ge=Decimal("0"))
    last_order_at: datetime | None = None


class CustomerResponse(BaseModel):
    id: uuid.UUID
    company_name: str
    contact_name: str
    phone: str
    email: str | None
    national_id: str | None
    economic_code: str | None
    industry: str
    packaging_machine_type: str | None
    unwind_direction_standard: int | None
    assigned_sales_user_id: uuid.UUID | None
    credit_limit_irr: Decimal
    current_debt_irr: Decimal
    credit_blocked: bool
    reorder_cycle_days: int | None
    reorder_alert_lead_days: int
    avg_order_kg: Decimal | None
    last_order_at: datetime | None
    created_at: datetime


class SampleRequestCreate(BaseModel):
    lead_id: uuid.UUID | None = None
    customer_id: uuid.UUID | None = None
    requested_items: list[SampleMaterialType] = Field(..., min_length=1)
    includes_free_test_roll: bool = False
    follow_up_date: date | None = None


class SampleRequestUpdate(BaseModel):
    shipping_status: str | None = Field(
        default=None, pattern=r"^(REQUESTED|DISPATCHED|DELIVERED)$"
    )
    test_result: str | None = Field(
        default=None, pattern=r"^(PENDING|PASSED|FAILED|REQUIRES_SPEC_CHANGE)$"
    )
    test_notes: str | None = None
    follow_up_date: date | None = None


class SampleRequestResponse(BaseModel):
    id: uuid.UUID
    lead_id: uuid.UUID | None
    customer_id: uuid.UUID | None
    assigned_sales_user_id: uuid.UUID | None
    requested_items: list[str]
    includes_free_test_roll: bool
    shipping_status: str
    test_result: str
    test_notes: str | None
    follow_up_date: date | None
    created_at: datetime


class ReorderAlertResponse(BaseModel):
    customer_id: uuid.UUID
    company_name: str
    assigned_sales_user_id: uuid.UUID | None
    reorder_cycle_days: int
    days_since_last_order: int
    days_until_expected_order: int
    avg_order_kg: Decimal | None
    urgency: str

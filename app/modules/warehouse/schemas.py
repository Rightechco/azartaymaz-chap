from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class RollCreateRequest(BaseModel):
    material_id: uuid.UUID
    width_mm: int = Field(..., ge=50, le=3000)
    thickness_um: Decimal | None = Field(default=None, gt=Decimal("0"))
    length_m: Decimal = Field(..., gt=Decimal("0"))
    net_weight_kg: Decimal = Field(..., gt=Decimal("0"))
    supplier_batch_no: str = Field(..., min_length=2, max_length=80)
    corona_expiry_date: date | None = None
    warehouse_location: str | None = Field(default=None, max_length=64)
    notes: str | None = None


class RollIssueToJobRequest(BaseModel):
    job_card_id: uuid.UUID
    allow_expired_corona_override: bool = False


class RollSplitRemnantRequest(BaseModel):
    consumed_meters: Decimal = Field(..., gt=Decimal("0"))
    consumed_weight_kg: Decimal | None = Field(default=None, gt=Decimal("0"))
    remnant_location: str | None = Field(default=None, max_length=64)
    notes: str | None = None


class InventoryRollResponse(BaseModel):
    id: uuid.UUID
    roll_barcode: str
    material_id: uuid.UUID
    material_code: str | None = None
    material_name: str | None = None
    material_grade: str | None = None
    parent_roll_id: uuid.UUID | None
    roll_kind: str
    is_remnant: bool
    width_mm: int
    thickness_um: Decimal
    initial_length_m: Decimal
    remaining_length_m: Decimal
    initial_net_weight_kg: Decimal
    remaining_weight_kg: Decimal
    supplier_batch_no: str
    corona_expiry_date: date | None
    corona_expired: bool
    allocated_job_card_id: uuid.UUID | None
    status: str
    warehouse_location: str | None
    created_at: datetime


class RollSplitResponse(BaseModel):
    parent_roll: InventoryRollResponse
    remnant_roll: InventoryRollResponse | None = None
    tooling_updated_code: str | None = None
    tooling_alert_triggered: bool = False


class FinishedRollCreateRequest(BaseModel):
    job_card_id: uuid.UUID
    slit_width_mm: int = Field(..., ge=20, le=2500)
    roll_length_m: Decimal = Field(..., gt=Decimal("0"))
    estimated_label_count: int = Field(default=0, ge=0)
    unwind_direction: int = Field(..., ge=1, le=8)
    stroboscope_inspected: bool = True
    splice_count: int = Field(default=0, ge=0)
    gross_weight_kg: Decimal = Field(..., gt=Decimal("0"))
    core_weight_kg: Decimal = Field(default=Decimal("0.450"), ge=Decimal("0"))


class FinishedRollCoaRequest(BaseModel):
    approved: bool = True
    coa_notes: str | None = None


class FinishedRollResponse(BaseModel):
    id: uuid.UUID
    slit_roll_barcode: str
    job_card_id: uuid.UUID
    order_id: uuid.UUID
    order_number: str | None = None
    customer_name: str | None = None
    slit_width_mm: int
    roll_length_m: Decimal
    estimated_label_count: int
    unwind_direction: int
    customer_expected_unwind: int | None = None
    unwind_direction_verified: bool
    stroboscope_inspected: bool
    splice_count: int
    gross_weight_kg: Decimal
    core_weight_kg: Decimal
    net_weight_kg: Decimal
    qc_status: str
    coa_certificate_no: str | None
    coa_issued_at: datetime | None
    coa_notes: str | None
    created_at: datetime


class DispatchCreateRequest(BaseModel):
    order_id: uuid.UUID
    vehicle_plate: str | None = Field(default=None, max_length=48)
    driver_name: str | None = Field(default=None, max_length=120)
    waybill_number: str | None = Field(default=None, max_length=64)
    notes: str | None = None


class DispatchExecuteRequest(BaseModel):
    vehicle_plate: str | None = Field(default=None, max_length=48)
    driver_name: str | None = Field(default=None, max_length=120)
    waybill_number: str | None = Field(default=None, max_length=64)


class DispatchNoteResponse(BaseModel):
    id: uuid.UUID
    dispatch_number: str
    order_id: uuid.UUID
    order_number: str | None = None
    customer_name: str | None = None
    total_net_weight_kg: Decimal
    total_gross_weight_kg: Decimal
    roll_count: int
    tolerance_variance_pct: Decimal
    within_10_pct_tolerance: bool
    finance_release_approved: bool
    finance_released_at: datetime | None
    dispatched_at: datetime | None
    vehicle_plate: str | None
    driver_name: str | None
    waybill_number: str | None
    status: str
    created_at: datetime

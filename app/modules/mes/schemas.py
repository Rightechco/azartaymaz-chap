from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field


class StationType(StrEnum):
    PRINTING = "PRINTING"
    LAMINATION = "LAMINATION"
    CURING_ROOM = "CURING_ROOM"
    DIE_CUTTING = "DIE_CUTTING"
    SLITTING = "SLITTING"


class DowntimeReason(StrEnum):
    FILM_BREAK = "FILM_BREAK"
    ANILOX_CLOG = "ANILOX_CLOG"
    HEATER_FAULT = "HEATER_FAULT"
    WAIT_QC = "WAIT_QC"
    SETUP_CHANGEOVER = "SETUP_CHANGEOVER"
    OTHER = "OTHER"


class JobScheduleUpdateRequest(BaseModel):
    machine_id: uuid.UUID | None = None
    scheduled_start_at: datetime | None = None
    notes: str | None = None


class ScheduledJobItem(BaseModel):
    job_card_id: uuid.UUID
    job_card_number: str
    order_id: uuid.UUID
    order_number: str
    customer_name: str | None = None
    product_title: str
    product_type: str
    station_status: str
    machine_id: uuid.UUID | None
    machine_code: str | None = None
    machine_name: str | None = None
    scheduled_start_at: datetime | None
    planned_net_meters: Decimal
    planned_gross_meters: Decimal
    web_width_mm: int | None = None
    color_count: int | None = None
    aps_batch_key: str
    status: str


class StationStartRequest(BaseModel):
    station_type: StationType
    machine_id: uuid.UUID | None = None
    input_roll_id: uuid.UUID | None = None
    curing_min_hours: int = Field(default=24, ge=1, le=72)
    curing_temperature_c: Decimal = Field(default=Decimal("45.0"), ge=Decimal("20"), le=Decimal("80"))


class FaiApproveRequest(BaseModel):
    approved: bool = True
    spectro_delta_e: Decimal = Field(default=Decimal("1.20"), ge=Decimal("0"))
    scotch_tape_passed: bool = True
    barcode_readable: bool = True
    notes: str | None = None


class StationProgressRequest(BaseModel):
    produced_meters: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    scrap_meters: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    scrap_weight_kg: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    downtime_minutes: int = Field(default=0, ge=0)
    downtime_reason: DowntimeReason | None = None
    downtime_notes: str | None = None
    complete_station: bool = False


class CuringReleaseRequest(BaseModel):
    notes: str | None = None


class StationLogResponse(BaseModel):
    id: uuid.UUID
    job_card_id: uuid.UUID
    job_card_number: str | None = None
    order_number: str | None = None
    customer_name: str | None = None
    product_title: str | None = None
    product_type: str | None = None
    machine_id: uuid.UUID | None
    machine_name: str | None = None
    station_type: str
    input_roll_id: uuid.UUID | None
    status: str
    started_at: datetime
    ended_at: datetime | None
    fai_approved: bool
    fai_spectro_delta_e: Decimal | None
    fai_scotch_tape_passed: bool | None
    fai_barcode_readable: bool | None
    produced_meters: Decimal
    scrap_meters: Decimal
    scrap_weight_kg: Decimal
    downtime_minutes: int
    downtime_reason: str | None
    curing_entry_at: datetime | None
    curing_min_hours: int
    curing_temperature_c: Decimal | None
    curing_elapsed_hours: Decimal | None = None
    curing_lock_active: bool = False
    curing_released_at: datetime | None


class InkDispenseCreateRequest(BaseModel):
    material_id: uuid.UUID | None = None
    component_type: str = Field(default="INK", pattern=r"^(INK|SOLVENT|ADHESIVE)$")
    color_or_grade_name: str = Field(..., min_length=1, max_length=120)
    pantone_code: str | None = Field(default=None, max_length=48)
    issued_weight_kg: Decimal = Field(..., gt=Decimal("0"))
    notes: str | None = None


class InkReturnRequest(BaseModel):
    returned_weight_kg: Decimal = Field(..., ge=Decimal("0"))


class InkDispenseResponse(BaseModel):
    id: uuid.UUID
    job_card_id: uuid.UUID
    material_id: uuid.UUID | None
    component_type: str
    color_or_grade_name: str
    pantone_code: str | None
    issued_weight_kg: Decimal
    returned_weight_kg: Decimal | None
    net_consumed_weight_kg: Decimal | None
    returned_at: datetime | None
    created_at: datetime


class MachineOeeMetric(BaseModel):
    machine_id: uuid.UUID | None
    machine_label: str
    total_produced_meters: Decimal
    total_scrap_meters: Decimal
    total_scrap_weight_kg: Decimal
    total_downtime_minutes: int
    availability_pct: Decimal
    quality_pct: Decimal
    oee_pct: Decimal


class OeeDashboardResponse(BaseModel):
    overall_availability_pct: Decimal
    overall_quality_pct: Decimal
    overall_oee_pct: Decimal
    total_produced_meters: Decimal
    total_scrap_meters: Decimal
    total_scrap_weight_kg: Decimal
    scrap_rate_pct: Decimal
    total_downtime_minutes: int
    total_ink_consumed_kg: Decimal
    downtime_by_reason: dict[str, int]
    by_machine: list[MachineOeeMetric]

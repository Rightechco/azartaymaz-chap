from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class OrderStationStatus(StrEnum):
    PENDING_CEO_APPROVAL = "PENDING_CEO_APPROVAL"
    NEEDS_REVISION = "NEEDS_REVISION"
    PENDING_FINANCE_GATE = "PENDING_FINANCE_GATE"
    IN_PREPRESS = "IN_PREPRESS"
    PENDING_PROOF_APPROVAL = "PENDING_PROOF_APPROVAL"
    WAITING_TOOLING = "WAITING_TOOLING"
    READY_FOR_PLANNING = "READY_FOR_PLANNING"
    SCHEDULED = "SCHEDULED"
    PRINTING = "PRINTING"
    CURING_ROOM = "CURING_ROOM"
    SLITTING = "SLITTING"
    READY_TO_DISPATCH = "READY_TO_DISPATCH"
    DISPATCHED = "DISPATCHED"


STATION_LABELS_FA: dict[OrderStationStatus, str] = {
    OrderStationStatus.PENDING_CEO_APPROVAL: "در انتظار تایید مبلغ توسط مدیرعامل",
    OrderStationStatus.NEEDS_REVISION: "رد شده — نیازمند اصلاح سفارش‌گیرنده",
    OrderStationStatus.PENDING_FINANCE_GATE: "در انتظار بررسی مالی و تایید مدیران",
    OrderStationStatus.IN_PREPRESS: "تایید مدیرعامل — در پنل طراحی و پیش‌ازچاپ",
    OrderStationStatus.PENDING_PROOF_APPROVAL: "در انتظار تایید نمونه چاپی توسط مشتری",
    OrderStationStatus.WAITING_TOOLING: "در انتظار آماده‌سازی قالب و کلیشه",
    OrderStationStatus.READY_FOR_PLANNING: "تایید شده (آماده برنامه‌ریزی چاپ)",
    OrderStationStatus.SCHEDULED: "نوبت‌دهی شده در صف دستگاه",
    OrderStationStatus.PRINTING: "در حال چاپ در کارگاه",
    OrderStationStatus.CURING_ROOM: "در حال خشک شدن و آماده‌سازی",
    OrderStationStatus.SLITTING: "در حال برش رول و بسته‌بندی",
    OrderStationStatus.READY_TO_DISPATCH: "آماده ارسال به مشتری",
    OrderStationStatus.DISPATCHED: "ارسال شد",
}


class OrderCreateFromProformaRequest(BaseModel):
    proforma_id: uuid.UUID
    job_type: str = Field(default="NEW_JOB", pattern=r"^(NEW_JOB|REPEAT_JOB)$")
    tooling_id: uuid.UUID | None = None
    notes: str | None = None


class AzarTaimazOrderFormRequest(BaseModel):
    """Exact digital model of the Azar Taimaz manual paper order form."""

    # ۱. مشخصات عمومی سفارش
    order_taker: str = Field(default="", max_length=120)
    order_date: str = Field(default="", max_length=40)
    customer_id: uuid.UUID | None = None
    customer_name: str = Field(..., min_length=2, max_length=200)
    product_title: str = Field(..., min_length=2, max_length=220)
    product_category: str = Field(default="رول چاپدار", max_length=60)
    order_mode: str = Field(default="جدید", max_length=30)
    customer_item_code: str = Field(default="", max_length=60)
    artwork_sent_by_customer: bool = Field(default=False)
    die_type: str = Field(default="روتاری", max_length=30)
    print_sides: str = Field(default="طرح تک‌رو", max_length=40)
    bobbin_size_mm: int = Field(default=76, ge=10)

    # ۲. نوع متریال و مشخصات چسب و زیره
    material_type: str = Field(default="کاغذ گلاسه چسبدار", max_length=100)
    liner_type: str = Field(default="گلاسین زرد", max_length=100)
    adhesive_type: str = Field(default="آکریلیک پایه آب", max_length=100)
    quantity_labels: int = Field(..., ge=1)
    color_match_reference: str = Field(default="نمونه", max_length=50)

    # ۳. ابعاد، سیلندر و رول
    cylinder_length_mm: Decimal = Field(default=Decimal("120"), gt=Decimal("0"))
    paper_width_mm: Decimal = Field(default=Decimal("100"), gt=Decimal("0"))
    gap_cylinder_length_mm: Decimal = Field(default=Decimal("3"), ge=Decimal("3"))
    gap_paper_width_mm: Decimal = Field(default=Decimal("3"), ge=Decimal("3"))
    labels_per_roll: int = Field(default=1000, ge=1)

    # ۴. خدمات تکمیلی
    lamination_type: str = Field(default="ندارد", max_length=30)
    foil_type: str = Field(default="ندارد", max_length=30)
    foil_color: str = Field(default="طلایی", max_length=30)
    foil_width_mm: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    uv_type: str = Field(default="ندارد", max_length=30)

    # ۵. سوابق قیمت قبلی
    last_price_irr: Decimal | None = None
    last_price_date: str | None = None

    # ۶. بخش مدیریت و مهندسی
    selected_cylinder: str = Field(default="", max_length=100)
    allocated_paper_width_mm: Decimal = Field(default=Decimal("100"), ge=Decimal("0"))
    imposition_around: int = Field(default=1, ge=1)
    imposition_across: int = Field(default=1, ge=1)
    assigned_machine: str = Field(default="دستگاه فلکسو ۶ رنگ", max_length=120)

    # ۷. نوع فاکتور و شرایط مالی
    invoice_type: str = Field(default="OFFICIAL", pattern=r"^(OFFICIAL|UNOFFICIAL)$")
    delivery_time_text: str = Field(default="۷ روز کاری", max_length=120)
    plate_and_tooling_cost_irr: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    payment_terms_text: str = Field(default="۳۰٪ نقد، مابقی چک صیادی ۳۰ روزه", max_length=250)
    management_notes: str | None = None

    # قیمت دستی اختیاری (اگر خالی باشد، طبق فرمول متریال و تیراژ و نوع فاکتور محاسبه می‌شود)
    manual_unit_price_irr: Decimal | None = None


class OrderApprovalActionRequest(BaseModel):
    notes: str | None = None


class FinanceGateApproveRequest(BaseModel):
    prepayment_amount_irr: Decimal = Field(..., ge=Decimal("0"))
    prepayment_reference: str = Field(..., min_length=2, max_length=120)


class JobCardCreateRequest(BaseModel):
    machine_id: uuid.UUID | None = None
    scheduled_start_at: datetime | None = None
    notes: str | None = None


class SalesOrderResponse(BaseModel):
    id: uuid.UUID
    order_number: str
    proforma_id: uuid.UUID
    customer_id: uuid.UUID
    customer_name: str | None = None
    job_type: str
    product_title: str
    product_type: str
    quantity_labels: int
    target_weight_kg: Decimal
    tooling_id: uuid.UUID | None
    station_status: str
    station_label_fa: str
    finance_gate_passed: bool
    prepayment_amount_irr: Decimal
    prepayment_reference: str | None
    proof_approved: bool
    prepress_approved: bool

    # Dual Management Approvals
    production_approved: bool = False
    production_approved_by_id: uuid.UUID | None = None
    production_approved_at: datetime | None = None
    production_approval_notes: str | None = None

    ceo_approved: bool = False
    ceo_approved_by_id: uuid.UUID | None = None
    ceo_approved_at: datetime | None = None
    ceo_approval_notes: str | None = None

    # Pricing & Form Data
    invoice_type: str = "OFFICIAL"
    unit_price_per_label_irr: Decimal = Decimal("0")
    total_price_irr: Decimal = Decimal("0")
    vat_amount_irr: Decimal = Decimal("0")
    plate_and_tooling_cost_irr: Decimal = Decimal("0")
    payment_terms_text: str | None = None
    delivery_time_text: str | None = None
    management_notes: str | None = None
    order_form_details: dict[str, Any] | None = None

    created_at: datetime


class JobCardResponse(BaseModel):
    id: uuid.UUID
    job_card_number: str
    order_id: uuid.UUID
    machine_id: uuid.UUID | None
    scheduled_start_at: datetime | None
    planned_net_meters: Decimal
    planned_gross_meters: Decimal
    status: str
    notes: str | None
    created_at: datetime

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class ProductType(StrEnum):
    SELF_ADHESIVE_LABEL = "SELF_ADHESIVE_LABEL"
    CELLOPHANE_WRAP = "CELLOPHANE_WRAP"


class FinishingOp(StrEnum):
    UV_SPOT = "UV_SPOT"
    LAMINATION = "LAMINATION"
    HOT_FOIL = "HOT_FOIL"
    MATTE_VARNISH = "MATTE_VARNISH"


class FilmLayerInput(BaseModel):
    material_id: uuid.UUID | None = None
    name: str = Field(..., min_length=1, max_length=120)
    thickness_um: Decimal = Field(..., gt=Decimal("0"))
    density_g_cm3: Decimal = Field(..., gt=Decimal("0"))
    cost_per_kg_irr: Decimal | None = Field(default=None, ge=Decimal("0"))


class PricingCalculateRequest(BaseModel):
    product_title: str = Field(..., min_length=2, max_length=220)
    product_type: ProductType
    layers: list[FilmLayerInput] = Field(..., min_length=1)
    label_width_mm: Decimal = Field(..., gt=Decimal("0"))
    label_length_mm: Decimal = Field(..., gt=Decimal("0"))
    gap_across_mm: Decimal = Field(default=Decimal("3"), ge=Decimal("0"))
    gap_around_mm: Decimal = Field(default=Decimal("3"), ge=Decimal("0"))
    side_trim_total_mm: Decimal = Field(default=Decimal("20"), ge=Decimal("0"))
    quantity_labels: int = Field(..., ge=1)
    color_count: int = Field(default=4, ge=0, le=12)
    machine_id: uuid.UUID | None = None
    candidate_roll_widths_mm: list[int] = Field(
        default_factory=lambda: [600, 800, 1000], min_length=1
    )
    cylinder_circumference_mm: Decimal | None = Field(default=None, gt=Decimal("0"))
    finishing_ops: list[FinishingOp] = Field(default_factory=list)
    tooling_amortization_irr: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    is_official_vat: bool = True
    override_profit_margin_pct: Decimal | None = Field(
        default=None, ge=Decimal("0"), le=Decimal("200")
    )


class ImpositionResult(BaseModel):
    chosen_roll_width_mm: int
    across_count: int
    around_count: int | None
    used_web_width_mm: Decimal
    trim_waste_pct: Decimal
    repeat_pitch_mm: Decimal
    net_linear_meters: Decimal
    setup_waste_meters: Decimal
    running_waste_meters: Decimal
    gross_linear_meters: Decimal
    finished_net_area_m2: Decimal
    gross_consumed_area_m2: Decimal


class InternalCostBreakdown(BaseModel):
    """Strictly restricted to CEO_ADMIN and FINANCE_MANAGER (Step 9 RBAC)."""

    film_cost_irr: Decimal
    ink_solvent_cost_irr: Decimal
    finishing_cost_irr: Decimal
    machine_overhead_irr: Decimal
    tooling_amortization_irr: Decimal
    total_factory_cost_irr: Decimal
    profit_margin_pct: Decimal
    profit_amount_irr: Decimal


class PricingQuoteResult(BaseModel):
    imposition: ImpositionResult
    finished_net_weight_kg: Decimal
    gross_consumed_weight_kg: Decimal
    unit_price_per_kg_irr: Decimal
    unit_price_per_label_irr: Decimal
    unit_price_per_meter_irr: Decimal
    subtotal_irr: Decimal
    vat_irr: Decimal
    grand_total_irr: Decimal
    internal_cost: InternalCostBreakdown | None = None


class ProformaCreateRequest(PricingCalculateRequest):
    customer_id: uuid.UUID


class ProformaResponse(BaseModel):
    id: uuid.UUID
    proforma_number: str
    customer_id: uuid.UUID
    assigned_sales_user_id: uuid.UUID | None
    product_title: str
    product_type: str
    quantity_labels: int
    is_official_vat: bool
    status: str
    imposition: dict[str, Any]
    finished_net_weight_kg: Decimal
    gross_consumed_weight_kg: Decimal
    net_linear_meters: Decimal
    gross_linear_meters: Decimal
    unit_price_per_kg_irr: Decimal
    unit_price_per_label_irr: Decimal
    unit_price_per_meter_irr: Decimal
    subtotal_irr: Decimal
    vat_irr: Decimal
    grand_total_irr: Decimal
    internal_cost: dict[str, Any] | None = None
    created_at: datetime


class MachineSelectionRequest(BaseModel):
    label_width_mm: Decimal = Field(..., gt=Decimal("0"))
    label_length_mm: Decimal = Field(..., gt=Decimal("0"))
    quantity_labels: int = Field(..., ge=1)
    gap_across_mm: Decimal = Field(default=Decimal("3"), ge=Decimal("3"))
    gap_around_mm: Decimal = Field(default=Decimal("3"), ge=Decimal("3"))
    side_trim_total_mm: Decimal = Field(default=Decimal("10"), ge=Decimal("0"))
    color_count: int = Field(default=4, ge=1, le=12)
    labels_per_roll: int = Field(default=1000, ge=1)
    raw_roll_length_meters: Decimal = Field(default=Decimal("1000"), gt=Decimal("0"))
    candidate_web_widths_mm: list[int] | None = None


class MachineCutOptionResponse(BaseModel):
    machine_code: str
    machine_name: str
    color_stations: int
    max_web_width_mm: int
    cylinder_teeth: int
    cylinder_qty_available: int
    cylinder_circumference_mm: Decimal
    distortion_pct: Decimal
    around_count: int
    across_count: int
    labels_per_revolution: int
    chosen_web_width_mm: int
    actual_gap_around_mm: Decimal
    around_waste_mm: Decimal
    around_waste_pct: Decimal
    trim_waste_pct: Decimal
    combined_waste_score_pct: Decimal
    labels_per_1000m: int
    net_linear_meters: Decimal
    setup_waste_meters: Decimal
    running_waste_meters: Decimal
    gross_linear_meters: Decimal
    net_area_m2: Decimal
    gross_area_m2: Decimal
    raw_rolls_needed_exact: Decimal
    raw_rolls_needed_ceil: int
    finished_rolls_count: int
    color_feasible: bool
    selection_reason_fa: str


class MachineSelectionResponse(BaseModel):
    best_option: MachineCutOptionResponse
    alternatives: list[MachineCutOptionResponse]

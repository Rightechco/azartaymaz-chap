from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field


class MaterialCategory(StrEnum):
    FILM_ROLL = "FILM_ROLL"
    INK = "INK"
    SOLVENT = "SOLVENT"
    ADHESIVE = "ADHESIVE"
    CORE_BOBBIN = "CORE_BOBBIN"
    OTHER = "OTHER"


class ToolType(StrEnum):
    PHOTOPOLYMER_PLATE = "PHOTOPOLYMER_PLATE"
    GRAVURE_CYLINDER = "GRAVURE_CYLINDER"
    ROTARY_DIE_MOLD = "ROTARY_DIE_MOLD"


class MachineType(StrEnum):
    FLEXO_PRESS = "FLEXO_PRESS"
    GRAVURE_PRESS = "GRAVURE_PRESS"
    LAMINATOR_SOLVENT = "LAMINATOR_SOLVENT"
    LAMINATOR_SOLVENTLESS = "LAMINATOR_SOLVENTLESS"
    SLITTER = "SLITTER"
    DIE_CUTTER = "DIE_CUTTER"


class MaterialCreate(BaseModel):
    code: str | None = Field(default=None, max_length=64)
    name: str = Field(..., min_length=2, max_length=200)
    category: MaterialCategory
    grade: str = Field(..., min_length=1, max_length=64)
    thickness_um: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    density_g_cm3: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    standard_widths_mm: list[int] = Field(default_factory=list)
    unit_cost_irr: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    corona_shelf_life_days: int | None = Field(default=None, ge=1)


class MaterialResponse(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    category: str
    grade: str
    thickness_um: Decimal
    density_g_cm3: Decimal
    standard_widths_mm: list[int]
    unit_cost_irr: Decimal | None = None
    corona_shelf_life_days: int | None
    is_active: bool
    created_at: datetime


class ToolingCreate(BaseModel):
    code: str | None = Field(default=None, max_length=64)
    tool_type: ToolType
    name: str = Field(..., min_length=2, max_length=200)
    shelf_location: str | None = Field(default=None, max_length=64)
    customer_id: uuid.UUID | None = None
    cylinder_circumference_mm: Decimal | None = Field(default=None, gt=Decimal("0"))
    gear_teeth_count: int | None = Field(default=None, ge=1)
    across_cavities: int | None = Field(default=None, ge=1)
    around_cavities: int | None = Field(default=None, ge=1)
    rated_life_meters: Decimal = Field(default=Decimal("800000"), gt=Decimal("0"))
    lifecycle_alert_threshold_pct: Decimal = Field(
        default=Decimal("85.00"), gt=Decimal("0"), le=Decimal("100")
    )


class ToolingResponse(BaseModel):
    id: uuid.UUID
    code: str
    tool_type: str
    name: str
    shelf_location: str | None
    customer_id: uuid.UUID | None
    cylinder_circumference_mm: Decimal | None
    gear_teeth_count: int | None
    across_cavities: int | None
    around_cavities: int | None
    rated_life_meters: Decimal
    used_meters: Decimal
    remaining_meters: Decimal
    usage_pct: Decimal
    lifecycle_alert_triggered: bool
    health_status: str
    created_at: datetime


class CylinderSpec(BaseModel):
    teeth: int = Field(..., ge=1)
    qty: int = Field(..., ge=1)
    circumference_mm: Decimal = Field(..., gt=Decimal("0"))
    distortion_pct: Decimal = Field(default=Decimal("0"))


class MachineCreate(BaseModel):
    code: str | None = Field(default=None, max_length=64)
    name: str = Field(..., min_length=2, max_length=160)
    machine_type: MachineType
    max_web_width_mm: int = Field(..., ge=100, le=3000)
    color_stations: int = Field(default=8, ge=0, le=16)
    setup_waste_base_meters: Decimal = Field(default=Decimal("80"), ge=Decimal("0"))
    setup_waste_per_color_meters: Decimal = Field(default=Decimal("35"), ge=Decimal("0"))
    running_waste_pct: Decimal = Field(default=Decimal("3.5"), ge=Decimal("0"))
    hourly_overhead_cost_irr: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    cylinder_specs: list[CylinderSpec] = Field(default_factory=list)


class MachineUpdate(BaseModel):
    running_waste_pct: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("50"))
    max_web_width_mm: int | None = Field(default=None, ge=100, le=3000)
    setup_waste_base_meters: Decimal | None = Field(default=None, ge=Decimal("0"))
    setup_waste_per_color_meters: Decimal | None = Field(default=None, ge=Decimal("0"))
    is_active: bool | None = None


class MachineResponse(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    machine_type: str
    max_web_width_mm: int
    color_stations: int
    setup_waste_base_meters: Decimal
    setup_waste_per_color_meters: Decimal
    running_waste_pct: Decimal
    hourly_overhead_cost_irr: Decimal | None = None
    cylinder_specs: list[dict] = Field(default_factory=list)
    is_active: bool
    created_at: datetime

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class AnomalySeverity(StrEnum):
    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"


class AnomalyCategory(StrEnum):
    MAINTENANCE = "MAINTENANCE"
    QUALITY = "QUALITY"
    FINANCIAL = "FINANCIAL"
    INVENTORY = "INVENTORY"
    SCHEDULE = "SCHEDULE"


class FactoryAnomalyItem(BaseModel):
    id: str
    title: str
    severity: AnomalySeverity
    category: AnomalyCategory
    description: str
    root_cause_fa: str
    recommended_action_fa: str
    related_entity: str | None = None


class ExecutiveBriefResponse(BaseModel):
    factory_health_score: int
    status_headline_fa: str
    oee_summary: dict[str, Any]
    production_volume_summary: dict[str, Any]
    financial_impact_summary: dict[str, Any]
    top_anomalies: list[FactoryAnomalyItem]
    strategic_recommendations_fa: list[str]


class AIChatMessage(BaseModel):
    role: str = Field(..., pattern=r"^(user|assistant|system)$")
    content: str


class AIChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    conversation_history: list[AIChatMessage] = Field(default_factory=list)
    focus_area: str | None = Field(default=None, max_length=50)


class AIChatResponse(BaseModel):
    reply_fa: str
    intent: str
    suggested_prompts: list[str]
    metrics_snapshot: dict[str, Any]
    severity: str = "INFO"
    created_at: datetime


class ReorderForecastInsight(BaseModel):
    customer_id: uuid.UUID
    company_name: str
    urgency: str
    days_until_expected_order: int
    predicted_demand_kg: Decimal | None
    recommended_action_fa: str


class ImpositionAdvisorRequest(BaseModel):
    label_width_mm: Decimal = Field(..., gt=Decimal("0"))
    label_length_mm: Decimal = Field(..., gt=Decimal("0"))
    gap_across_mm: Decimal = Field(default=Decimal("3"), ge=Decimal("0"))
    gap_around_mm: Decimal = Field(default=Decimal("3"), ge=Decimal("0"))
    side_trim_total_mm: Decimal = Field(default=Decimal("20"), ge=Decimal("0"))
    quantity_labels: int = Field(..., ge=1)
    color_count: int = Field(default=4, ge=0, le=12)
    candidate_roll_widths_mm: list[int] = Field(
        default_factory=lambda: [500, 600, 700, 800, 1000, 1200]
    )
    max_machine_width_mm: int = Field(default=1200, ge=100)


class ImpositionAdvisorResponse(BaseModel):
    recommended_roll_width_mm: int
    across_count: int
    trim_waste_pct: Decimal
    gross_linear_meters: Decimal
    summary_fa: str

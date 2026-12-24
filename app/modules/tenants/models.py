from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin, UUIDPrimaryKeyMixin


DEFAULT_TENANT_SETTINGS: dict[str, Any] = {
    "currency": "IRR",
    "vat_rate_pct": "10.0",
    "default_profit_margin_pct": "18.0",
    "default_setup_waste_meters_base": "80.0",
    "default_setup_waste_meters_per_color": "35.0",
    "default_running_waste_pct": "3.5",
    "default_lamination_waste_pct": "2.0",
    "curing_lock_hours_min": 24,
    "curing_lock_hours_max": 48,
    "delivery_tolerance_pct": "10.0",
    "moadian_memory_id": "A1B2C3",
    "seller_economic_code": "411111111111",
    "seller_national_id": "10100100100",
    "commodity_code_label": "2720000000001",
    "commodity_code_cellophane": "2720000000002",
}


class Tenant(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Represents a subscribed label & cellophane packaging factory in the SaaS."""

    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    plan_tier: Mapped[str] = mapped_column(String(32), nullable=False, default="PRO")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    settings_json: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
        default=lambda: dict(DEFAULT_TENANT_SETTINGS),
    )

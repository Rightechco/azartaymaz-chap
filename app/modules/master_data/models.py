from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import JSON, Boolean, Integer, Numeric, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class MaterialItem(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Standardized catalog for film rolls, inks, solvents, adhesives, and bobbins."""

    __tablename__ = "material_items"
    __table_args__ = (
        UniqueConstraint("tenant_id", "code", name="uq_material_tenant_code"),
    )

    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    grade: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    thickness_um: Mapped[Decimal] = mapped_column(
        Numeric(10, 3), nullable=False, default=Decimal("0")
    )
    density_g_cm3: Mapped[Decimal] = mapped_column(
        Numeric(8, 4), nullable=False, default=Decimal("0")
    )
    standard_widths_mm: Mapped[list[int]] = mapped_column(JSON, nullable=False, default=list)
    unit_cost_irr: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0")
    )
    corona_shelf_life_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class ToolingAsset(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Flexo photopolymer plates, gravure cylinders, and rotary die-cut molds."""

    __tablename__ = "tooling_assets"
    __table_args__ = (
        UniqueConstraint("tenant_id", "code", name="uq_tooling_tenant_code"),
    )

    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    tool_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    shelf_location: Mapped[str | None] = mapped_column(String(64), nullable=True)
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True, index=True
    )
    cylinder_circumference_mm: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), nullable=True
    )
    gear_teeth_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    across_cavities: Mapped[int | None] = mapped_column(Integer, nullable=True)
    around_cavities: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rated_life_meters: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("800000")
    )
    used_meters: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0")
    )
    lifecycle_alert_threshold_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("85.00")
    )
    health_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="ACTIVE"
    )


class Machine(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Production machinery specs for pricing setup waste and APS scheduling."""

    __tablename__ = "machines"
    __table_args__ = (
        UniqueConstraint("tenant_id", "code", name="uq_machine_tenant_code"),
    )

    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    machine_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    max_web_width_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    color_stations: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    setup_waste_base_meters: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("80.00")
    )
    setup_waste_per_color_meters: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("35.00")
    )
    running_waste_pct: Mapped[Decimal] = mapped_column(
        Numeric(6, 3), nullable=False, default=Decimal("3.500")
    )
    hourly_overhead_cost_irr: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0")
    )
    cylinder_specs: Mapped[list[dict]] = mapped_column(
        JSON, nullable=False, default=list
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

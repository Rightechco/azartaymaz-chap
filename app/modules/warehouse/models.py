from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class InventoryRoll(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Jumbo & Remnant roll warehouse inventory with Corona expiry and batch traceability."""

    __tablename__ = "inventory_rolls"
    __table_args__ = (
        UniqueConstraint("tenant_id", "roll_barcode", name="uq_roll_tenant_barcode"),
    )

    roll_barcode: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_items.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    parent_roll_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inventory_rolls.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    roll_kind: Mapped[str] = mapped_column(String(24), nullable=False, default="JUMBO")
    width_mm: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    thickness_um: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    initial_length_m: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    remaining_length_m: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    initial_net_weight_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    remaining_weight_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    supplier_batch_no: Mapped[str] = mapped_column(String(80), nullable=False)
    corona_expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    allocated_job_card_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("job_cards.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="IN_STOCK", index=True
    )
    warehouse_location: Mapped[str | None] = mapped_column(String(64), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class FinishedRollPackage(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Final slit roll weighed on digital warehouse scale with core deduction, unwind check, and COA."""

    __tablename__ = "finished_roll_packages"
    __table_args__ = (
        UniqueConstraint("tenant_id", "slit_roll_barcode", name="uq_finished_roll_barcode"),
    )

    slit_roll_barcode: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    job_card_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("job_cards.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sales_orders.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    weighed_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    slit_width_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    roll_length_m: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    estimated_label_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unwind_direction: Mapped[int] = mapped_column(Integer, nullable=False)
    unwind_direction_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    stroboscope_inspected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    splice_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    gross_weight_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    core_weight_kg: Mapped[Decimal] = mapped_column(
        Numeric(10, 3), nullable=False, default=Decimal("0.450")
    )
    net_weight_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    qc_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="PENDING_COA", index=True
    )
    qc_inspector_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    coa_certificate_no: Mapped[str | None] = mapped_column(String(64), nullable=True)
    coa_issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    coa_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class DispatchNote(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Packing list & warehouse dispatch release gated by Finance Manager / CEO settlement approval."""

    __tablename__ = "dispatch_notes"
    __table_args__ = (
        UniqueConstraint("tenant_id", "dispatch_number", name="uq_dispatch_tenant_number"),
    )

    dispatch_number: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sales_orders.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    total_net_weight_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    total_gross_weight_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    roll_count: Mapped[int] = mapped_column(Integer, nullable=False)
    tolerance_variance_pct: Mapped[Decimal] = mapped_column(
        Numeric(7, 2), nullable=False, default=Decimal("0.00")
    )
    finance_release_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    finance_released_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    finance_released_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    dispatched_by_warehouse_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    vehicle_plate: Mapped[str | None] = mapped_column(String(48), nullable=True)
    driver_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    waybill_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="PENDING_FINANCE_RELEASE", index=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

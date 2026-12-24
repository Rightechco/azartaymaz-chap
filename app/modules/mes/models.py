from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class ProductionStationLog(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """MES Shop-floor station log covering Printing, Lamination, Curing Room Lock, Die-Cut, and Slitting."""

    __tablename__ = "production_station_logs"

    job_card_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("job_cards.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    machine_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("machines.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    operator_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    station_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    input_roll_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inventory_rolls.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="SETUP", index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # First Article Inspection (FAI Gate)
    fai_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    fai_inspector_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    fai_approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    fai_spectro_delta_e: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    fai_scotch_tape_passed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    fai_barcode_readable: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    fai_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Output, Scrap & Downtime for OEE
    produced_meters: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00")
    )
    scrap_meters: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00")
    )
    scrap_weight_kg: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, default=Decimal("0.000")
    )
    downtime_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    downtime_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    downtime_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Curing Room Time-Lock (24-48h at 45°C for Laminated Cellophane)
    curing_entry_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    curing_min_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    curing_temperature_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    curing_released_by_qc_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    curing_released_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class InkDispenseLog(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Ink Kitchen dispense & shift-end return log for true Ink/Solvent/Adhesive consumption."""

    __tablename__ = "ink_dispense_logs"

    job_card_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("job_cards.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    material_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("material_items.id", ondelete="SET NULL"),
        nullable=True,
    )
    operator_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    component_type: Mapped[str] = mapped_column(String(24), nullable=False, default="INK")
    color_or_grade_name: Mapped[str] = mapped_column(String(120), nullable=False)
    pantone_code: Mapped[str | None] = mapped_column(String(48), nullable=True)
    issued_weight_kg: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    returned_weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(12, 3), nullable=True)
    net_consumed_weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(12, 3), nullable=True)
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

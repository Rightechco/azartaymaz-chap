from __future__ import annotations

import uuid
from datetime import date, datetime

from decimal import Decimal
from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class Customer(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """B2B customer profile with 360° consumption cycle and credit control metadata."""

    __tablename__ = "customers"

    company_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    contact_name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    national_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    economic_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    industry: Mapped[str] = mapped_column(String(40), nullable=False, default="FOOD")
    packaging_machine_type: Mapped[str | None] = mapped_column(String(160), nullable=True)
    unwind_direction_standard: Mapped[int | None] = mapped_column(Integer, nullable=True)
    assigned_sales_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    credit_limit_irr: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0")
    )
    current_debt_irr: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0")
    )
    credit_blocked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reorder_cycle_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reorder_alert_lead_days: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    avg_order_kg: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    last_order_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Lead(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Raw inquiry and qualification pipeline before conversion to B2B Customer."""

    __tablename__ = "leads"

    company_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    contact_name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    industry: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    monthly_consumption_kg: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    monthly_print_run: Mapped[int | None] = mapped_column(Integer, nullable=True)
    packaging_machine_type: Mapped[str | None] = mapped_column(String(160), nullable=True)
    current_competitors: Mapped[str | None] = mapped_column(String(255), nullable=True)
    qualification_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="NEW", index=True)
    assigned_sales_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    converted_customer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class SampleRequest(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Swatch kit & free test roll tracking for customer packaging machine trials."""

    __tablename__ = "sample_requests"

    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("leads.id", ondelete="CASCADE"), nullable=True, index=True
    )
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=True, index=True
    )
    assigned_sales_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    requested_items: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    includes_free_test_roll: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    shipping_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="REQUESTED"
    )
    test_result: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    test_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    follow_up_date: Mapped[date | None] = mapped_column(Date, nullable=True)

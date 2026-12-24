from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, Numeric, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class SalesOrder(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Order lifecycle from approved proforma through financial, prepress, and planning gates."""

    __tablename__ = "sales_orders"
    __table_args__ = (
        UniqueConstraint("tenant_id", "order_number", name="uq_order_tenant_number"),
    )

    order_number: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    proforma_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("proforma_invoices.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    assigned_sales_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    job_type: Mapped[str] = mapped_column(String(24), nullable=False, default="NEW_JOB")
    product_title: Mapped[str] = mapped_column(String(220), nullable=False)
    product_type: Mapped[str] = mapped_column(String(40), nullable=False)
    quantity_labels: Mapped[int] = mapped_column(Integer, nullable=False)
    target_weight_kg: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, default=Decimal("0")
    )
    tooling_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tooling_assets.id", ondelete="SET NULL"),
        nullable=True,
    )
    station_status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="PENDING_FINANCE_GATE", index=True
    )

    # Gate 1: Financial Control Gate
    finance_gate_passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    finance_approved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    finance_approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    prepayment_amount_irr: Mapped[Decimal] = mapped_column(
        Numeric(20, 2), nullable=False, default=Decimal("0")
    )
    prepayment_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)

    # Gate 2 & 3: Customer Digital Proof & Prepress Technical Readiness
    proof_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    prepress_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    prepress_approved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    prepress_approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Dual Management Approval Gate (Production Manager & CEO)
    production_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    production_approved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    production_approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    production_approval_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    ceo_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ceo_approved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    ceo_approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    ceo_approval_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Azar Taimaz Form Specification & Pricing
    order_form_details: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    invoice_type: Mapped[str] = mapped_column(String(20), nullable=False, default="OFFICIAL")
    unit_price_per_label_irr: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0")
    )
    total_price_irr: Mapped[Decimal] = mapped_column(
        Numeric(20, 2), nullable=False, default=Decimal("0")
    )
    vat_amount_irr: Mapped[Decimal] = mapped_column(
        Numeric(20, 2), nullable=False, default=Decimal("0")
    )
    plate_and_tooling_cost_irr: Mapped[Decimal] = mapped_column(
        Numeric(20, 2), nullable=False, default=Decimal("0")
    )
    payment_terms_text: Mapped[str | None] = mapped_column(String(250), nullable=True)
    delivery_time_text: Mapped[str | None] = mapped_column(String(120), nullable=True)
    management_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class JobCard(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Production Job Card — strictly blocked until Finance, Proof, and Prepress gates pass."""

    __tablename__ = "job_cards"
    __table_args__ = (
        UniqueConstraint("tenant_id", "job_card_number", name="uq_job_card_tenant_number"),
        UniqueConstraint("tenant_id", "order_id", name="uq_job_card_order"),
    )

    job_card_number: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sales_orders.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    machine_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("machines.id", ondelete="SET NULL"),
        nullable=True,
    )
    issued_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    scheduled_start_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    planned_net_meters: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    planned_gross_meters: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ISSUED")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

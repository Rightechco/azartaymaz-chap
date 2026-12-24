from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class FinancialInvoice(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Dual-Ledger Invoice (OFFICIAL_TAX vs MANAGEMENT_INTERNAL) adjusted for final scale weight."""

    __tablename__ = "financial_invoices"
    __table_args__ = (
        UniqueConstraint("tenant_id", "invoice_number", name="uq_fin_invoice_tenant_number"),
    )

    invoice_number: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    ledger_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="OFFICIAL_TAX", index=True
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sales_orders.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    dispatch_note_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("dispatch_notes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    parent_invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_invoices.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ISSUED", index=True)
    ordered_weight_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    scale_net_weight_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    weight_variance_pct: Mapped[Decimal] = mapped_column(
        Numeric(7, 2), nullable=False, default=Decimal("0.00")
    )
    within_10pct_tolerance: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    unit_price_per_kg_irr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    subtotal_irr: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    vat_irr: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    grand_total_irr: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    prepayment_credited_irr: Mapped[Decimal] = mapped_column(
        Numeric(20, 2), nullable=False, default=Decimal("0.00")
    )
    paid_amount_irr: Mapped[Decimal] = mapped_column(
        Numeric(20, 2), nullable=False, default=Decimal("0.00")
    )
    remaining_balance_irr: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)

    commodity_code_13: Mapped[str] = mapped_column(String(32), nullable=False)
    buyer_national_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    buyer_economic_code: Mapped[str | None] = mapped_column(String(32), nullable=True)

    moadian_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="NOT_SUBMITTED", index=True
    )
    moadian_tax_id_22: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    moadian_ref_no: Mapped[str | None] = mapped_column(String(64), nullable=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class SayadiCheck(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Treasury Sayadi check tracking with automatic Credit Lock when bounced."""

    __tablename__ = "sayadi_checks"
    __table_args__ = (
        UniqueConstraint("tenant_id", "sayadi_id_16", name="uq_sayadi_tenant_id16"),
    )

    sayadi_id_16: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    order_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sales_orders.id", ondelete="SET NULL"),
        nullable=True,
    )
    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_invoices.id", ondelete="SET NULL"),
        nullable=True,
    )
    registered_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    bank_name: Mapped[str] = mapped_column(String(120), nullable=False)
    branch_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    account_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    check_number: Mapped[str] = mapped_column(String(48), nullable=False)
    amount_irr: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    receipt_image_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="REGISTERED", index=True
    )
    cleared_or_bounced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    bounced_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class TreasuryTransaction(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Dual-book Treasury cashflow ledger (Official Book vs Management Book)."""

    __tablename__ = "treasury_transactions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "transaction_number", name="uq_tx_tenant_number"),
    )

    transaction_number: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    book_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="OFFICIAL_TAX", index=True
    )
    direction: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_invoices.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    recorded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    amount_irr: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    reference_no: Mapped[str | None] = mapped_column(String(120), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)


class JobCostingSnapshot(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Management Book actual job costing computed from real Phase 3 MES/Warehouse logs."""

    __tablename__ = "job_costing_snapshots"
    __table_args__ = (
        UniqueConstraint("tenant_id", "job_card_id", name="uq_job_costing_tenant_jc"),
    )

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
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    computed_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    estimated_cost_irr: Mapped[Decimal] = mapped_column(
        Numeric(20, 2), nullable=False, default=Decimal("0.00")
    )
    actual_film_kg: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, default=Decimal("0.000")
    )
    actual_film_cost_irr: Mapped[Decimal] = mapped_column(
        Numeric(20, 2), nullable=False, default=Decimal("0.00")
    )
    actual_scrap_meters: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00")
    )
    actual_scrap_kg: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, default=Decimal("0.000")
    )
    actual_scrap_cost_irr: Mapped[Decimal] = mapped_column(
        Numeric(20, 2), nullable=False, default=Decimal("0.00")
    )
    actual_ink_solvent_kg: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, default=Decimal("0.000")
    )
    actual_ink_solvent_cost_irr: Mapped[Decimal] = mapped_column(
        Numeric(20, 2), nullable=False, default=Decimal("0.00")
    )
    actual_machine_hours: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00")
    )
    actual_machine_overhead_irr: Mapped[Decimal] = mapped_column(
        Numeric(20, 2), nullable=False, default=Decimal("0.00")
    )
    tooling_amortization_irr: Mapped[Decimal] = mapped_column(
        Numeric(20, 2), nullable=False, default=Decimal("0.00")
    )
    actual_total_cost_irr: Mapped[Decimal] = mapped_column(
        Numeric(20, 2), nullable=False, default=Decimal("0.00")
    )
    cost_variance_irr: Mapped[Decimal] = mapped_column(
        Numeric(20, 2), nullable=False, default=Decimal("0.00")
    )
    recognized_revenue_irr: Mapped[Decimal] = mapped_column(
        Numeric(20, 2), nullable=False, default=Decimal("0.00")
    )
    actual_profit_irr: Mapped[Decimal] = mapped_column(
        Numeric(20, 2), nullable=False, default=Decimal("0.00")
    )
    actual_margin_pct: Mapped[Decimal] = mapped_column(
        Numeric(7, 2), nullable=False, default=Decimal("0.00")
    )
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    breakdown_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class MoadianSubmission(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Iran Taxpayer System (Moadian) Type-1 B2B electronic invoice submission log."""

    __tablename__ = "moadian_submissions"

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_invoices.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    submitted_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    submission_type: Mapped[str] = mapped_column(String(24), nullable=False, default="ORIGINAL")
    memory_id_6: Mapped[str] = mapped_column(String(12), nullable=False)
    tax_id_22: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    parent_tax_id_22: Mapped[str | None] = mapped_column(String(32), nullable=True)
    commodity_code_13: Mapped[str] = mapped_column(String(32), nullable=False)
    buyer_national_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    buyer_economic_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    signature_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    reference_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACCEPTED", index=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

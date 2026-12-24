from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, Numeric, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class ProformaInvoice(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Engineered proforma quote generated from product spec, imposition, and waste rules."""

    __tablename__ = "proforma_invoices"
    __table_args__ = (
        UniqueConstraint("tenant_id", "proforma_number", name="uq_proforma_tenant_number"),
    )

    proforma_number: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    assigned_sales_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    product_title: Mapped[str] = mapped_column(String(220), nullable=False)
    product_type: Mapped[str] = mapped_column(String(40), nullable=False)
    quantity_labels: Mapped[int] = mapped_column(Integer, nullable=False)
    is_official_vat: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="DRAFT", index=True
    )
    spec_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    imposition_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    internal_cost_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    finished_net_weight_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    gross_consumed_weight_kg: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    net_linear_meters: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    gross_linear_meters: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    unit_price_per_kg_irr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    unit_price_per_label_irr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    unit_price_per_meter_irr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    subtotal_irr: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    vat_irr: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    grand_total_irr: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)

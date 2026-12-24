from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class PrepressRecord(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Stores artwork files, pre-flight checks, customer digital proof signature, and tooling health."""

    __tablename__ = "prepress_records"
    __table_args__ = (
        UniqueConstraint("tenant_id", "order_id", name="uq_prepress_tenant_order"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sales_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Artwork upload
    artwork_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    artwork_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    artwork_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    artwork_uploaded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Pre-flight check (Automated + Prepress Engineer Technical Check)
    preflight_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="PENDING"
    )
    preflight_report_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )

    # Proof sheet & Customer Digital Signature (Step 2)
    proof_sheet_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    proof_sheet_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    proof_sheet_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    proof_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    proof_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    customer_signed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    customer_signer_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    customer_signed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    customer_signature_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    customer_signature_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    legal_acknowledgment_accepted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )

    # Tooling readiness (New vs Repeat job physical check - Step 4)
    tooling_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="NEW_JOB")
    tooling_order_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    physical_health_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    physical_health_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

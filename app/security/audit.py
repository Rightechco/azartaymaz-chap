from __future__ import annotations

import json
import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, String, Uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


def _json_safe(value: Any) -> Any:
    """Convert Decimal, UUID, and complex primitives into JSON-serializable structures."""
    return json.loads(json.dumps(value, default=_default_serializer, ensure_ascii=False))


def _default_serializer(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, uuid.UUID):
        return str(obj)
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    return str(obj)


class AuditLog(Base, UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin):
    """Immutable audit trail for RBAC compliance and sensitive financial/formula changes."""

    __tablename__ = "audit_logs"

    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    actor_role: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    resource_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    before_state: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    after_state: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(256), nullable=True)


async def record_audit_log(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
    actor_role: str,
    action: str,
    resource_type: str,
    resource_id: str | uuid.UUID,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        before_state=_json_safe(before_state) if before_state is not None else None,
        after_state=_json_safe(after_state) if after_state is not None else None,
        ip_address=ip_address,
        user_agent=user_agent[:256] if user_agent else None,
    )
    session.add(entry)
    return entry

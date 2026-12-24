from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.security.audit import AuditLog
from app.security.dependencies import require_permissions
from app.security.rbac import ActorContext

router = APIRouter(prefix="/audit-logs", tags=["Audit Logs"])


class AuditLogResponse(BaseModel):
    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    actor_role: str
    action: str
    resource_type: str
    resource_id: str
    before_state: dict[str, Any] | None
    after_state: dict[str, Any] | None
    created_at: datetime


@router.get("", response_model=list[AuditLogResponse])
async def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    actor: ActorContext = Depends(require_permissions("admin:audit:read")),
    db: AsyncSession = Depends(get_db),
) -> list[AuditLogResponse]:
    rows = (
        await db.scalars(
            select(AuditLog)
            .where(AuditLog.tenant_id == actor.tenant_id)
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
        )
    ).all()
    return [
        AuditLogResponse(
            id=r.id,
            actor_user_id=r.actor_user_id,
            actor_role=r.actor_role,
            action=r.action,
            resource_type=r.resource_type,
            resource_id=r.resource_id,
            before_state=r.before_state,
            after_state=r.after_state,
            created_at=r.created_at,
        )
        for r in rows
    ]

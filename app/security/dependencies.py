from __future__ import annotations

import uuid
from collections.abc import Callable, Coroutine
from typing import Any

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db, set_tenant_rls_context
from app.core.security import decode_token
from app.modules.auth.models import User
from app.modules.tenants.models import Tenant
from app.security.rbac import ActorContext, RoleCode, UserType

_bearer_scheme = HTTPBearer(auto_error=False)


def _extract_raw_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None,
) -> str:
    if credentials and credentials.credentials:
        return credentials.credentials
    settings = get_settings()
    cookie_token = request.cookies.get(settings.ACCESS_COOKIE_NAME)
    if cookie_token:
        return cookie_token
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication credentials were not provided.",
    )


async def get_current_actor(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> ActorContext:
    token = _extract_raw_token(request, credentials)
    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            raise ValueError("Invalid token type")
        user_id = uuid.UUID(str(payload["sub"]))
        tenant_id = uuid.UUID(str(payload["tid"]))
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
        ) from exc

    tenant = await db.scalar(
        select(Tenant).where(Tenant.id == tenant_id, Tenant.is_active.is_(True))
    )
    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant account is inactive or does not exist.",
        )

    user = await db.scalar(
        select(User).where(
            User.id == user_id,
            User.tenant_id == tenant_id,
            User.is_active.is_(True),
        )
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or unauthorized.",
        )

    await set_tenant_rls_context(db, tenant_id)

    return ActorContext(
        user_id=user.id,
        tenant_id=user.tenant_id,
        role=RoleCode(user.role_code),
        user_type=UserType(user.user_type),
        email=user.email,
        full_name=user.full_name,
        customer_id=user.customer_id,
        extra_permissions=frozenset(user.delegated_permissions or []),
    )


async def require_internal_actor(
    actor: ActorContext = Depends(get_current_actor),
) -> ActorContext:
    """Blocks external B2B customer portal users from touching any internal factory endpoint."""
    if not actor.is_internal:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="External B2B portal users cannot access internal factory endpoints.",
        )
    return actor


async def require_b2b_portal_actor(
    actor: ActorContext = Depends(get_current_actor),
) -> ActorContext:
    """Ensures only authenticated external B2B customers access the B2B portal."""
    if actor.user_type != UserType.EXTERNAL_B2B or actor.role != RoleCode.CUSTOMER_B2B:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Endpoint reserved for B2B customer portal accounts.",
        )
    if actor.customer_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Portal user is not linked to a customer profile.",
        )
    return actor


def require_permissions(
    *required: str,
    internal_only: bool = True,
) -> Callable[..., Coroutine[Any, Any, ActorContext]]:
    dep = require_internal_actor if internal_only else get_current_actor

    async def _guard(actor: ActorContext = Depends(dep)) -> ActorContext:
        missing = [perm for perm in required if not actor.has_permission(perm)]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission(s): {', '.join(missing)}",
            )
        return actor

    return _guard


def require_any_permission(
    *options: str,
    internal_only: bool = True,
) -> Callable[..., Coroutine[Any, Any, ActorContext]]:
    dep = require_internal_actor if internal_only else get_current_actor

    async def _guard(actor: ActorContext = Depends(dep)) -> ActorContext:
        if any(actor.has_permission(opt) for opt in options):
            return actor
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Requires one of permissions: {', '.join(options)}",
        )

    return _guard

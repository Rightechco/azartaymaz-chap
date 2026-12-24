from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import hash_password
from app.modules.auth.models import User
from app.modules.tenants.models import DEFAULT_TENANT_SETTINGS, Tenant
from app.modules.tenants.schemas import (
    TenantOnboardRequest,
    TenantOnboardResponse,
    TenantResponse,
    TenantSettingsUpdate,
)
from app.security.audit import record_audit_log
from app.security.dependencies import require_permissions
from app.security.rbac import ActorContext, RoleCode, UserType

saas_router = APIRouter(prefix="/tenants", tags=["SaaS Tenants"])
internal_tenant_router = APIRouter(prefix="/tenant", tags=["Tenant Configuration"])


@saas_router.post(
    "/onboard",
    response_model=TenantOnboardResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Onboard a new factory tenant in the SaaS platform",
)
async def onboard_tenant(
    payload: TenantOnboardRequest,
    db: AsyncSession = Depends(get_db),
) -> TenantOnboardResponse:
    existing = await db.scalar(select(Tenant).where(Tenant.slug == payload.slug))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Tenant slug '{payload.slug}' is already registered.",
        )

    tenant = Tenant(
        name=payload.factory_name.strip(),
        slug=payload.slug.strip().lower(),
        plan_tier=payload.plan_tier,
        is_active=True,
        settings_json=dict(DEFAULT_TENANT_SETTINGS),
    )
    db.add(tenant)
    await db.flush()

    admin_user = User(
        tenant_id=tenant.id,
        email=payload.admin_email,
        phone=payload.admin_phone,
        full_name=payload.admin_full_name.strip(),
        password_hash=hash_password(payload.admin_password),
        role_code=RoleCode.CEO_ADMIN.value,
        user_type=UserType.INTERNAL.value,
        is_active=True,
    )
    db.add(admin_user)
    await db.flush()

    await record_audit_log(
        db,
        tenant_id=tenant.id,
        actor_user_id=admin_user.id,
        actor_role=RoleCode.CEO_ADMIN.value,
        action="TENANT_ONBOARDED",
        resource_type="tenant",
        resource_id=tenant.id,
        after_state={"slug": tenant.slug, "plan_tier": tenant.plan_tier},
    )
    await db.commit()
    await db.refresh(tenant)

    return TenantOnboardResponse(
        tenant=TenantResponse(
            id=tenant.id,
            name=tenant.name,
            slug=tenant.slug,
            plan_tier=tenant.plan_tier,
            is_active=tenant.is_active,
            settings_json=tenant.settings_json,
            created_at=tenant.created_at,
        ),
        admin_user_id=admin_user.id,
        admin_email=admin_user.email,
    )


@internal_tenant_router.get(
    "/settings",
    response_model=TenantResponse,
)
async def get_current_tenant_settings(
    actor: ActorContext = Depends(require_permissions("admin:tenant:configure")),
    db: AsyncSession = Depends(get_db),
) -> TenantResponse:
    tenant = await db.scalar(select(Tenant).where(Tenant.id == actor.tenant_id))
    if tenant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found.")
    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        slug=tenant.slug,
        plan_tier=tenant.plan_tier,
        is_active=tenant.is_active,
        settings_json=tenant.settings_json,
        created_at=tenant.created_at,
    )


@internal_tenant_router.patch(
    "/settings",
    response_model=TenantResponse,
)
async def update_tenant_settings(
    payload: TenantSettingsUpdate,
    actor: ActorContext = Depends(require_permissions("admin:tenant:configure")),
    db: AsyncSession = Depends(get_db),
) -> TenantResponse:
    tenant = await db.scalar(select(Tenant).where(Tenant.id == actor.tenant_id))
    if tenant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found.")

    before = dict(tenant.settings_json)
    merged = {**before, **payload.settings_json}
    tenant.settings_json = merged

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="TENANT_SETTINGS_UPDATED",
        resource_type="tenant",
        resource_id=tenant.id,
        before_state=before,
        after_state=merged,
    )
    await db.commit()
    await db.refresh(tenant)

    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        slug=tenant.slug,
        plan_tier=tenant.plan_tier,
        is_active=tenant.is_active,
        settings_json=tenant.settings_json,
        created_at=tenant.created_at,
    )

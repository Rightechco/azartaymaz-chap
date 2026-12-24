from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.modules.auth.models import RefreshToken, User
from app.modules.auth.schemas import (
    DelegationUpdateRequest,
    LoginRequest,
    RbacCatalogResponse,
    RefreshRequest,
    RoleDefinitionSchema,
    TokenPairResponse,
    UserCreateRequest,
    UserSummary,
    UserUpdateRequest,
)
from app.modules.tenants.models import Tenant
from app.security.audit import record_audit_log
from app.security.dependencies import get_current_actor, require_permissions
from app.security.rbac import (
    PERMISSION_MODULES,
    ROLE_LABELS_FA,
    ROLE_PERMISSIONS,
    ActorContext,
    RoleCode,
    UserType,
)

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])
users_router = APIRouter(prefix="/users", tags=["User & RBAC Management"])


def _build_user_summary(user: User) -> UserSummary:
    role = RoleCode(user.role_code)
    perms = sorted(ROLE_PERMISSIONS.get(role, set()) | set(user.delegated_permissions or []))
    return UserSummary(
        id=user.id,
        tenant_id=user.tenant_id,
        email=user.email,
        phone=user.phone,
        full_name=user.full_name,
        role_code=role,
        role_label_fa=ROLE_LABELS_FA[role],
        user_type=UserType(user.user_type),
        customer_id=user.customer_id,
        is_active=user.is_active,
        permissions=perms,
        created_at=user.created_at,
    )


def _attach_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,  # type: ignore[arg-type]
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,  # type: ignore[arg-type]
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )


@auth_router.post(
    "/login",
    response_model=TokenPairResponse,
    summary="Authenticate for Next.js Web (Cookie/JWT) or Flutter Mobile/Tablet (JWT)",
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenPairResponse:
    tenant = await db.scalar(
        select(Tenant).where(Tenant.slug == payload.tenant_slug, Tenant.is_active.is_(True))
    )
    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid tenant or credentials.",
        )

    user = await db.scalar(
        select(User).where(
            User.tenant_id == tenant.id,
            User.email == payload.email,
            User.is_active.is_(True),
        )
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid tenant or credentials.",
        )

    settings = get_settings()
    jti = uuid.uuid4()
    access_token = create_access_token(
        subject=str(user.id),
        tenant_id=tenant.id,
        role_code=user.role_code,
        user_type=user.user_type,
        customer_id=user.customer_id,
    )
    refresh_token = create_refresh_token(
        subject=str(user.id),
        tenant_id=tenant.id,
        token_id=jti,
    )

    db.add(
        RefreshToken(
            tenant_id=tenant.id,
            user_id=user.id,
            token_jti=jti,
            token_hash=hash_token(refresh_token),
            device_type=payload.device_type,
            expires_at=datetime.now(timezone.utc)
            + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            revoked=False,
        )
    )
    await record_audit_log(
        db,
        tenant_id=tenant.id,
        actor_user_id=user.id,
        actor_role=user.role_code,
        action="USER_LOGIN",
        resource_type="user",
        resource_id=user.id,
        after_state={"device_type": payload.device_type},
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    await db.commit()

    if payload.set_cookies:
        _attach_auth_cookies(response, access_token, refresh_token)

    return TokenPairResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in_seconds=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=_build_user_summary(user),
    )


@auth_router.post(
    "/refresh",
    response_model=TokenPairResponse,
    summary="Rotate refresh token and issue a fresh token pair",
)
async def refresh_session(
    payload: RefreshRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenPairResponse:
    settings = get_settings()
    raw_refresh = payload.refresh_token or request.cookies.get(settings.REFRESH_COOKIE_NAME)
    if not raw_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token missing.",
        )

    try:
        claims = decode_token(raw_refresh)
        if claims.get("type") != "refresh":
            raise ValueError("Invalid token type")
        jti = uuid.UUID(str(claims["jti"]))
        user_id = uuid.UUID(str(claims["sub"]))
        tenant_id = uuid.UUID(str(claims["tid"]))
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        ) from exc

    stored = await db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_jti == jti,
            RefreshToken.tenant_id == tenant_id,
            RefreshToken.user_id == user_id,
        )
    )
    if (
        stored is None
        or stored.revoked
        or stored.token_hash != hash_token(raw_refresh)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked or is invalid.",
        )

    user = await db.scalar(
        select(User).where(
            User.id == user_id,
            User.tenant_id == tenant_id,
            User.is_active.is_(True),
        )
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User unavailable.")

    stored.revoked = True
    new_jti = uuid.uuid4()
    new_access = create_access_token(
        subject=str(user.id),
        tenant_id=tenant_id,
        role_code=user.role_code,
        user_type=user.user_type,
        customer_id=user.customer_id,
    )
    new_refresh = create_refresh_token(
        subject=str(user.id),
        tenant_id=tenant_id,
        token_id=new_jti,
    )

    db.add(
        RefreshToken(
            tenant_id=tenant_id,
            user_id=user.id,
            token_jti=new_jti,
            token_hash=hash_token(new_refresh),
            device_type=stored.device_type,
            expires_at=datetime.now(timezone.utc)
            + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            revoked=False,
        )
    )
    await db.commit()

    if payload.set_cookies:
        _attach_auth_cookies(response, new_access, new_refresh)

    return TokenPairResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        expires_in_seconds=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=_build_user_summary(user),
    )


@auth_router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
    db: AsyncSession = Depends(get_db),
) -> None:
    settings = get_settings()
    raw_refresh = (payload.refresh_token if payload else None) or request.cookies.get(
        settings.REFRESH_COOKIE_NAME
    )
    if raw_refresh:
        try:
            claims = decode_token(raw_refresh)
            jti = uuid.UUID(str(claims["jti"]))
            stored = await db.scalar(select(RefreshToken).where(RefreshToken.token_jti == jti))
            if stored is not None:
                stored.revoked = True
                await db.commit()
        except Exception:
            pass
    response.delete_cookie(settings.ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(settings.REFRESH_COOKIE_NAME, path="/api/v1/auth")


@auth_router.get("/me", response_model=UserSummary)
async def get_me(
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> UserSummary:
    user = await db.scalar(
        select(User).where(User.id == actor.user_id, User.tenant_id == actor.tenant_id)
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return _build_user_summary(user)


@users_router.post(
    "",
    response_model=UserSummary,
    status_code=status.HTTP_201_CREATED,
    summary="Create an internal staff member or B2B portal customer user",
)
async def create_user(
    payload: UserCreateRequest,
    actor: ActorContext = Depends(require_permissions("admin:users:manage")),
    db: AsyncSession = Depends(get_db),
) -> UserSummary:
    if payload.role_code == RoleCode.CUSTOMER_B2B:
        if payload.customer_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="customer_id is required when creating a CUSTOMER_B2B portal user.",
            )
        user_type = UserType.EXTERNAL_B2B.value
    else:
        user_type = UserType.INTERNAL.value

    existing = await db.scalar(
        select(User).where(
            User.tenant_id == actor.tenant_id,
            User.email == payload.email,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"User with email '{payload.email}' already exists in this tenant.",
        )

    user = User(
        tenant_id=actor.tenant_id,
        email=payload.email,
        phone=payload.phone,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role_code=payload.role_code.value,
        user_type=user_type,
        customer_id=payload.customer_id,
        is_active=True,
    )
    db.add(user)
    await db.flush()

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="USER_CREATED",
        resource_type="user",
        resource_id=user.id,
        after_state={"email": user.email, "role_code": user.role_code, "user_type": user.user_type},
    )
    await db.commit()
    await db.refresh(user)
    return _build_user_summary(user)


@users_router.get("/rbac/catalog", response_model=RbacCatalogResponse)
async def get_rbac_catalog(
    actor: ActorContext = Depends(require_permissions("admin:users:manage")),
) -> RbacCatalogResponse:
    """Returns all modular permissions and initial roles so any newly added module appears automatically."""
    roles = [
        RoleDefinitionSchema(
            role_code=role,
            role_label_fa=ROLE_LABELS_FA[role],
            user_type=UserType.EXTERNAL_B2B if role == RoleCode.CUSTOMER_B2B else UserType.INTERNAL,
            default_permissions=sorted(ROLE_PERMISSIONS.get(role, set())),
        )
        for role in RoleCode
    ]
    return RbacCatalogResponse(modules=PERMISSION_MODULES, roles=roles)  # type: ignore[arg-type]


@users_router.patch("/{user_id}", response_model=UserSummary)
async def update_user(
    user_id: uuid.UUID,
    payload: UserUpdateRequest,
    actor: ActorContext = Depends(require_permissions("admin:users:manage")),
    db: AsyncSession = Depends(get_db),
) -> UserSummary:
    user = await db.scalar(
        select(User).where(User.id == user_id, User.tenant_id == actor.tenant_id)
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="کاربر یافت نشد.")

    before = {
        "full_name": user.full_name,
        "role_code": user.role_code,
        "is_active": user.is_active,
        "delegated_permissions": list(user.delegated_permissions or []),
    }

    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        user.phone = payload.phone.strip() or None
    if payload.role_code is not None:
        user.role_code = payload.role_code.value
        user.user_type = (
            UserType.EXTERNAL_B2B.value
            if payload.role_code == RoleCode.CUSTOMER_B2B
            else UserType.INTERNAL.value
        )
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)
    if payload.delegated_permissions is not None:
        user.delegated_permissions = sorted(set(payload.delegated_permissions))

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="USER_UPDATED",
        resource_type="user",
        resource_id=user.id,
        before_state=before,
        after_state={
            "full_name": user.full_name,
            "role_code": user.role_code,
            "is_active": user.is_active,
            "delegated_permissions": list(user.delegated_permissions or []),
        },
    )
    await db.commit()
    await db.refresh(user)
    return _build_user_summary(user)


@users_router.get("", response_model=list[UserSummary])
async def list_users(
    actor: ActorContext = Depends(require_permissions("admin:users:manage")),
    db: AsyncSession = Depends(get_db),
) -> list[UserSummary]:
    rows = (
        await db.scalars(
            select(User)
            .where(User.tenant_id == actor.tenant_id)
            .order_by(User.created_at.desc())
        )
    ).all()
    return [_build_user_summary(u) for u in rows]


@users_router.patch("/{user_id}/delegation", response_model=UserSummary)
async def update_temporary_delegation(
    user_id: uuid.UUID,
    payload: DelegationUpdateRequest,
    actor: ActorContext = Depends(require_permissions("admin:users:manage")),
    db: AsyncSession = Depends(get_db),
) -> UserSummary:
    user = await db.scalar(
        select(User).where(User.id == user_id, User.tenant_id == actor.tenant_id)
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    before = list(user.delegated_permissions or [])
    user.delegated_permissions = sorted(set(payload.delegated_permissions))

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="USER_DELEGATION_UPDATED",
        resource_type="user",
        resource_id=user.id,
        before_state={"delegated_permissions": before},
        after_state={"delegated_permissions": user.delegated_permissions},
    )
    await db.commit()
    await db.refresh(user)
    return _build_user_summary(user)

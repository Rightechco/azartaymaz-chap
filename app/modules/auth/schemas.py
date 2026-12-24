from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.security.rbac import RoleCode, UserType


class LoginRequest(BaseModel):
    tenant_slug: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)
    device_type: str = Field(
        default="WEB_NEXTJS",
        pattern=r"^(WEB_NEXTJS|MOBILE_FLUTTER|TABLET_WORKSHOP|API_CLIENT)$",
    )
    set_cookies: bool = Field(
        default=False,
        description="Enable HttpOnly cookies for Next.js web sessions.",
    )

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("tenant_slug")
    @classmethod
    def clean_slug(cls, v: str) -> str:
        return v.strip().lower()


class RefreshRequest(BaseModel):
    refresh_token: str | None = None
    set_cookies: bool = False


class UserCreateRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    phone: str | None = Field(default=None, max_length=32)
    full_name: str = Field(..., min_length=2, max_length=160)
    password: str = Field(..., min_length=8, max_length=128)
    role_code: RoleCode
    customer_id: uuid.UUID | None = Field(
        default=None,
        description="Required when role_code is CUSTOMER_B2B.",
    )

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: str) -> str:
        if "@" not in v:
            raise ValueError("Invalid email address.")
        return v.strip().lower()


class DelegationUpdateRequest(BaseModel):
    delegated_permissions: list[str]


class UserUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=32)
    role_code: RoleCode | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)
    delegated_permissions: list[str] | None = None


class PermissionItemSchema(BaseModel):
    code: str
    label_fa: str


class PermissionModuleSchema(BaseModel):
    key: str
    title_fa: str
    description_fa: str
    permissions: list[PermissionItemSchema]


class RoleDefinitionSchema(BaseModel):
    role_code: RoleCode
    role_label_fa: str
    user_type: UserType
    default_permissions: list[str]


class RbacCatalogResponse(BaseModel):
    modules: list[PermissionModuleSchema]
    roles: list[RoleDefinitionSchema]


class UserSummary(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    email: str
    phone: str | None
    full_name: str
    role_code: RoleCode
    role_label_fa: str
    user_type: UserType
    customer_id: uuid.UUID | None
    is_active: bool
    permissions: list[str]
    created_at: datetime | None = None


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: UserSummary

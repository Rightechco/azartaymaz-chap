from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


class TenantOnboardRequest(BaseModel):
    factory_name: str = Field(..., min_length=2, max_length=200)
    slug: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    plan_tier: str = Field(default="PRO", pattern=r"^(STARTER|PRO|ENTERPRISE)$")
    admin_full_name: str = Field(..., min_length=2, max_length=160)
    admin_email: str = Field(..., min_length=5, max_length=255)
    admin_phone: str | None = Field(default=None, max_length=32)
    admin_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("admin_email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        if "@" not in v:
            raise ValueError("Invalid email address.")
        return v.strip().lower()


class TenantSettingsUpdate(BaseModel):
    settings_json: dict[str, Any]


class TenantResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    plan_tier: str
    is_active: bool
    settings_json: dict[str, Any]
    created_at: datetime


class TenantOnboardResponse(BaseModel):
    tenant: TenantResponse
    admin_user_id: uuid.UUID
    admin_email: str

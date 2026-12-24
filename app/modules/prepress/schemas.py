from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class PreflightTechnicalUpdate(BaseModel):
    preflight_status: str = Field(..., pattern=r"^(PASSED|FAILED_NEEDS_REVISION)$")
    cmyk_pantone_verified: bool = True
    pantone_codes: list[str] = Field(default_factory=list)
    trapping_ok: bool = True
    bleed_safe_margin_ok: bool = True
    eyemark_verified: bool = True
    eyemark_spec: str | None = Field(
        default=None, description="e.g., 5x10mm Black on White contrast for sensor"
    )
    notes: str | None = None


class ProofPublishRequest(BaseModel):
    proof_notes: str = Field(..., min_length=2, max_length=2000)


class ToolingReadinessRequest(BaseModel):
    tooling_id: uuid.UUID | None = None
    tooling_mode: str = Field(..., pattern=r"^(NEW_JOB|REPEAT_JOB)$")
    tooling_order_code: str | None = Field(default=None, max_length=64)
    physical_health_verified: bool = True
    physical_health_notes: str | None = None


class ProofSignRequest(BaseModel):
    signer_full_name: str = Field(..., min_length=2, max_length=160)
    legal_acknowledgment_accepted: bool = True


class PrepressIntegrationSettingsResponse(BaseModel):
    ai_provider: str = "OPENAI"
    has_openai_key: bool = False
    openai_key_preview: str | None = None
    has_google_ai_key: bool = False
    google_ai_key_preview: str | None = None
    has_bale_token: bool = False
    bale_token_preview: str | None = None
    default_order_taker_chat_id: str = ""


class PrepressIntegrationSettingsUpdate(BaseModel):
    ai_provider: str | None = Field(default=None, pattern=r"^(OPENAI|GOOGLE_AI_STUDIO)$")
    openai_api_key: str | None = None
    google_ai_api_key: str | None = None
    bale_bot_token: str | None = None
    default_order_taker_chat_id: str | None = None


class AiConceptGenerateRequest(BaseModel):
    provider: str = Field(default="OPENAI", pattern=r"^(OPENAI|GOOGLE_AI_STUDIO)$")
    api_key: str | None = None
    custom_prompt: str | None = Field(default=None, max_length=2000)


class BaleSendDesignRequest(BaseModel):
    order_taker_chat_id: str | None = None
    customer_chat_id: str | None = None
    message: str | None = Field(default=None, max_length=2000)
    attach_ai_concept: bool = True


class BaleFeedbackRequest(BaseModel):
    decision: str = Field(..., pattern=r"^(APPROVED|REVISION_REQUESTED)$")
    sender_role: str = Field(default="CUSTOMER", pattern=r"^(CUSTOMER|ORDER_TAKER)$")
    comment: str = Field(default="", max_length=2000)


class PrepressRecordResponse(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID
    artwork_filename: str | None
    artwork_sha256: str | None
    artwork_uploaded_at: datetime | None
    preflight_status: str
    preflight_report_json: dict[str, Any]
    proof_sheet_filename: str | None
    proof_sheet_sha256: str | None
    proof_notes: str | None
    proof_sent_at: datetime | None
    customer_signer_name: str | None
    customer_signed_at: datetime | None
    customer_signature_hash: str | None
    legal_acknowledgment_accepted: bool
    tooling_mode: str
    tooling_order_code: str | None
    physical_health_verified: bool
    physical_health_notes: str | None
    order_number: str | None = None
    customer_name: str | None = None
    product_title: str | None = None
    quantity_labels: int | None = None
    order_spec_no_price: dict[str, Any] | None = None

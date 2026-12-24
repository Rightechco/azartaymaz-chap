from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.storage import get_storage
from app.modules.crm.models import Customer
from app.modules.orders.models import SalesOrder
from app.modules.orders.schemas import OrderStationStatus
from app.modules.prepress.integrations import (
    build_label_design_prompt,
    fetch_bale_updates,
    generate_ai_label_concept,
    mask_secret,
    send_design_to_bale,
    utc_now_iso,
)
from app.modules.prepress.models import PrepressRecord
from app.modules.prepress.preflight import analyze_artwork_bytes
from app.modules.prepress.schemas import (
    AiConceptGenerateRequest,
    BaleFeedbackRequest,
    BaleSendDesignRequest,
    PreflightTechnicalUpdate,
    PrepressIntegrationSettingsResponse,
    PrepressIntegrationSettingsUpdate,
    PrepressRecordResponse,
    ToolingReadinessRequest,
)
from app.modules.tenants.models import Tenant
from app.security.audit import record_audit_log
from app.security.dependencies import require_permissions
from app.security.rbac import ActorContext

router = APIRouter(prefix="/prepress", tags=["Pre-Press, Pre-flight & Proofing"])
bale_webhook_router = APIRouter(prefix="/prepress", tags=["Bale Messenger Webhook"])


_PRICE_KEYS = {
    "pricing_breakdown",
    "unit_price_per_label_irr",
    "total_price_irr",
    "vat_amount_irr",
    "plate_and_tooling_cost_irr",
    "last_price_irr",
    "last_price_date",
    "manual_pricing",
    "payment_terms_text",
    "invoice_type",
}


def _strip_price_fields(details: dict[str, Any] | None) -> dict[str, Any] | None:
    if not details:
        return None
    return {k: v for k, v in details.items() if k not in _PRICE_KEYS}


def to_prepress_response(
    rec: PrepressRecord,
    order: SalesOrder | None = None,
    customer_name: str | None = None,
) -> PrepressRecordResponse:
    return PrepressRecordResponse(
        id=rec.id,
        order_id=rec.order_id,
        artwork_filename=rec.artwork_filename,
        artwork_sha256=rec.artwork_sha256,
        artwork_uploaded_at=rec.artwork_uploaded_at,
        preflight_status=rec.preflight_status,
        preflight_report_json=rec.preflight_report_json or {},
        proof_sheet_filename=rec.proof_sheet_filename,
        proof_sheet_sha256=rec.proof_sheet_sha256,
        proof_notes=rec.proof_notes,
        proof_sent_at=rec.proof_sent_at,
        customer_signer_name=rec.customer_signer_name,
        customer_signed_at=rec.customer_signed_at,
        customer_signature_hash=rec.customer_signature_hash,
        legal_acknowledgment_accepted=rec.legal_acknowledgment_accepted,
        tooling_mode=rec.tooling_mode,
        tooling_order_code=rec.tooling_order_code,
        physical_health_verified=rec.physical_health_verified,
        physical_health_notes=rec.physical_health_notes,
        order_number=order.order_number if order else None,
        customer_name=customer_name,
        product_title=order.product_title if order else None,
        quantity_labels=order.quantity_labels if order else None,
        order_spec_no_price=_strip_price_fields(order.order_form_details if order else None),
    )


async def _get_gated_order_and_prepress(
    db: AsyncSession, tenant_id: uuid.UUID, order_id: uuid.UUID
) -> tuple[SalesOrder, PrepressRecord]:
    order = await db.scalar(
        select(SalesOrder).where(SalesOrder.id == order_id, SalesOrder.tenant_id == tenant_id)
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if not order.finance_gate_passed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order has not passed the Financial Control Gate yet.",
        )
    rec = await db.scalar(
        select(PrepressRecord).where(
            PrepressRecord.order_id == order.id, PrepressRecord.tenant_id == tenant_id
        )
    )
    if rec is None:
        rec = PrepressRecord(tenant_id=tenant_id, order_id=order.id, tooling_mode=order.job_type)
        db.add(rec)
        await db.flush()
    return order, rec


@router.get("/queue", response_model=list[PrepressRecordResponse])
async def list_prepress_queue(
    actor: ActorContext = Depends(require_permissions("prepress:read")),
    db: AsyncSession = Depends(get_db),
) -> list[PrepressRecordResponse]:
    rows = (
        await db.execute(
            select(PrepressRecord, SalesOrder, Customer.company_name)
            .join(SalesOrder, SalesOrder.id == PrepressRecord.order_id)
            .outerjoin(Customer, Customer.id == SalesOrder.customer_id)
            .where(
                PrepressRecord.tenant_id == actor.tenant_id,
                SalesOrder.finance_gate_passed.is_(True),
            )
            .order_by(PrepressRecord.created_at.desc())
        )
    ).all()
    return [to_prepress_response(rec, order, cust_name) for rec, order, cust_name in rows]


@router.post("/orders/{order_id}/artwork", response_model=PrepressRecordResponse)
async def upload_artwork_internal(
    order_id: uuid.UUID,
    file: UploadFile = File(...),
    actor: ActorContext = Depends(require_permissions("prepress:read")),
    db: AsyncSession = Depends(get_db),
) -> PrepressRecordResponse:
    order, rec = await _get_gated_order_and_prepress(db, actor.tenant_id, order_id)
    data = await file.read()
    if not data:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Empty file.")

    storage = get_storage()
    key, sha256 = storage.save_bytes(
        tenant_id=actor.tenant_id,
        folder="artwork",
        filename=file.filename or "artwork.pdf",
        data=data,
    )
    auto_report = analyze_artwork_bytes(file.filename or "artwork.pdf", data)

    rec.artwork_filename = file.filename or "artwork.pdf"
    rec.artwork_storage_key = key
    rec.artwork_sha256 = sha256
    rec.artwork_uploaded_at = datetime.now(timezone.utc)
    rec.preflight_report_json = {"automated": auto_report}

    await db.commit()
    await db.refresh(rec)
    return to_prepress_response(rec)



@router.patch("/orders/{order_id}/preflight", response_model=PrepressRecordResponse)
async def update_preflight_check(
    order_id: uuid.UUID,
    payload: PreflightTechnicalUpdate,
    actor: ActorContext = Depends(require_permissions("prepress:approve_technical")),
    db: AsyncSession = Depends(get_db),
) -> PrepressRecordResponse:
    _, rec = await _get_gated_order_and_prepress(db, actor.tenant_id, order_id)
    report = dict(rec.preflight_report_json or {})
    report["technical"] = payload.model_dump()
    rec.preflight_status = payload.preflight_status
    rec.preflight_report_json = report

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="PREFLIGHT_CHECK_UPDATED",
        resource_type="prepress_record",
        resource_id=rec.id,
        after_state={"preflight_status": rec.preflight_status},
    )
    await db.commit()
    await db.refresh(rec)
    return to_prepress_response(rec)



@router.post("/orders/{order_id}/proof-sheet", response_model=PrepressRecordResponse)
async def publish_proof_sheet(
    order_id: uuid.UUID,
    proof_notes: str = Form(...),
    file: UploadFile | None = File(default=None),
    actor: ActorContext = Depends(require_permissions("prepress:approve_technical")),
    db: AsyncSession = Depends(get_db),
) -> PrepressRecordResponse:
    order, rec = await _get_gated_order_and_prepress(db, actor.tenant_id, order_id)
    if rec.preflight_status != "PASSED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Pre-flight check must PASS before sending proof sheet to customer.",
        )

    if file is not None:
        data = await file.read()
        key, sha256 = get_storage().save_bytes(
            tenant_id=actor.tenant_id,
            folder="proofs",
            filename=file.filename or "proof_sheet.pdf",
            data=data,
        )
        rec.proof_sheet_filename = file.filename or "proof_sheet.pdf"
        rec.proof_sheet_storage_key = key
        rec.proof_sheet_sha256 = sha256
    elif rec.artwork_storage_key:
        rec.proof_sheet_filename = f"PROOF_{rec.artwork_filename}"
        rec.proof_sheet_storage_key = rec.artwork_storage_key
        rec.proof_sheet_sha256 = rec.artwork_sha256

    rec.proof_notes = proof_notes.strip()
    rec.proof_sent_at = datetime.now(timezone.utc)
    order.proof_approved = False
    order.station_status = OrderStationStatus.PENDING_PROOF_APPROVAL.value

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="PROOF_SHEET_PUBLISHED",
        resource_type="prepress_record",
        resource_id=rec.id,
        after_state={"order_id": order.id, "proof_notes": rec.proof_notes},
    )
    await db.commit()
    await db.refresh(rec)
    return to_prepress_response(rec)



@router.patch("/orders/{order_id}/tooling", response_model=PrepressRecordResponse)
async def update_tooling_readiness(
    order_id: uuid.UUID,
    payload: ToolingReadinessRequest,
    actor: ActorContext = Depends(require_permissions("tooling:manage")),
    db: AsyncSession = Depends(get_db),
) -> PrepressRecordResponse:
    order, rec = await _get_gated_order_and_prepress(db, actor.tenant_id, order_id)
    if payload.tooling_id is not None:
        order.tooling_id = payload.tooling_id
    rec.tooling_mode = payload.tooling_mode
    rec.tooling_order_code = payload.tooling_order_code
    rec.physical_health_verified = payload.physical_health_verified
    rec.physical_health_notes = payload.physical_health_notes

    if order.proof_approved:
        order.station_status = OrderStationStatus.WAITING_TOOLING.value

    await db.commit()
    await db.refresh(rec)
    return to_prepress_response(rec)



@router.post("/orders/{order_id}/approve", response_model=PrepressRecordResponse)
async def approve_prepress_gate(
    order_id: uuid.UUID,
    actor: ActorContext = Depends(require_permissions("prepress:approve_technical")),
    db: AsyncSession = Depends(get_db),
) -> PrepressRecordResponse:
    order, rec = await _get_gated_order_and_prepress(db, actor.tenant_id, order_id)

    missing: list[str] = []
    if rec.preflight_status != "PASSED":
        missing.append("Pre-flight check PASSED")
    if not order.proof_approved:
        missing.append("Customer digital proof signature")
    if not rec.physical_health_verified and not rec.tooling_order_code:
        missing.append("Tooling readiness (new tooling order or repeat physical health check)")
    if missing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot approve Prepress Gate; missing: {', '.join(missing)}.",
        )

    order.prepress_approved = True
    order.prepress_approved_by_id = actor.user_id
    order.prepress_approved_at = datetime.now(timezone.utc)
    order.station_status = OrderStationStatus.READY_FOR_PLANNING.value

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="PREPRESS_GATE_APPROVED",
        resource_type="sales_order",
        resource_id=order.id,
        after_state={"station_status": order.station_status},
    )
    await db.commit()
    await db.refresh(rec)
    return to_prepress_response(rec)


def _get_prepress_integrations(tenant: Tenant | None) -> dict[str, str]:
    if tenant is None or not isinstance(tenant.settings_json, dict):
        return {}
    raw = tenant.settings_json.get("prepress_integrations")
    return dict(raw) if isinstance(raw, dict) else {}


@router.get("/integrations", response_model=PrepressIntegrationSettingsResponse)
async def get_prepress_integrations(
    actor: ActorContext = Depends(require_permissions("prepress:read")),
    db: AsyncSession = Depends(get_db),
) -> PrepressIntegrationSettingsResponse:
    tenant = await db.scalar(select(Tenant).where(Tenant.id == actor.tenant_id))
    cfg = _get_prepress_integrations(tenant)
    openai_key = cfg.get("openai_api_key", "")
    google_key = cfg.get("google_ai_api_key", "")
    bale_token = cfg.get("bale_bot_token", "")
    return PrepressIntegrationSettingsResponse(
        ai_provider=cfg.get("ai_provider", "OPENAI"),
        has_openai_key=bool(openai_key),
        openai_key_preview=mask_secret(openai_key),
        has_google_ai_key=bool(google_key),
        google_ai_key_preview=mask_secret(google_key),
        has_bale_token=bool(bale_token),
        bale_token_preview=mask_secret(bale_token),
        default_order_taker_chat_id=cfg.get("default_order_taker_chat_id", ""),
    )


@router.patch("/integrations", response_model=PrepressIntegrationSettingsResponse)
async def update_prepress_integrations(
    payload: PrepressIntegrationSettingsUpdate,
    actor: ActorContext = Depends(require_permissions("prepress:read")),
    db: AsyncSession = Depends(get_db),
) -> PrepressIntegrationSettingsResponse:
    tenant = await db.scalar(select(Tenant).where(Tenant.id == actor.tenant_id))
    if tenant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found.")
    settings_json = dict(tenant.settings_json or {})
    cfg = _get_prepress_integrations(tenant)

    if payload.ai_provider is not None:
        cfg["ai_provider"] = payload.ai_provider
    if payload.openai_api_key is not None and payload.openai_api_key.strip():
        cfg["openai_api_key"] = payload.openai_api_key.strip()
    if payload.google_ai_api_key is not None and payload.google_ai_api_key.strip():
        cfg["google_ai_api_key"] = payload.google_ai_api_key.strip()
    if payload.bale_bot_token is not None and payload.bale_bot_token.strip():
        cfg["bale_bot_token"] = payload.bale_bot_token.strip()
    if payload.default_order_taker_chat_id is not None:
        cfg["default_order_taker_chat_id"] = payload.default_order_taker_chat_id.strip()

    settings_json["prepress_integrations"] = cfg
    tenant.settings_json = settings_json
    await db.commit()
    await db.refresh(tenant)
    return await get_prepress_integrations(actor=actor, db=db)


@router.post("/orders/{order_id}/ai-concept", response_model=PrepressRecordResponse)
async def generate_ai_design_concept(
    order_id: uuid.UUID,
    payload: AiConceptGenerateRequest,
    actor: ActorContext = Depends(require_permissions("prepress:read")),
    db: AsyncSession = Depends(get_db),
) -> PrepressRecordResponse:
    order, rec = await _get_gated_order_and_prepress(db, actor.tenant_id, order_id)
    tenant = await db.scalar(select(Tenant).where(Tenant.id == actor.tenant_id))
    cust = await db.scalar(select(Customer).where(Customer.id == order.customer_id))
    cfg = _get_prepress_integrations(tenant)

    api_key = (payload.api_key or "").strip()
    if not api_key:
        api_key = (
            cfg.get("openai_api_key", "")
            if payload.provider == "OPENAI"
            else cfg.get("google_ai_api_key", "")
        )
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="کلید API هوش مصنوعی (ChatGPT یا Google AI Studio) وارد نشده است. لطفاً ابتدا کلید API را در تنظیمات طراحی ثبت نمایید.",
        )

    spec = _strip_price_fields(order.order_form_details) or {}
    prompt = build_label_design_prompt(
        product_title=order.product_title,
        customer_name=cust.company_name if cust else "مشتری",
        spec=spec,
        custom_prompt=payload.custom_prompt,
    )
    try:
        image_data_url, model_used = await generate_ai_label_concept(
            provider=payload.provider,
            api_key=api_key,
            prompt=prompt,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"خطا در ارتباط با سرویس هوش مصنوعی: {exc}",
        ) from exc

    report = dict(rec.preflight_report_json or {})
    report["ai_concept"] = {
        "provider": payload.provider,
        "model_used": model_used,
        "prompt_used": prompt,
        "custom_prompt": payload.custom_prompt or "",
        "image_data_url": image_data_url,
        "generated_at": utc_now_iso(),
    }
    rec.preflight_report_json = report
    await db.commit()
    await db.refresh(rec)
    return to_prepress_response(rec, order, cust.company_name if cust else None)


async def _apply_bale_feedback(
    db: AsyncSession,
    *,
    order: SalesOrder,
    rec: PrepressRecord,
    decision: str,
    sender_role: str,
    comment: str,
) -> None:
    report = dict(rec.preflight_report_json or {})
    bale = dict(report.get("bale_review") or {})
    history = list(bale.get("feedback_history") or [])
    history.append(
        {
            "decision": decision,
            "sender_role": sender_role,
            "comment": comment.strip(),
            "at": utc_now_iso(),
        }
    )
    bale["status"] = decision
    bale["latest_comment"] = comment.strip()
    bale["latest_sender_role"] = sender_role
    bale["updated_at"] = utc_now_iso()
    bale["feedback_history"] = history
    report["bale_review"] = bale
    rec.preflight_report_json = report

    if decision == "APPROVED":
        order.proof_approved = True
        rec.customer_signer_name = (
            "تایید نهایی در پیام‌رسان بله (سفارش‌گیرنده/مشتری)"
            if not rec.customer_signer_name
            else rec.customer_signer_name
        )
        rec.customer_signed_at = datetime.now(timezone.utc)
    else:
        order.proof_approved = False


@router.post("/orders/{order_id}/bale/send", response_model=PrepressRecordResponse)
async def send_design_to_bale_endpoint(
    order_id: uuid.UUID,
    payload: BaleSendDesignRequest,
    actor: ActorContext = Depends(require_permissions("prepress:read")),
    db: AsyncSession = Depends(get_db),
) -> PrepressRecordResponse:
    order, rec = await _get_gated_order_and_prepress(db, actor.tenant_id, order_id)
    tenant = await db.scalar(select(Tenant).where(Tenant.id == actor.tenant_id))
    cust = await db.scalar(select(Customer).where(Customer.id == order.customer_id))
    cfg = _get_prepress_integrations(tenant)

    bot_token = cfg.get("bale_bot_token", "").strip()
    order_taker_chat = (payload.order_taker_chat_id or cfg.get("default_order_taker_chat_id", "")).strip()
    customer_chat = (payload.customer_chat_id or "").strip()

    report = dict(rec.preflight_report_json or {})
    ai_concept = report.get("ai_concept") or {}
    image_data_url = ai_concept.get("image_data_url") if payload.attach_ai_concept else None

    caption = (
        f"🎨 طرح نمونه برای بازبینی و تایید نهایی\n"
        f"شماره سفارش: {order.order_number}\n"
        f"محصول: {order.product_title}\n"
        f"مشتری: {cust.company_name if cust else '-'}\n"
    )
    if payload.message and payload.message.strip():
        caption += f"توضیحات طراح: {payload.message.strip()}\n"
    caption += "لطفاً طرح را بررسی کرده و تایید نهایی یا موارد اصلاحی را ارسال نمایید."

    delivery_results: list[dict[str, str]] = []
    if bot_token and (order_taker_chat or customer_chat):
        for role_label, chat_id in (("سفارش‌گیرنده", order_taker_chat), ("مشتری", customer_chat)):
            if not chat_id:
                continue
            try:
                await send_design_to_bale(
                    bot_token=bot_token,
                    chat_id=chat_id,
                    order_id=str(order.id),
                    caption=caption,
                    image_data_url=image_data_url,
                )
                delivery_results.append({"target": role_label, "chat_id": chat_id, "status": "SENT"})
            except Exception as exc:
                delivery_results.append(
                    {"target": role_label, "chat_id": chat_id, "status": f"ERROR: {str(exc)[:120]}"}
                )

    bale = dict(report.get("bale_review") or {})
    bale.update(
        {
            "status": "SENT_FOR_REVIEW",
            "order_taker_chat_id": order_taker_chat,
            "customer_chat_id": customer_chat,
            "sent_at": utc_now_iso(),
            "delivery_mode": "BALE_API" if (bot_token and delivery_results) else "LOCAL_QUEUE",
            "delivery_results": delivery_results,
            "sent_message": payload.message or "",
        }
    )
    report["bale_review"] = bale
    rec.preflight_report_json = report
    await db.commit()
    await db.refresh(rec)
    return to_prepress_response(rec, order, cust.company_name if cust else None)


@router.post("/orders/{order_id}/bale/feedback", response_model=PrepressRecordResponse)
async def record_bale_feedback_endpoint(
    order_id: uuid.UUID,
    payload: BaleFeedbackRequest,
    actor: ActorContext = Depends(require_permissions("prepress:read")),
    db: AsyncSession = Depends(get_db),
) -> PrepressRecordResponse:
    order, rec = await _get_gated_order_and_prepress(db, actor.tenant_id, order_id)
    cust = await db.scalar(select(Customer).where(Customer.id == order.customer_id))
    await _apply_bale_feedback(
        db,
        order=order,
        rec=rec,
        decision=payload.decision,
        sender_role=payload.sender_role,
        comment=payload.comment or ("تایید نهایی طرح" if payload.decision == "APPROVED" else "نیاز به اصلاح طرح"),
    )
    await db.commit()
    await db.refresh(rec)
    return to_prepress_response(rec, order, cust.company_name if cust else None)


@router.post("/orders/{order_id}/bale/sync", response_model=PrepressRecordResponse)
async def sync_bale_updates_endpoint(
    order_id: uuid.UUID,
    actor: ActorContext = Depends(require_permissions("prepress:read")),
    db: AsyncSession = Depends(get_db),
) -> PrepressRecordResponse:
    order, rec = await _get_gated_order_and_prepress(db, actor.tenant_id, order_id)
    tenant = await db.scalar(select(Tenant).where(Tenant.id == actor.tenant_id))
    cust = await db.scalar(select(Customer).where(Customer.id == order.customer_id))
    cfg = _get_prepress_integrations(tenant)
    bot_token = cfg.get("bale_bot_token", "").strip()
    if not bot_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="توکن ربات بله در تنظیمات ثبت نشده است.",
        )

    updates = await fetch_bale_updates(bot_token=bot_token)
    report = dict(rec.preflight_report_json or {})
    bale = dict(report.get("bale_review") or {})
    target_chats = {
        c for c in (bale.get("order_taker_chat_id"), bale.get("customer_chat_id")) if c
    }
    order_id_str = str(order.id)

    for upd in updates:
        cb = upd.get("callback_query")
        if cb and isinstance(cb, dict):
            data = str(cb.get("data") or "")
            if data == f"approve:{order_id_str}":
                await _apply_bale_feedback(
                    db, order=order, rec=rec, decision="APPROVED", sender_role="CUSTOMER", comment="تایید شده از طریق دکمه بله"
                )
            elif data == f"reject:{order_id_str}":
                await _apply_bale_feedback(
                    db,
                    order=order,
                    rec=rec,
                    decision="REVISION_REQUESTED",
                    sender_role="CUSTOMER",
                    comment="درخواست اصلاحیه ثبت شده از طریق دکمه بله",
                )
        msg = upd.get("message")
        if msg and isinstance(msg, dict):
            chat_id = str((msg.get("chat") or {}).get("id") or "")
            text = str(msg.get("text") or "").strip()
            if chat_id in target_chats and text:
                sender_role = "ORDER_TAKER" if chat_id == bale.get("order_taker_chat_id") else "CUSTOMER"
                await _apply_bale_feedback(
                    db, order=order, rec=rec, decision="REVISION_REQUESTED", sender_role=sender_role, comment=text
                )

    await db.commit()
    await db.refresh(rec)
    return to_prepress_response(rec, order, cust.company_name if cust else None)


@bale_webhook_router.post("/bale/webhook")
async def bale_bot_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Receives live callback queries & revision text from Bale Messenger Bot."""
    upd = await request.json()
    cb = upd.get("callback_query")
    if cb and isinstance(cb, dict):
        data = str(cb.get("data") or "")
        if ":" in data:
            action, order_id_str = data.split(":", 1)
            try:
                oid = uuid.UUID(order_id_str)
            except ValueError:
                return {"status": "ignored"}
            order = await db.scalar(select(SalesOrder).where(SalesOrder.id == oid))
            rec = await db.scalar(select(PrepressRecord).where(PrepressRecord.order_id == oid))
            if order and rec:
                decision = "APPROVED" if action == "approve" else "REVISION_REQUESTED"
                comment = "تایید نهایی در بله" if decision == "APPROVED" else "رد طرح در بله (در انتظار متن اصلاحیه)"
                await _apply_bale_feedback(
                    db, order=order, rec=rec, decision=decision, sender_role="CUSTOMER", comment=comment
                )
                await db.commit()
                return {"status": "updated"}
    return {"status": "ok"}

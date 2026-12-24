from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.crm.models import Customer
from app.modules.orders.models import JobCard, SalesOrder
from app.modules.orders.schemas import (
    AzarTaimazOrderFormRequest,
    FinanceGateApproveRequest,
    JobCardCreateRequest,
    JobCardResponse,
    OrderApprovalActionRequest,
    OrderCreateFromProformaRequest,
    OrderStationStatus,
    SalesOrderResponse,
)
from app.modules.orders.service import (
    create_azar_taimaz_order,
    create_order_with_prepress,
    to_order_response,
    update_azar_taimaz_order,
)
from app.modules.prepress.models import PrepressRecord
from app.modules.pricing.models import ProformaInvoice
from app.security.audit import record_audit_log
from app.security.dependencies import require_internal_actor, require_permissions
from app.security.rbac import ActorContext

router = APIRouter(prefix="/orders", tags=["Orders, Financial Gate & Planning Job Cards"])


@router.post("", response_model=SalesOrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order_from_proforma(
    payload: OrderCreateFromProformaRequest,
    actor: ActorContext = Depends(require_permissions("pricing:submit_spec_approval")),
    db: AsyncSession = Depends(get_db),
) -> SalesOrderResponse:
    proforma = await db.scalar(
        select(ProformaInvoice).where(
            ProformaInvoice.id == payload.proforma_id,
            ProformaInvoice.tenant_id == actor.tenant_id,
        )
    )
    if proforma is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proforma not found.")
    if actor.own_customers_only and proforma.assigned_sales_user_id != actor.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    existing = await db.scalar(
        select(SalesOrder).where(
            SalesOrder.tenant_id == actor.tenant_id,
            SalesOrder.proforma_id == proforma.id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An order has already been created for this proforma.",
        )

    order = await create_order_with_prepress(
        db,
        tenant_id=actor.tenant_id,
        proforma=proforma,
        job_type=payload.job_type,
        tooling_id=payload.tooling_id,
        notes=payload.notes,
    )
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="ORDER_CREATED_PENDING_FINANCE",
        resource_type="sales_order",
        resource_id=order.id,
        after_state={"order_number": order.order_number, "proforma_id": proforma.id},
    )
    await db.commit()
    await db.refresh(order)

    cust = await db.scalar(select(Customer).where(Customer.id == order.customer_id))
    return to_order_response(order, customer_name=cust.company_name if cust else None)


@router.post(
    "/form-order",
    response_model=SalesOrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register Azar Taimaz Paper Order Form with auto-pricing and dual approval requirement",
)
async def submit_azar_taimaz_order_form(
    payload: AzarTaimazOrderFormRequest,
    actor: ActorContext = Depends(require_internal_actor),
    db: AsyncSession = Depends(get_db),
) -> SalesOrderResponse:
    """Submits manual order form, automatically calculates pricing by material/volume/invoice-type,

    and initiates the dual approval gate (Production Manager + CEO).
    """
    order = await create_azar_taimaz_order(
        db,
        tenant_id=actor.tenant_id,
        creator_user_id=actor.user_id,
        payload=payload,
    )
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="ORDER_CREATED_AZAR_TAIMAZ_FORM",
        resource_type="sales_order",
        resource_id=order.id,
        after_state={
            "order_number": order.order_number,
            "product_title": order.product_title,
            "invoice_type": order.invoice_type,
            "total_price_irr": order.total_price_irr,
            "customer_name": payload.customer_name,
        },
    )
    await db.commit()
    await db.refresh(order)

    cust = await db.scalar(select(Customer).where(Customer.id == order.customer_id))
    return to_order_response(order, customer_name=cust.company_name if cust else None)


@router.put(
    "/{order_id}/form-order",
    response_model=SalesOrderResponse,
    summary="Revise a rejected Azar Taimaz Order Form and resubmit to CEO approval",
)
async def revise_azar_taimaz_order_form(
    order_id: uuid.UUID,
    payload: AzarTaimazOrderFormRequest,
    actor: ActorContext = Depends(require_internal_actor),
    db: AsyncSession = Depends(get_db),
) -> SalesOrderResponse:
    order = await db.scalar(
        select(SalesOrder).where(SalesOrder.id == order_id, SalesOrder.tenant_id == actor.tenant_id)
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="سفارش یافت نشد.")

    order = await update_azar_taimaz_order(
        db,
        tenant_id=actor.tenant_id,
        order=order,
        payload=payload,
    )
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="ORDER_REVISED_RESUBMITTED_TO_CEO",
        resource_type="sales_order",
        resource_id=order.id,
        after_state={
            "order_number": order.order_number,
            "total_price_irr": order.total_price_irr,
            "station_status": order.station_status,
        },
    )
    await db.commit()
    await db.refresh(order)

    cust = await db.scalar(select(Customer).where(Customer.id == order.customer_id))
    return to_order_response(order, customer_name=cust.company_name if cust else None)


@router.get("", response_model=list[SalesOrderResponse])
async def list_orders(
    actor: ActorContext = Depends(require_internal_actor),
    db: AsyncSession = Depends(get_db),
) -> list[SalesOrderResponse]:
    stmt = (
        select(SalesOrder, Customer.company_name)
        .join(Customer, Customer.id == SalesOrder.customer_id)
        .where(SalesOrder.tenant_id == actor.tenant_id)
    )
    if actor.own_customers_only and not actor.has_permission("planning:read"):
        stmt = stmt.where(SalesOrder.assigned_sales_user_id == actor.user_id)

    rows = (await db.execute(stmt.order_by(SalesOrder.created_at.desc()))).all()
    return [
        to_order_response(
            order,
            customer_name=cust_name,
            hide_customer_name=actor.hide_customer_identity,
        )
        for order, cust_name in rows
    ]


@router.post(
    "/{order_id}/approve/production",
    response_model=SalesOrderResponse,
    summary="Production Manager Approval Gate: verifies technical feasibility, material, and lead time",
)
async def approve_by_production_manager(
    order_id: uuid.UUID,
    payload: OrderApprovalActionRequest,
    actor: ActorContext = Depends(require_permissions("planning:issue_job_card")),
    db: AsyncSession = Depends(get_db),
) -> SalesOrderResponse:
    order = await db.scalar(
        select(SalesOrder).where(SalesOrder.id == order_id, SalesOrder.tenant_id == actor.tenant_id)
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="سفارش یافت نشد.")

    order.production_approved = True
    order.production_approved_by_id = actor.user_id
    order.production_approved_at = datetime.now(timezone.utc)
    order.production_approval_notes = payload.notes.strip() if payload.notes else None
    if order.ceo_approved:
        order.finance_gate_passed = True
        order.station_status = OrderStationStatus.READY_FOR_PLANNING.value

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="PRODUCTION_MANAGER_APPROVED",
        resource_type="sales_order",
        resource_id=order.id,
        after_state={"production_approved": True, "notes": payload.notes},
    )
    await db.commit()
    await db.refresh(order)

    cust = await db.scalar(select(Customer).where(Customer.id == order.customer_id))
    return to_order_response(order, customer_name=cust.company_name if cust else None)


@router.post(
    "/{order_id}/approve/ceo",
    response_model=SalesOrderResponse,
    summary="CEO Approval Gate: approves pricing, invoice type (official/unofficial), and payment terms",
)
async def approve_by_ceo(
    order_id: uuid.UUID,
    payload: OrderApprovalActionRequest,
    actor: ActorContext = Depends(require_internal_actor),
    db: AsyncSession = Depends(get_db),
) -> SalesOrderResponse:
    if actor.role != "CEO_ADMIN" and "*" not in actor.permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="تایید نهایی سفارش و قیمت فقط در صلاحیت مدیرعامل می‌باشد.",
        )

    order = await db.scalar(
        select(SalesOrder).where(SalesOrder.id == order_id, SalesOrder.tenant_id == actor.tenant_id)
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="سفارش یافت نشد.")

    order.ceo_approved = True
    order.ceo_approved_by_id = actor.user_id
    order.ceo_approved_at = datetime.now(timezone.utc)
    order.ceo_approval_notes = payload.notes.strip() if payload.notes else None
    order.finance_gate_passed = True

    if order.order_form_details:
        details = dict(order.order_form_details)
        details["is_rejected"] = False
        details["needs_revision"] = False
        order.order_form_details = details

    if order.station_status in {
        OrderStationStatus.PENDING_CEO_APPROVAL.value,
        OrderStationStatus.NEEDS_REVISION.value,
        OrderStationStatus.PENDING_FINANCE_GATE.value,
    }:
        order.station_status = OrderStationStatus.IN_PREPRESS.value

    existing_prepress = await db.scalar(
        select(PrepressRecord).where(
            PrepressRecord.order_id == order.id,
            PrepressRecord.tenant_id == actor.tenant_id,
        )
    )
    if existing_prepress is None:
        db.add(
            PrepressRecord(
                tenant_id=actor.tenant_id,
                order_id=order.id,
                tooling_mode=order.job_type,
            )
        )

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="CEO_APPROVED",
        resource_type="sales_order",
        resource_id=order.id,
        after_state={"ceo_approved": True, "notes": payload.notes},
    )
    await db.commit()
    await db.refresh(order)

    cust = await db.scalar(select(Customer).where(Customer.id == order.customer_id))
    return to_order_response(order, customer_name=cust.company_name if cust else None)


@router.post(
    "/{order_id}/reject",
    response_model=SalesOrderResponse,
    summary="CEO / Production Rejection or Cancellation of Order",
)
async def reject_or_cancel_order(
    order_id: uuid.UUID,
    payload: OrderApprovalActionRequest,
    actor: ActorContext = Depends(require_internal_actor),
    db: AsyncSession = Depends(get_db),
) -> SalesOrderResponse:
    if actor.role not in {"CEO_ADMIN", "PRODUCTION_PLANNER"} and "*" not in actor.permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="فقط مدیرعامل یا مدیر تولید مجاز به رد یا لغو سفارش هستند.",
        )

    order = await db.scalar(
        select(SalesOrder).where(SalesOrder.id == order_id, SalesOrder.tenant_id == actor.tenant_id)
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="سفارش یافت نشد.")

    details = dict(order.order_form_details or {})
    details["is_rejected"] = True
    details["needs_revision"] = True
    details["rejected_by_role"] = actor.role.value
    details["rejected_reason"] = payload.notes.strip() if payload.notes else "نیاز به اصلاح سفارش"
    order.order_form_details = details
    order.ceo_approved = False
    order.finance_gate_passed = False
    order.production_approved = False
    order.ceo_approval_notes = details["rejected_reason"]
    order.station_status = OrderStationStatus.NEEDS_REVISION.value

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="ORDER_REJECTED",
        resource_type="sales_order",
        resource_id=order.id,
        after_state={"rejected_reason": details["rejected_reason"]},
    )
    await db.commit()
    await db.refresh(order)
    cust = await db.scalar(select(Customer).where(Customer.id == order.customer_id))
    return to_order_response(order, customer_name=cust.company_name if cust else None)


@router.post(
    "/{order_id}/finance-gate/approve",
    response_model=SalesOrderResponse,
    summary="Financial Control Gate: verify prepayment & credit limit before Pre-press",
)
async def approve_financial_gate(
    order_id: uuid.UUID,
    payload: FinanceGateApproveRequest,
    actor: ActorContext = Depends(require_permissions("finance:approve_prepayment")),
    db: AsyncSession = Depends(get_db),
) -> SalesOrderResponse:
    order = await db.scalar(
        select(SalesOrder).where(
            SalesOrder.id == order_id, SalesOrder.tenant_id == actor.tenant_id
        )
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    customer = await db.scalar(
        select(Customer).where(
            Customer.id == order.customer_id, Customer.tenant_id == actor.tenant_id
        )
    )
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    if customer.credit_blocked:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Customer credit is blocked (bounced check or debt limit breach). CEO unlock required.",
        )

    order.finance_gate_passed = True
    order.finance_approved_by_id = actor.user_id
    order.finance_approved_at = datetime.now(timezone.utc)
    order.prepayment_amount_irr = payload.prepayment_amount_irr
    order.prepayment_reference = payload.prepayment_reference.strip()
    if order.station_status == OrderStationStatus.PENDING_FINANCE_GATE.value:
        order.station_status = OrderStationStatus.IN_PREPRESS.value

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="FINANCE_GATE_APPROVED",
        resource_type="sales_order",
        resource_id=order.id,
        after_state={
            "prepayment_amount_irr": payload.prepayment_amount_irr,
            "prepayment_reference": order.prepayment_reference,
            "station_status": order.station_status,
        },
    )
    await db.commit()
    await db.refresh(order)
    return to_order_response(order, customer_name=customer.company_name)


@router.post(
    "/{order_id}/job-cards",
    response_model=JobCardResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Issue Production Job Card (strictly gated by Finance, Proof Signature & Prepress)",
)
async def issue_job_card(
    order_id: uuid.UUID,
    payload: JobCardCreateRequest,
    actor: ActorContext = Depends(require_permissions("planning:issue_job_card")),
    db: AsyncSession = Depends(get_db),
) -> JobCardResponse:
    order = await db.scalar(
        select(SalesOrder).where(
            SalesOrder.id == order_id, SalesOrder.tenant_id == actor.tenant_id
        )
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    customer = await db.scalar(
        select(Customer).where(
            Customer.id == order.customer_id, Customer.tenant_id == actor.tenant_id
        )
    )
    if customer and customer.credit_blocked:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Job Card locked: customer credit is blocked.",
        )

    blockers: list[str] = []
    if order.order_form_details is not None:
        if not order.production_approved:
            blockers.append("تایید مدیر تولید (بررسی مشخصات فنی و متریال)")
        if not order.ceo_approved:
            blockers.append("تایید مدیرعامل (تایید قیمت و شرایط مالی)")
    else:
        if not order.finance_gate_passed:
            blockers.append("Financial control gate (prepayment approval)")
        if not order.proof_approved:
            blockers.append("Customer digital proof signature")
        if not order.prepress_approved:
            blockers.append("Pre-press technical & tooling readiness approval")
    if blockers:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot issue Job Card; pending gates: {', '.join(blockers)}.",
        )

    existing_jc = await db.scalar(
        select(JobCard).where(
            JobCard.tenant_id == actor.tenant_id, JobCard.order_id == order.id
        )
    )
    if existing_jc is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Job Card already issued for this order."
        )

    proforma = await db.scalar(
        select(ProformaInvoice).where(ProformaInvoice.id == order.proforma_id)
    )
    net_m = proforma.net_linear_meters if proforma else order.target_weight_kg
    gross_m = proforma.gross_linear_meters if proforma else order.target_weight_kg

    existing_jcs = (
        await db.scalars(
            select(JobCard.job_card_number).where(JobCard.tenant_id == actor.tenant_id)
        )
    ).all()
    max_jc_num = 0
    for num_str in existing_jcs:
        try:
            val = int(num_str.split("-")[-1])
            if val > max_jc_num:
                max_jc_num = val
        except (ValueError, IndexError):
            pass
    jc_number = f"JC-{max_jc_num + 1:06d}"

    jc = JobCard(
        tenant_id=actor.tenant_id,
        job_card_number=jc_number,
        order_id=order.id,
        machine_id=payload.machine_id,
        issued_by_user_id=actor.user_id,
        scheduled_start_at=payload.scheduled_start_at,
        planned_net_meters=net_m,
        planned_gross_meters=gross_m,
        status="ISSUED",
        notes=payload.notes,
    )
    db.add(jc)
    order.station_status = OrderStationStatus.SCHEDULED.value
    await db.flush()

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="JOB_CARD_ISSUED",
        resource_type="job_card",
        resource_id=jc.id,
        after_state={"job_card_number": jc.job_card_number, "order_id": order.id},
    )
    await db.commit()
    await db.refresh(jc)

    return JobCardResponse(
        id=jc.id,
        job_card_number=jc.job_card_number,
        order_id=jc.order_id,
        machine_id=jc.machine_id,
        scheduled_start_at=jc.scheduled_start_at,
        planned_net_meters=jc.planned_net_meters,
        planned_gross_meters=jc.planned_gross_meters,
        status=jc.status,
        notes=jc.notes,
        created_at=jc.created_at,
    )


@router.get("/job-cards", response_model=list[JobCardResponse])
async def list_job_cards(
    actor: ActorContext = Depends(require_permissions("planning:read")),
    db: AsyncSession = Depends(get_db),
) -> list[JobCardResponse]:
    rows = (
        await db.scalars(
            select(JobCard)
            .where(JobCard.tenant_id == actor.tenant_id)
            .order_by(JobCard.created_at.desc())
        )
    ).all()
    return [
        JobCardResponse(
            id=r.id,
            job_card_number=r.job_card_number,
            order_id=r.order_id,
            machine_id=r.machine_id,
            scheduled_start_at=r.scheduled_start_at,
            planned_net_meters=r.planned_net_meters,
            planned_gross_meters=r.planned_gross_meters,
            status=r.status,
            notes=r.notes,
            created_at=r.created_at,
        )
        for r in rows
    ]

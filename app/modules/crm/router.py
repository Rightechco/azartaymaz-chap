from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.crm.models import Customer, Lead, SampleRequest
from app.modules.crm.schemas import (
    CustomerCreate,
    CustomerResponse,
    LeadCreate,
    LeadQualifyUpdate,
    LeadResponse,
    LeadStatus,
    ReorderAlertResponse,
    SampleRequestCreate,
    SampleRequestResponse,
    SampleRequestUpdate,
)
from app.modules.crm.service import (
    calculate_lead_score,
    can_qualify_to_opportunity,
    evaluate_reorder_alert,
)
from app.security.audit import record_audit_log
from app.security.dependencies import require_internal_actor, require_permissions
from app.security.rbac import ActorContext

router = APIRouter(prefix="/crm", tags=["CRM, Leads & Re-order Alerts"])


def _to_lead_resp(lead: Lead) -> LeadResponse:
    return LeadResponse(
        id=lead.id,
        company_name=lead.company_name,
        contact_name=lead.contact_name,
        phone=lead.phone,
        email=lead.email,
        source=lead.source,
        industry=lead.industry,
        monthly_consumption_kg=lead.monthly_consumption_kg,
        monthly_print_run=lead.monthly_print_run,
        packaging_machine_type=lead.packaging_machine_type,
        current_competitors=lead.current_competitors,
        qualification_score=lead.qualification_score,
        status=lead.status,
        assigned_sales_user_id=lead.assigned_sales_user_id,
        converted_customer_id=lead.converted_customer_id,
        notes=lead.notes,
        created_at=lead.created_at,
    )


def _to_customer_resp(cust: Customer) -> CustomerResponse:
    return CustomerResponse(
        id=cust.id,
        company_name=cust.company_name,
        contact_name=cust.contact_name,
        phone=cust.phone,
        email=cust.email,
        national_id=cust.national_id,
        economic_code=cust.economic_code,
        industry=cust.industry,
        packaging_machine_type=cust.packaging_machine_type,
        unwind_direction_standard=cust.unwind_direction_standard,
        assigned_sales_user_id=cust.assigned_sales_user_id,
        credit_limit_irr=cust.credit_limit_irr,
        current_debt_irr=cust.current_debt_irr,
        credit_blocked=cust.credit_blocked,
        reorder_cycle_days=cust.reorder_cycle_days,
        reorder_alert_lead_days=cust.reorder_alert_lead_days,
        avg_order_kg=cust.avg_order_kg,
        last_order_at=cust.last_order_at,
        created_at=cust.created_at,
    )


def _to_sample_resp(sr: SampleRequest) -> SampleRequestResponse:
    return SampleRequestResponse(
        id=sr.id,
        lead_id=sr.lead_id,
        customer_id=sr.customer_id,
        assigned_sales_user_id=sr.assigned_sales_user_id,
        requested_items=list(sr.requested_items or []),
        includes_free_test_roll=sr.includes_free_test_roll,
        shipping_status=sr.shipping_status,
        test_result=sr.test_result,
        test_notes=sr.test_notes,
        follow_up_date=sr.follow_up_date,
        created_at=sr.created_at,
    )


@router.post("/leads", response_model=LeadResponse, status_code=status.HTTP_201_CREATED)
async def create_lead(
    payload: LeadCreate,
    actor: ActorContext = Depends(require_permissions("crm:lead:write")),
    db: AsyncSession = Depends(get_db),
) -> LeadResponse:
    assigned_id = (
        actor.user_id if actor.own_customers_only else (payload.assigned_sales_user_id or actor.user_id)
    )
    score = calculate_lead_score(
        monthly_consumption_kg=payload.monthly_consumption_kg,
        monthly_print_run=payload.monthly_print_run,
        packaging_machine_type=payload.packaging_machine_type,
        current_competitors=payload.current_competitors,
    )
    lead = Lead(
        tenant_id=actor.tenant_id,
        company_name=payload.company_name.strip(),
        contact_name=payload.contact_name.strip(),
        phone=payload.phone.strip(),
        email=payload.email,
        source=payload.source.value,
        industry=payload.industry.value,
        monthly_consumption_kg=payload.monthly_consumption_kg,
        monthly_print_run=payload.monthly_print_run,
        packaging_machine_type=payload.packaging_machine_type,
        current_competitors=payload.current_competitors,
        qualification_score=score,
        status=LeadStatus.QUALIFIED.value if score >= 50 else LeadStatus.NEW.value,
        assigned_sales_user_id=assigned_id,
        notes=payload.notes,
    )
    db.add(lead)
    await db.flush()
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="LEAD_CREATED",
        resource_type="lead",
        resource_id=lead.id,
        after_state={"company_name": lead.company_name, "score": score},
    )
    await db.commit()
    await db.refresh(lead)
    return _to_lead_resp(lead)


@router.get("/leads", response_model=list[LeadResponse])
async def list_leads(
    status_filter: str | None = Query(default=None, alias="status"),
    actor: ActorContext = Depends(require_internal_actor),
    db: AsyncSession = Depends(get_db),
) -> list[LeadResponse]:
    if not (actor.has_permission("crm:lead:read_all") or actor.has_permission("crm:lead:read_own")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Lead access denied.")

    stmt = select(Lead).where(Lead.tenant_id == actor.tenant_id)
    if actor.own_customers_only and not actor.has_permission("crm:lead:read_all"):
        stmt = stmt.where(Lead.assigned_sales_user_id == actor.user_id)
    if status_filter:
        stmt = stmt.where(Lead.status == status_filter)
    rows = (await db.scalars(stmt.order_by(Lead.created_at.desc()))).all()
    return [_to_lead_resp(r) for r in rows]


@router.patch("/leads/{lead_id}/qualify", response_model=LeadResponse)
async def qualify_lead(
    lead_id: uuid.UUID,
    payload: LeadQualifyUpdate,
    actor: ActorContext = Depends(require_permissions("crm:lead:write")),
    db: AsyncSession = Depends(get_db),
) -> LeadResponse:
    lead = await db.scalar(
        select(Lead).where(Lead.id == lead_id, Lead.tenant_id == actor.tenant_id)
    )
    if lead is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found.")
    if actor.own_customers_only and lead.assigned_sales_user_id != actor.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot modify a lead assigned to another sales representative.",
        )

    if payload.monthly_consumption_kg is not None:
        lead.monthly_consumption_kg = payload.monthly_consumption_kg
    if payload.monthly_print_run is not None:
        lead.monthly_print_run = payload.monthly_print_run
    if payload.packaging_machine_type is not None:
        lead.packaging_machine_type = payload.packaging_machine_type
    if payload.current_competitors is not None:
        lead.current_competitors = payload.current_competitors
    if payload.notes is not None:
        lead.notes = payload.notes

    lead.qualification_score = calculate_lead_score(
        monthly_consumption_kg=lead.monthly_consumption_kg,
        monthly_print_run=lead.monthly_print_run,
        packaging_machine_type=lead.packaging_machine_type,
        current_competitors=lead.current_competitors,
    )

    if payload.status is not None:
        if payload.status == LeadStatus.OPPORTUNITY and not can_qualify_to_opportunity(lead):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Packaging machine type and monthly volume are required before promoting to OPPORTUNITY.",
            )
        lead.status = payload.status.value
    elif can_qualify_to_opportunity(lead) and lead.status in {
        LeadStatus.NEW.value,
        LeadStatus.QUALIFIED.value,
    }:
        lead.status = LeadStatus.OPPORTUNITY.value

    await db.commit()
    await db.refresh(lead)
    return _to_lead_resp(lead)


@router.post("/leads/{lead_id}/convert", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
async def convert_lead_to_customer(
    lead_id: uuid.UUID,
    actor: ActorContext = Depends(require_permissions("crm:customer:write")),
    db: AsyncSession = Depends(get_db),
) -> CustomerResponse:
    lead = await db.scalar(
        select(Lead).where(Lead.id == lead_id, Lead.tenant_id == actor.tenant_id)
    )
    if lead is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found.")
    if actor.own_customers_only and lead.assigned_sales_user_id != actor.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    if lead.converted_customer_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Lead is already converted."
        )

    customer = Customer(
        tenant_id=actor.tenant_id,
        company_name=lead.company_name,
        contact_name=lead.contact_name,
        phone=lead.phone,
        email=lead.email,
        industry=lead.industry,
        packaging_machine_type=lead.packaging_machine_type,
        assigned_sales_user_id=lead.assigned_sales_user_id or actor.user_id,
        avg_order_kg=lead.monthly_consumption_kg,
    )
    db.add(customer)
    await db.flush()

    lead.converted_customer_id = customer.id
    lead.status = LeadStatus.CONVERTED.value

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="LEAD_CONVERTED_TO_CUSTOMER",
        resource_type="customer",
        resource_id=customer.id,
        after_state={"lead_id": lead.id, "company_name": customer.company_name},
    )
    await db.commit()
    await db.refresh(customer)
    return _to_customer_resp(customer)


@router.post("/customers", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
async def create_customer(
    payload: CustomerCreate,
    actor: ActorContext = Depends(require_permissions("crm:customer:write")),
    db: AsyncSession = Depends(get_db),
) -> CustomerResponse:
    assigned_id = (
        actor.user_id if actor.own_customers_only else (payload.assigned_sales_user_id or actor.user_id)
    )
    customer = Customer(
        tenant_id=actor.tenant_id,
        company_name=payload.company_name.strip(),
        contact_name=payload.contact_name.strip(),
        phone=payload.phone.strip(),
        email=payload.email,
        national_id=payload.national_id,
        economic_code=payload.economic_code,
        industry=payload.industry.value,
        packaging_machine_type=payload.packaging_machine_type,
        unwind_direction_standard=payload.unwind_direction_standard,
        assigned_sales_user_id=assigned_id,
        credit_limit_irr=payload.credit_limit_irr,
        reorder_cycle_days=payload.reorder_cycle_days,
        reorder_alert_lead_days=payload.reorder_alert_lead_days,
        avg_order_kg=payload.avg_order_kg,
        last_order_at=payload.last_order_at,
    )
    db.add(customer)
    await db.flush()
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="CUSTOMER_CREATED",
        resource_type="customer",
        resource_id=customer.id,
        after_state={"company_name": customer.company_name},
    )
    await db.commit()
    await db.refresh(customer)
    return _to_customer_resp(customer)


@router.get("/customers", response_model=list[CustomerResponse])
async def list_customers(
    actor: ActorContext = Depends(require_internal_actor),
    db: AsyncSession = Depends(get_db),
) -> list[CustomerResponse]:
    if not (
        actor.has_permission("crm:customer:read_all")
        or actor.has_permission("crm:customer:read_own")
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Customer access denied.")

    stmt = select(Customer).where(Customer.tenant_id == actor.tenant_id)
    if actor.own_customers_only and not actor.has_permission("crm:customer:read_all"):
        stmt = stmt.where(Customer.assigned_sales_user_id == actor.user_id)
    rows = (await db.scalars(stmt.order_by(Customer.created_at.desc()))).all()
    return [_to_customer_resp(r) for r in rows]


@router.post("/samples", response_model=SampleRequestResponse, status_code=status.HTTP_201_CREATED)
async def create_sample_request(
    payload: SampleRequestCreate,
    actor: ActorContext = Depends(require_permissions("crm:sample:manage")),
    db: AsyncSession = Depends(get_db),
) -> SampleRequestResponse:
    if payload.lead_id is None and payload.customer_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Either lead_id or customer_id must be provided.",
        )
    sr = SampleRequest(
        tenant_id=actor.tenant_id,
        lead_id=payload.lead_id,
        customer_id=payload.customer_id,
        assigned_sales_user_id=actor.user_id,
        requested_items=[item.value for item in payload.requested_items],
        includes_free_test_roll=payload.includes_free_test_roll,
        follow_up_date=payload.follow_up_date,
    )
    db.add(sr)
    await db.commit()
    await db.refresh(sr)
    return _to_sample_resp(sr)


@router.patch("/samples/{sample_id}", response_model=SampleRequestResponse)
async def update_sample_request(
    sample_id: uuid.UUID,
    payload: SampleRequestUpdate,
    actor: ActorContext = Depends(require_permissions("crm:sample:manage")),
    db: AsyncSession = Depends(get_db),
) -> SampleRequestResponse:
    sr = await db.scalar(
        select(SampleRequest).where(
            SampleRequest.id == sample_id, SampleRequest.tenant_id == actor.tenant_id
        )
    )
    if sr is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sample request not found.")
    if actor.own_customers_only and sr.assigned_sales_user_id != actor.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    if payload.shipping_status is not None:
        sr.shipping_status = payload.shipping_status
    if payload.test_result is not None:
        sr.test_result = payload.test_result
    if payload.test_notes is not None:
        sr.test_notes = payload.test_notes
    if payload.follow_up_date is not None:
        sr.follow_up_date = payload.follow_up_date

    await db.commit()
    await db.refresh(sr)
    return _to_sample_resp(sr)


@router.get("/alerts/reorder", response_model=list[ReorderAlertResponse])
async def get_reorder_alerts(
    actor: ActorContext = Depends(require_internal_actor),
    db: AsyncSession = Depends(get_db),
) -> list[ReorderAlertResponse]:
    if not (
        actor.has_permission("crm:customer:read_all")
        or actor.has_permission("crm:customer:read_own")
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    stmt = select(Customer).where(
        Customer.tenant_id == actor.tenant_id,
        Customer.reorder_cycle_days.is_not(None),
        Customer.last_order_at.is_not(None),
    )
    if actor.own_customers_only and not actor.has_permission("crm:customer:read_all"):
        stmt = stmt.where(Customer.assigned_sales_user_id == actor.user_id)

    customers = (await db.scalars(stmt)).all()
    alerts: list[ReorderAlertResponse] = []
    for cust in customers:
        evaluated = evaluate_reorder_alert(cust)
        if evaluated is not None:
            alerts.append(ReorderAlertResponse(**evaluated))  # type: ignore[arg-type]
    return alerts

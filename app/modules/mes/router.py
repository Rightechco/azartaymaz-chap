from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.crm.models import Customer
from app.modules.master_data.models import Machine, MaterialItem
from app.modules.master_data.service import record_tooling_run_meters
from app.modules.mes.models import InkDispenseLog, ProductionStationLog
from app.modules.mes.schemas import (
    CuringReleaseRequest,
    FaiApproveRequest,
    InkDispenseCreateRequest,
    InkDispenseResponse,
    InkReturnRequest,
    JobScheduleUpdateRequest,
    MachineOeeMetric,
    OeeDashboardResponse,
    ScheduledJobItem,
    StationLogResponse,
    StationProgressRequest,
    StationStartRequest,
    StationType,
)
from app.modules.orders.models import JobCard, SalesOrder
from app.modules.orders.schemas import OrderStationStatus
from app.modules.pricing.models import ProformaInvoice
from app.modules.warehouse.models import InventoryRoll
from app.security.audit import record_audit_log
from app.security.dependencies import require_any_permission, require_permissions
from app.security.rbac import ActorContext

router = APIRouter(prefix="/mes", tags=["MES, APS Scheduling, Ink Kitchen, FAI & Curing Lock"])


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _curing_elapsed_hours(log: ProductionStationLog) -> Decimal | None:
    if log.station_type != StationType.CURING_ROOM.value or log.curing_entry_at is None:
        return None
    end_ref = _as_utc(log.curing_released_at) if log.curing_released_at else datetime.now(timezone.utc)
    hours = Decimal(str((end_ref - _as_utc(log.curing_entry_at)).total_seconds() / 3600.0))
    return max(Decimal("0.00"), hours.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _to_station_resp(
    log: ProductionStationLog,
    *,
    jc: JobCard | None = None,
    order: SalesOrder | None = None,
    customer: Customer | None = None,
    machine: Machine | None = None,
    hide_customer_name: bool = False,
) -> StationLogResponse:
    elapsed = _curing_elapsed_hours(log)
    curing_locked = (
        log.station_type == StationType.CURING_ROOM.value and log.curing_released_at is None
    )
    return StationLogResponse(
        id=log.id,
        job_card_id=log.job_card_id,
        job_card_number=jc.job_card_number if jc else None,
        order_number=order.order_number if order else None,
        customer_name=None if hide_customer_name else (customer.company_name if customer else None),
        product_title=order.product_title if order else None,
        product_type=order.product_type if order else None,
        machine_id=log.machine_id,
        machine_name=machine.name if machine else None,
        station_type=log.station_type,
        input_roll_id=log.input_roll_id,
        status=log.status,
        started_at=log.started_at,
        ended_at=log.ended_at,
        fai_approved=log.fai_approved,
        fai_spectro_delta_e=log.fai_spectro_delta_e,
        fai_scotch_tape_passed=log.fai_scotch_tape_passed,
        fai_barcode_readable=log.fai_barcode_readable,
        produced_meters=log.produced_meters,
        scrap_meters=log.scrap_meters,
        scrap_weight_kg=log.scrap_weight_kg,
        downtime_minutes=log.downtime_minutes,
        downtime_reason=log.downtime_reason,
        curing_entry_at=log.curing_entry_at,
        curing_min_hours=log.curing_min_hours,
        curing_temperature_c=log.curing_temperature_c,
        curing_elapsed_hours=elapsed,
        curing_lock_active=curing_locked,
        curing_released_at=log.curing_released_at,
    )


def _to_ink_resp(log: InkDispenseLog) -> InkDispenseResponse:
    return InkDispenseResponse(
        id=log.id,
        job_card_id=log.job_card_id,
        material_id=log.material_id,
        component_type=log.component_type,
        color_or_grade_name=log.color_or_grade_name,
        pantone_code=log.pantone_code,
        issued_weight_kg=log.issued_weight_kg,
        returned_weight_kg=log.returned_weight_kg,
        net_consumed_weight_kg=log.net_consumed_weight_kg,
        returned_at=log.returned_at,
        created_at=log.created_at,
    )


@router.get("/planning/schedule", response_model=list[ScheduledJobItem])
async def list_aps_schedule(
    actor: ActorContext = Depends(
        require_any_permission("planning:read", "mes:operate_station", "qc:inspect", "warehouse:roll_in")
    ),
    db: AsyncSession = Depends(get_db),
) -> list[ScheduledJobItem]:
    """Smart APS board grouping job cards by web width & color count to cut press changeover waste."""
    rows = (
        await db.execute(
            select(JobCard, SalesOrder, Customer, Machine, ProformaInvoice)
            .join(SalesOrder, SalesOrder.id == JobCard.order_id)
            .join(Customer, Customer.id == SalesOrder.customer_id)
            .outerjoin(Machine, Machine.id == JobCard.machine_id)
            .outerjoin(ProformaInvoice, ProformaInvoice.id == SalesOrder.proforma_id)
            .where(JobCard.tenant_id == actor.tenant_id)
        )
    ).all()

    items: list[ScheduledJobItem] = []
    for jc, ord_, cust, mch, pf in rows:
        imp = pf.imposition_json if pf and pf.imposition_json else {}
        spec = pf.spec_json if pf and pf.spec_json else {}
        web_w = int(imp["chosen_roll_width_mm"]) if imp.get("chosen_roll_width_mm") else None
        colors = int(spec["color_count"]) if spec.get("color_count") is not None else None
        batch_key = f"W{web_w or 0}-C{colors or 0}-{ord_.product_type}"
        items.append(
            ScheduledJobItem(
                job_card_id=jc.id,
                job_card_number=jc.job_card_number,
                order_id=ord_.id,
                order_number=ord_.order_number,
                customer_name=None if actor.hide_customer_identity else cust.company_name,
                product_title=ord_.product_title,
                product_type=ord_.product_type,
                station_status=ord_.station_status,
                machine_id=jc.machine_id,
                machine_code=mch.code if mch else None,
                machine_name=mch.name if mch else None,
                scheduled_start_at=jc.scheduled_start_at,
                planned_net_meters=jc.planned_net_meters,
                planned_gross_meters=jc.planned_gross_meters,
                web_width_mm=web_w,
                color_count=colors,
                aps_batch_key=batch_key,
                status=jc.status,
            )
        )

    # Smart Changeover sort: matching web width & color spectrum grouped together
    items.sort(
        key=lambda x: (
            x.machine_code or "ZZZ",
            -(x.web_width_mm or 0),
            x.color_count or 99,
            x.scheduled_start_at.isoformat() if x.scheduled_start_at else "9999",
        )
    )
    return items


@router.patch("/planning/job-cards/{job_card_id}/schedule", response_model=ScheduledJobItem)
async def update_job_schedule(
    job_card_id: uuid.UUID,
    payload: JobScheduleUpdateRequest,
    actor: ActorContext = Depends(require_permissions("planning:issue_job_card")),
    db: AsyncSession = Depends(get_db),
) -> ScheduledJobItem:
    jc = await db.scalar(
        select(JobCard).where(JobCard.id == job_card_id, JobCard.tenant_id == actor.tenant_id)
    )
    if jc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job card not found.")

    machine: Machine | None = None
    if payload.machine_id is not None:
        machine = await db.scalar(
            select(Machine).where(
                Machine.id == payload.machine_id, Machine.tenant_id == actor.tenant_id
            )
        )
        if machine is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Machine not found.")
        jc.machine_id = machine.id

    if payload.scheduled_start_at is not None:
        jc.scheduled_start_at = payload.scheduled_start_at
    if payload.notes is not None:
        jc.notes = payload.notes

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="APS_JOB_SCHEDULE_UPDATED",
        resource_type="job_card",
        resource_id=jc.id,
        after_state={
            "machine_code": machine.code if machine else None,
            "scheduled_start_at": jc.scheduled_start_at.isoformat() if jc.scheduled_start_at else None,
        },
    )
    await db.commit()
    await db.refresh(jc)

    order = await db.scalar(select(SalesOrder).where(SalesOrder.id == jc.order_id))
    cust = await db.scalar(select(Customer).where(Customer.id == order.customer_id)) if order else None
    pf = await db.scalar(select(ProformaInvoice).where(ProformaInvoice.id == order.proforma_id)) if order else None
    imp = pf.imposition_json if pf and pf.imposition_json else {}
    spec = pf.spec_json if pf and pf.spec_json else {}
    web_w = int(imp["chosen_roll_width_mm"]) if imp.get("chosen_roll_width_mm") else None
    colors = int(spec["color_count"]) if spec.get("color_count") is not None else None
    return ScheduledJobItem(
        job_card_id=jc.id,
        job_card_number=jc.job_card_number,
        order_id=order.id if order else jc.order_id,
        order_number=order.order_number if order else "",
        customer_name=cust.company_name if cust else None,
        product_title=order.product_title if order else "",
        product_type=order.product_type if order else "",
        station_status=order.station_status if order else "SCHEDULED",
        machine_id=jc.machine_id,
        machine_code=machine.code if machine else None,
        machine_name=machine.name if machine else None,
        scheduled_start_at=jc.scheduled_start_at,
        planned_net_meters=jc.planned_net_meters,
        planned_gross_meters=jc.planned_gross_meters,
        web_width_mm=web_w,
        color_count=colors,
        aps_batch_key=f"W{web_w or 0}-C{colors or 0}-{order.product_type if order else ''}",
        status=jc.status,
    )


@router.get("/stations/board", response_model=list[StationLogResponse])
async def list_station_logs(
    job_card_id: uuid.UUID | None = Query(default=None),
    actor: ActorContext = Depends(
        require_any_permission("mes:operate_station", "planning:read", "qc:inspect")
    ),
    db: AsyncSession = Depends(get_db),
) -> list[StationLogResponse]:
    stmt = (
        select(ProductionStationLog, JobCard, SalesOrder, Customer, Machine)
        .join(JobCard, JobCard.id == ProductionStationLog.job_card_id)
        .join(SalesOrder, SalesOrder.id == JobCard.order_id)
        .join(Customer, Customer.id == SalesOrder.customer_id)
        .outerjoin(Machine, Machine.id == ProductionStationLog.machine_id)
        .where(ProductionStationLog.tenant_id == actor.tenant_id)
    )
    if job_card_id:
        stmt = stmt.where(ProductionStationLog.job_card_id == job_card_id)
    rows = (await db.execute(stmt.order_by(ProductionStationLog.started_at.desc()))).all()
    return [
        _to_station_resp(
            log,
            jc=jc,
            order=ord_,
            customer=cust,
            machine=mch,
            hide_customer_name=actor.hide_customer_identity,
        )
        for log, jc, ord_, cust, mch in rows
    ]


@router.post("/job-cards/{job_card_id}/stations/start", response_model=StationLogResponse, status_code=status.HTTP_201_CREATED)
async def start_station_operation(
    job_card_id: uuid.UUID,
    payload: StationStartRequest,
    actor: ActorContext = Depends(require_permissions("mes:operate_station")),
    db: AsyncSession = Depends(get_db),
) -> StationLogResponse:
    jc = await db.scalar(
        select(JobCard).where(JobCard.id == job_card_id, JobCard.tenant_id == actor.tenant_id)
    )
    if jc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job card not found.")
    order = await db.scalar(select(SalesOrder).where(SalesOrder.id == jc.order_id))
    customer = (
        await db.scalar(select(Customer).where(Customer.id == order.customer_id)) if order else None
    )

    existing_logs = (
        await db.scalars(
            select(ProductionStationLog).where(
                ProductionStationLog.tenant_id == actor.tenant_id,
                ProductionStationLog.job_card_id == jc.id,
            )
        )
    ).all()

    # Strict Curing Room Lock guard before SLITTING
    if payload.station_type == StationType.SLITTING:
        curing_logs = [l for l in existing_logs if l.station_type == StationType.CURING_ROOM.value]
        lamination_logs = [l for l in existing_logs if l.station_type == StationType.LAMINATION.value]
        if any(l.curing_released_at is None for l in curing_logs):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Slitting locked: Job Card is inside the Curing Room until curing timer completes and QC approves release.",
            )
        if lamination_logs and not any(l.curing_released_at is not None for l in curing_logs):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Slitting locked: Laminated roll must complete Curing Room and QC release first.",
            )

    machine_id = payload.machine_id or jc.machine_id
    machine: Machine | None = None
    if machine_id:
        machine = await db.scalar(
            select(Machine).where(Machine.id == machine_id, Machine.tenant_id == actor.tenant_id)
        )

    if payload.input_roll_id:
        roll = await db.scalar(
            select(InventoryRoll).where(
                InventoryRoll.id == payload.input_roll_id,
                InventoryRoll.tenant_id == actor.tenant_id,
            )
        )
        if roll is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Input roll not found.")
        roll.allocated_job_card_id = jc.id
        roll.status = "IN_PRODUCTION"

    now = datetime.now(timezone.utc)
    if payload.station_type == StationType.CURING_ROOM:
        init_status = "CURING_LOCKED"
        curing_entry = now
        fai_ok = True
    elif payload.station_type in {StationType.PRINTING, StationType.DIE_CUTTING}:
        init_status = "SETUP"
        curing_entry = None
        fai_ok = False
    else:
        init_status = "RUNNING"
        curing_entry = None
        fai_ok = True

    log = ProductionStationLog(
        tenant_id=actor.tenant_id,
        job_card_id=jc.id,
        machine_id=machine.id if machine else None,
        operator_user_id=actor.user_id,
        station_type=payload.station_type.value,
        input_roll_id=payload.input_roll_id,
        status=init_status,
        started_at=now,
        fai_approved=fai_ok,
        curing_entry_at=curing_entry,
        curing_min_hours=payload.curing_min_hours,
        curing_temperature_c=(
            payload.curing_temperature_c if payload.station_type == StationType.CURING_ROOM else None
        ),
    )
    db.add(log)
    jc.status = "IN_PROGRESS"

    if order:
        if payload.station_type == StationType.PRINTING:
            order.station_status = OrderStationStatus.PRINTING.value
        elif payload.station_type in {StationType.LAMINATION, StationType.CURING_ROOM}:
            order.station_status = OrderStationStatus.CURING_ROOM.value
        elif payload.station_type in {StationType.SLITTING, StationType.DIE_CUTTING}:
            order.station_status = OrderStationStatus.SLITTING.value

    await db.flush()
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="MES_STATION_STARTED",
        resource_type="production_station_log",
        resource_id=log.id,
        after_state={
            "job_card": jc.job_card_number,
            "station_type": log.station_type,
            "status": log.status,
        },
    )
    await db.commit()
    await db.refresh(log)
    return _to_station_resp(
        log,
        jc=jc,
        order=order,
        customer=customer,
        machine=machine,
        hide_customer_name=actor.hide_customer_identity,
    )


@router.post("/stations/{log_id}/fai/approve", response_model=StationLogResponse)
async def approve_first_article_inspection(
    log_id: uuid.UUID,
    payload: FaiApproveRequest,
    actor: ActorContext = Depends(require_permissions("qc:approve_fai")),
    db: AsyncSession = Depends(get_db),
) -> StationLogResponse:
    """QC Gate (FAI): unlocks full print/die-cut run after spectrophotometer & Scotch tape tests."""
    log = await db.scalar(
        select(ProductionStationLog).where(
            ProductionStationLog.id == log_id, ProductionStationLog.tenant_id == actor.tenant_id
        )
    )
    if log is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Station log not found.")

    log.fai_approved = payload.approved
    log.fai_inspector_id = actor.user_id
    log.fai_approved_at = datetime.now(timezone.utc)
    log.fai_spectro_delta_e = payload.spectro_delta_e
    log.fai_scotch_tape_passed = payload.scotch_tape_passed
    log.fai_barcode_readable = payload.barcode_readable
    log.fai_notes = payload.notes
    if payload.approved:
        log.status = "FAI_APPROVED"

    jc = await db.scalar(select(JobCard).where(JobCard.id == log.job_card_id))
    order = await db.scalar(select(SalesOrder).where(SalesOrder.id == jc.order_id)) if jc else None
    cust = await db.scalar(select(Customer).where(Customer.id == order.customer_id)) if order else None
    mch = await db.scalar(select(Machine).where(Machine.id == log.machine_id)) if log.machine_id else None

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="QC_FAI_APPROVED" if payload.approved else "QC_FAI_REJECTED",
        resource_type="production_station_log",
        resource_id=log.id,
        after_state={
            "delta_e": payload.spectro_delta_e,
            "scotch_tape_passed": payload.scotch_tape_passed,
        },
    )
    await db.commit()
    await db.refresh(log)
    return _to_station_resp(log, jc=jc, order=order, customer=cust, machine=mch)


@router.post("/stations/{log_id}/progress", response_model=StationLogResponse)
async def log_station_progress(
    log_id: uuid.UUID,
    payload: StationProgressRequest,
    actor: ActorContext = Depends(require_permissions("mes:operate_station")),
    db: AsyncSession = Depends(get_db),
) -> StationLogResponse:
    log = await db.scalar(
        select(ProductionStationLog).where(
            ProductionStationLog.id == log_id, ProductionStationLog.tenant_id == actor.tenant_id
        )
    )
    if log is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Station log not found.")

    if (
        log.station_type in {StationType.PRINTING.value, StationType.DIE_CUTTING.value}
        and not log.fai_approved
        and (payload.produced_meters > 0 or payload.complete_station)
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Production run locked: QC First Article Inspection (FAI) authorization is required first.",
        )

    if log.station_type == StationType.CURING_ROOM.value and payload.complete_station:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Curing Room batches must be released by QC Inspector via Curing Release endpoint.",
        )

    log.produced_meters = Decimal(log.produced_meters) + Decimal(payload.produced_meters)
    log.scrap_meters = Decimal(log.scrap_meters) + Decimal(payload.scrap_meters)
    log.scrap_weight_kg = Decimal(log.scrap_weight_kg) + Decimal(payload.scrap_weight_kg)
    log.downtime_minutes = int(log.downtime_minutes) + int(payload.downtime_minutes)
    if payload.downtime_reason:
        log.downtime_reason = payload.downtime_reason.value
    if payload.downtime_notes:
        log.downtime_notes = payload.downtime_notes

    if payload.complete_station:
        log.status = "COMPLETED"
        log.ended_at = datetime.now(timezone.utc)
    elif log.status in {"SETUP", "FAI_APPROVED"} and payload.produced_meters > 0:
        log.status = "RUNNING"

    jc = await db.scalar(select(JobCard).where(JobCard.id == log.job_card_id))
    order = await db.scalar(select(SalesOrder).where(SalesOrder.id == jc.order_id)) if jc else None
    cust = await db.scalar(select(Customer).where(Customer.id == order.customer_id)) if order else None
    mch = await db.scalar(select(Machine).where(Machine.id == log.machine_id)) if log.machine_id else None

    if log.station_type == StationType.PRINTING.value and order and order.tooling_id:
        run_delta = Decimal(payload.produced_meters) + Decimal(payload.scrap_meters)
        await record_tooling_run_meters(
            db,
            tenant_id=actor.tenant_id,
            tooling_id=order.tooling_id,
            meters_printed=run_delta,
        )

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="MES_STATION_PROGRESS_LOGGED",
        resource_type="production_station_log",
        resource_id=log.id,
        after_state={
            "produced_meters": log.produced_meters,
            "scrap_meters": log.scrap_meters,
            "downtime_minutes": log.downtime_minutes,
            "status": log.status,
        },
    )
    await db.commit()
    await db.refresh(log)
    return _to_station_resp(
        log,
        jc=jc,
        order=order,
        customer=cust,
        machine=mch,
        hide_customer_name=actor.hide_customer_identity,
    )


@router.post("/stations/{log_id}/curing/release", response_model=StationLogResponse)
async def release_curing_room_lock(
    log_id: uuid.UUID,
    payload: CuringReleaseRequest,
    actor: ActorContext = Depends(require_permissions("qc:approve_curing")),
    db: AsyncSession = Depends(get_db),
) -> StationLogResponse:
    """QC Curing Gate: unlocks Slitting only after adhesive reaches standard cure duration."""
    log = await db.scalar(
        select(ProductionStationLog).where(
            ProductionStationLog.id == log_id, ProductionStationLog.tenant_id == actor.tenant_id
        )
    )
    if log is None or log.station_type != StationType.CURING_ROOM.value:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curing Room log not found.")
    if log.curing_released_at is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Curing batch already released.")

    elapsed = _curing_elapsed_hours(log) or Decimal("0.00")
    if elapsed < Decimal(log.curing_min_hours):
        remaining = (Decimal(log.curing_min_hours) - elapsed).quantize(Decimal("0.01"))
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Curing Room time-lock active: elapsed {elapsed}h of required "
                f"{log.curing_min_hours}h ({remaining}h remaining before QC release)."
            ),
        )

    now = datetime.now(timezone.utc)
    log.curing_released_by_qc_id = actor.user_id
    log.curing_released_at = now
    log.ended_at = now
    log.status = "COMPLETED"
    if payload.notes:
        log.fai_notes = payload.notes

    jc = await db.scalar(select(JobCard).where(JobCard.id == log.job_card_id))
    order = await db.scalar(select(SalesOrder).where(SalesOrder.id == jc.order_id)) if jc else None
    cust = await db.scalar(select(Customer).where(Customer.id == order.customer_id)) if order else None
    mch = await db.scalar(select(Machine).where(Machine.id == log.machine_id)) if log.machine_id else None
    if order:
        order.station_status = OrderStationStatus.SLITTING.value

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="QC_CURING_ROOM_RELEASED",
        resource_type="production_station_log",
        resource_id=log.id,
        after_state={"elapsed_hours": elapsed},
    )
    await db.commit()
    await db.refresh(log)
    return _to_station_resp(log, jc=jc, order=order, customer=cust, machine=mch)


@router.post("/job-cards/{job_card_id}/ink-dispense", response_model=InkDispenseResponse, status_code=status.HTTP_201_CREATED)
async def issue_ink_kitchen_batch(
    job_card_id: uuid.UUID,
    payload: InkDispenseCreateRequest,
    actor: ActorContext = Depends(require_any_permission("mes:operate_station", "warehouse:roll_in")),
    db: AsyncSession = Depends(get_db),
) -> InkDispenseResponse:
    jc = await db.scalar(
        select(JobCard).where(JobCard.id == job_card_id, JobCard.tenant_id == actor.tenant_id)
    )
    if jc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job card not found.")

    if payload.material_id is not None:
        mat = await db.scalar(
            select(MaterialItem).where(
                MaterialItem.id == payload.material_id, MaterialItem.tenant_id == actor.tenant_id
            )
        )
        if mat is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Material item not found.")

    entry = InkDispenseLog(
        tenant_id=actor.tenant_id,
        job_card_id=jc.id,
        material_id=payload.material_id,
        operator_user_id=actor.user_id,
        component_type=payload.component_type,
        color_or_grade_name=payload.color_or_grade_name.strip(),
        pantone_code=payload.pantone_code,
        issued_weight_kg=payload.issued_weight_kg,
        notes=payload.notes,
    )
    db.add(entry)
    await db.flush()
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="INK_KITCHEN_DISPENSED",
        resource_type="ink_dispense_log",
        resource_id=entry.id,
        after_state={
            "component": entry.component_type,
            "color": entry.color_or_grade_name,
            "issued_weight_kg": entry.issued_weight_kg,
        },
    )
    await db.commit()
    await db.refresh(entry)
    return _to_ink_resp(entry)


@router.post("/ink-dispense/{dispense_id}/return", response_model=InkDispenseResponse)
async def return_leftover_ink(
    dispense_id: uuid.UUID,
    payload: InkReturnRequest,
    actor: ActorContext = Depends(require_any_permission("mes:operate_station", "warehouse:roll_in")),
    db: AsyncSession = Depends(get_db),
) -> InkDispenseResponse:
    entry = await db.scalar(
        select(InkDispenseLog).where(
            InkDispenseLog.id == dispense_id, InkDispenseLog.tenant_id == actor.tenant_id
        )
    )
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ink dispense log not found.")
    if Decimal(payload.returned_weight_kg) > Decimal(entry.issued_weight_kg):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Returned weight cannot exceed issued weight.",
        )

    entry.returned_weight_kg = payload.returned_weight_kg
    entry.net_consumed_weight_kg = (
        Decimal(entry.issued_weight_kg) - Decimal(payload.returned_weight_kg)
    ).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    entry.returned_at = datetime.now(timezone.utc)

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="INK_KITCHEN_RETURNED",
        resource_type="ink_dispense_log",
        resource_id=entry.id,
        after_state={"net_consumed_weight_kg": entry.net_consumed_weight_kg},
    )
    await db.commit()
    await db.refresh(entry)
    return _to_ink_resp(entry)


@router.get("/job-cards/{job_card_id}/ink-dispense", response_model=list[InkDispenseResponse])
async def list_ink_dispense_logs(
    job_card_id: uuid.UUID,
    actor: ActorContext = Depends(
        require_any_permission("mes:operate_station", "planning:read", "qc:inspect", "warehouse:roll_in")
    ),
    db: AsyncSession = Depends(get_db),
) -> list[InkDispenseResponse]:
    rows = (
        await db.scalars(
            select(InkDispenseLog)
            .where(
                InkDispenseLog.tenant_id == actor.tenant_id,
                InkDispenseLog.job_card_id == job_card_id,
            )
            .order_by(InkDispenseLog.created_at.desc())
        )
    ).all()
    return [_to_ink_resp(r) for r in rows]


@router.get("/oee", response_model=OeeDashboardResponse)
async def get_factory_oee_dashboard(
    actor: ActorContext = Depends(
        require_any_permission("planning:read", "qc:inspect", "mes:operate_station")
    ),
    db: AsyncSession = Depends(get_db),
) -> OeeDashboardResponse:
    """Calculates Availability, Quality, Scrap Rate, Downtime Breakdown, and OEE."""
    rows = (
        await db.execute(
            select(ProductionStationLog, Machine)
            .outerjoin(Machine, Machine.id == ProductionStationLog.machine_id)
            .where(ProductionStationLog.tenant_id == actor.tenant_id)
        )
    ).all()

    ink_logs = (
        await db.scalars(select(InkDispenseLog).where(InkDispenseLog.tenant_id == actor.tenant_id))
    ).all()
    total_ink_kg = sum(
        (
            Decimal(l.net_consumed_weight_kg)
            if l.net_consumed_weight_kg is not None
            else Decimal(l.issued_weight_kg)
        )
        for l in ink_logs
    )

    downtime_reasons: dict[str, int] = defaultdict(int)
    per_machine: dict[uuid.UUID | None, dict] = {}
    now = datetime.now(timezone.utc)

    for log, mch in rows:
        if log.downtime_minutes > 0:
            reason = log.downtime_reason or "OTHER"
            downtime_reasons[reason] += int(log.downtime_minutes)

        key = log.machine_id
        if key not in per_machine:
            per_machine[key] = {
                "label": f"{mch.code} - {mch.name}" if mch else "ایستگاه عمومی",
                "prod_m": Decimal("0"),
                "scrap_m": Decimal("0"),
                "scrap_kg": Decimal("0"),
                "dt_min": 0,
                "shift_min": 0,
            }
        bucket = per_machine[key]
        bucket["prod_m"] += Decimal(log.produced_meters)
        bucket["scrap_m"] += Decimal(log.scrap_meters)
        bucket["scrap_kg"] += Decimal(log.scrap_weight_kg)
        bucket["dt_min"] += int(log.downtime_minutes)
        end_t = _as_utc(log.ended_at) if log.ended_at else now
        elapsed_min = max(60, int((end_t - _as_utc(log.started_at)).total_seconds() / 60))
        bucket["shift_min"] += max(elapsed_min, int(log.downtime_minutes) + 60)

    machine_metrics: list[MachineOeeMetric] = []
    tot_prod = Decimal("0")
    tot_scrap_m = Decimal("0")
    tot_scrap_kg = Decimal("0")
    tot_dt = 0
    tot_shift = 0

    for mid, b in per_machine.items():
        tot_prod += b["prod_m"]
        tot_scrap_m += b["scrap_m"]
        tot_scrap_kg += b["scrap_kg"]
        tot_dt += b["dt_min"]
        tot_shift += b["shift_min"]

        avail = (
            Decimal(max(0, b["shift_min"] - b["dt_min"])) / Decimal(b["shift_min"]) * Decimal("100")
            if b["shift_min"] > 0
            else Decimal("100")
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_out = b["prod_m"] + b["scrap_m"]
        qual = (
            (b["prod_m"] / total_out * Decimal("100")) if total_out > 0 else Decimal("100")
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        oee = (avail * qual / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        machine_metrics.append(
            MachineOeeMetric(
                machine_id=mid,
                machine_label=b["label"],
                total_produced_meters=b["prod_m"].quantize(Decimal("0.01")),
                total_scrap_meters=b["scrap_m"].quantize(Decimal("0.01")),
                total_scrap_weight_kg=b["scrap_kg"].quantize(Decimal("0.001")),
                total_downtime_minutes=b["dt_min"],
                availability_pct=avail,
                quality_pct=qual,
                oee_pct=oee,
            )
        )

    ov_avail = (
        Decimal(max(0, tot_shift - tot_dt)) / Decimal(tot_shift) * Decimal("100")
        if tot_shift > 0
        else Decimal("100.00")
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    tot_all_m = tot_prod + tot_scrap_m
    ov_qual = (
        (tot_prod / tot_all_m * Decimal("100")) if tot_all_m > 0 else Decimal("100.00")
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    ov_scrap = (
        (tot_scrap_m / tot_all_m * Decimal("100")) if tot_all_m > 0 else Decimal("0.00")
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    ov_oee = (ov_avail * ov_qual / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return OeeDashboardResponse(
        overall_availability_pct=ov_avail,
        overall_quality_pct=ov_qual,
        overall_oee_pct=ov_oee,
        total_produced_meters=tot_prod.quantize(Decimal("0.01")),
        total_scrap_meters=tot_scrap_m.quantize(Decimal("0.01")),
        total_scrap_weight_kg=tot_scrap_kg.quantize(Decimal("0.001")),
        scrap_rate_pct=ov_scrap,
        total_downtime_minutes=tot_dt,
        total_ink_consumed_kg=Decimal(total_ink_kg).quantize(Decimal("0.001")),
        downtime_by_reason=dict(downtime_reasons),
        by_machine=machine_metrics,
    )

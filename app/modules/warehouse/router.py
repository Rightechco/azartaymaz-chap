from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.crm.models import Customer
from app.modules.master_data.models import MaterialItem
from app.modules.master_data.service import record_tooling_run_meters
from app.modules.orders.models import JobCard, SalesOrder
from app.modules.orders.schemas import OrderStationStatus
from app.modules.pricing.models import ProformaInvoice
from app.modules.warehouse.models import DispatchNote, FinishedRollPackage, InventoryRoll
from app.modules.warehouse.schemas import (
    DispatchCreateRequest,
    DispatchExecuteRequest,
    DispatchNoteResponse,
    FinishedRollCoaRequest,
    FinishedRollCreateRequest,
    FinishedRollResponse,
    InventoryRollResponse,
    RollCreateRequest,
    RollIssueToJobRequest,
    RollSplitRemnantRequest,
    RollSplitResponse,
)
from app.security.audit import record_audit_log
from app.security.dependencies import require_any_permission, require_permissions
from app.security.rbac import ActorContext

router = APIRouter(prefix="/warehouse", tags=["Warehouse MRP, Remnant Rolls, Digital Scale & Dispatch"])


def _is_corona_expired(expiry: date | None) -> bool:
    return expiry is not None and expiry < date.today()


def _to_roll_response(roll: InventoryRoll, mat: MaterialItem | None) -> InventoryRollResponse:
    return InventoryRollResponse(
        id=roll.id,
        roll_barcode=roll.roll_barcode,
        material_id=roll.material_id,
        material_code=mat.code if mat else None,
        material_name=mat.name if mat else None,
        material_grade=mat.grade if mat else None,
        parent_roll_id=roll.parent_roll_id,
        roll_kind=roll.roll_kind,
        is_remnant=roll.roll_kind == "REMNANT",
        width_mm=roll.width_mm,
        thickness_um=roll.thickness_um,
        initial_length_m=roll.initial_length_m,
        remaining_length_m=roll.remaining_length_m,
        initial_net_weight_kg=roll.initial_net_weight_kg,
        remaining_weight_kg=roll.remaining_weight_kg,
        supplier_batch_no=roll.supplier_batch_no,
        corona_expiry_date=roll.corona_expiry_date,
        corona_expired=_is_corona_expired(roll.corona_expiry_date),
        allocated_job_card_id=roll.allocated_job_card_id,
        status=roll.status,
        warehouse_location=roll.warehouse_location,
        created_at=roll.created_at,
    )


def _to_finished_response(
    pkg: FinishedRollPackage,
    *,
    order: SalesOrder | None,
    customer: Customer | None,
    hide_customer_name: bool,
) -> FinishedRollResponse:
    return FinishedRollResponse(
        id=pkg.id,
        slit_roll_barcode=pkg.slit_roll_barcode,
        job_card_id=pkg.job_card_id,
        order_id=pkg.order_id,
        order_number=order.order_number if order else None,
        customer_name=None if hide_customer_name else (customer.company_name if customer else None),
        slit_width_mm=pkg.slit_width_mm,
        roll_length_m=pkg.roll_length_m,
        estimated_label_count=pkg.estimated_label_count,
        unwind_direction=pkg.unwind_direction,
        customer_expected_unwind=customer.unwind_direction_standard if customer else None,
        unwind_direction_verified=pkg.unwind_direction_verified,
        stroboscope_inspected=pkg.stroboscope_inspected,
        splice_count=pkg.splice_count,
        gross_weight_kg=pkg.gross_weight_kg,
        core_weight_kg=pkg.core_weight_kg,
        net_weight_kg=pkg.net_weight_kg,
        qc_status=pkg.qc_status,
        coa_certificate_no=pkg.coa_certificate_no,
        coa_issued_at=pkg.coa_issued_at,
        coa_notes=pkg.coa_notes,
        created_at=pkg.created_at,
    )


def _to_dispatch_response(
    note: DispatchNote,
    *,
    order: SalesOrder | None,
    customer: Customer | None,
    hide_customer_name: bool,
) -> DispatchNoteResponse:
    return DispatchNoteResponse(
        id=note.id,
        dispatch_number=note.dispatch_number,
        order_id=note.order_id,
        order_number=order.order_number if order else None,
        customer_name=None if hide_customer_name else (customer.company_name if customer else None),
        total_net_weight_kg=note.total_net_weight_kg,
        total_gross_weight_kg=note.total_gross_weight_kg,
        roll_count=note.roll_count,
        tolerance_variance_pct=note.tolerance_variance_pct,
        within_10_pct_tolerance=abs(Decimal(note.tolerance_variance_pct)) <= Decimal("10.00"),
        finance_release_approved=note.finance_release_approved,
        finance_released_at=note.finance_released_at,
        dispatched_at=note.dispatched_at,
        vehicle_plate=note.vehicle_plate,
        driver_name=note.driver_name,
        waybill_number=note.waybill_number,
        status=note.status,
        created_at=note.created_at,
    )


@router.post("/rolls", response_model=InventoryRollResponse, status_code=status.HTTP_201_CREATED)
async def register_jumbo_roll(
    payload: RollCreateRequest,
    actor: ActorContext = Depends(require_any_permission("warehouse:roll_in", "master_data:write")),
    db: AsyncSession = Depends(get_db),
) -> InventoryRollResponse:
    mat = await db.scalar(
        select(MaterialItem).where(
            MaterialItem.id == payload.material_id, MaterialItem.tenant_id == actor.tenant_id
        )
    )
    if mat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Material item not found.")

    count = await db.scalar(
        select(func.count(InventoryRoll.id)).where(
            InventoryRoll.tenant_id == actor.tenant_id, InventoryRoll.roll_kind == "JUMBO"
        )
    )
    barcode = f"JMB-{int(count or 0) + 1:06d}"
    thickness = payload.thickness_um if payload.thickness_um is not None else mat.thickness_um
    initial_status = "EXPIRED_CORONA" if _is_corona_expired(payload.corona_expiry_date) else "IN_STOCK"

    roll = InventoryRoll(
        tenant_id=actor.tenant_id,
        roll_barcode=barcode,
        material_id=mat.id,
        roll_kind="JUMBO",
        width_mm=payload.width_mm,
        thickness_um=thickness,
        initial_length_m=payload.length_m,
        remaining_length_m=payload.length_m,
        initial_net_weight_kg=payload.net_weight_kg,
        remaining_weight_kg=payload.net_weight_kg,
        supplier_batch_no=payload.supplier_batch_no.strip(),
        corona_expiry_date=payload.corona_expiry_date,
        status=initial_status,
        warehouse_location=payload.warehouse_location,
        notes=payload.notes,
    )
    db.add(roll)
    await db.flush()
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="JUMBO_ROLL_RECEIVED",
        resource_type="inventory_roll",
        resource_id=roll.id,
        after_state={"roll_barcode": barcode, "width_mm": roll.width_mm, "batch": roll.supplier_batch_no},
    )
    await db.commit()
    await db.refresh(roll)
    return _to_roll_response(roll, mat)


@router.get("/rolls", response_model=list[InventoryRollResponse])
async def list_inventory_rolls(
    status_filter: str | None = Query(default=None),
    min_width_mm: int | None = Query(default=None, ge=1),
    actor: ActorContext = Depends(
        require_any_permission(
            "warehouse:roll_in", "planning:read", "mes:operate_station", "master_data:read"
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> list[InventoryRollResponse]:
    stmt = (
        select(InventoryRoll, MaterialItem)
        .join(MaterialItem, MaterialItem.id == InventoryRoll.material_id)
        .where(InventoryRoll.tenant_id == actor.tenant_id)
    )
    if status_filter:
        stmt = stmt.where(InventoryRoll.status == status_filter)
    if min_width_mm is not None:
        stmt = stmt.where(InventoryRoll.width_mm >= min_width_mm)
    rows = (await db.execute(stmt.order_by(InventoryRoll.created_at.desc()))).all()
    return [_to_roll_response(r, m) for r, m in rows]


@router.get("/rolls/suggest-for-job/{job_card_id}", response_model=list[InventoryRollResponse])
async def suggest_rolls_for_job_card(
    job_card_id: uuid.UUID,
    required_width_mm: int | None = Query(default=None, ge=50),
    actor: ActorContext = Depends(
        require_any_permission("planning:read", "warehouse:roll_in", "mes:operate_station")
    ),
    db: AsyncSession = Depends(get_db),
) -> list[InventoryRollResponse]:
    """Remnant-first smart warehouse recommendation prioritizing partially used valid rolls."""
    jc = await db.scalar(
        select(JobCard).where(JobCard.id == job_card_id, JobCard.tenant_id == actor.tenant_id)
    )
    if jc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job card not found.")

    min_w = required_width_mm
    if min_w is None:
        order = await db.scalar(select(SalesOrder).where(SalesOrder.id == jc.order_id))
        if order:
            pf = await db.scalar(select(ProformaInvoice).where(ProformaInvoice.id == order.proforma_id))
            if pf and pf.imposition_json:
                min_w = int(pf.imposition_json.get("chosen_roll_width_mm", 600))
    min_w = min_w or 600

    rows = (
        await db.execute(
            select(InventoryRoll, MaterialItem)
            .join(MaterialItem, MaterialItem.id == InventoryRoll.material_id)
            .where(
                InventoryRoll.tenant_id == actor.tenant_id,
                InventoryRoll.status.in_(["REMNANT", "IN_STOCK"]),
                InventoryRoll.width_mm >= min_w,
                InventoryRoll.remaining_length_m > 0,
            )
        )
    ).all()

    valid = [(r, m) for r, m in rows if not _is_corona_expired(r.corona_expiry_date)]
    # Sort Remnant first (0 before 1), then narrowest fit, then shortest remaining length
    valid.sort(
        key=lambda pair: (
            0 if pair[0].roll_kind == "REMNANT" else 1,
            pair[0].width_mm,
            Decimal(pair[0].remaining_length_m),
        )
    )
    return [_to_roll_response(r, m) for r, m in valid]


@router.post("/rolls/{roll_id}/issue-to-job", response_model=InventoryRollResponse)
async def issue_roll_to_job(
    roll_id: uuid.UUID,
    payload: RollIssueToJobRequest,
    actor: ActorContext = Depends(
        require_any_permission("warehouse:roll_in", "planning:issue_job_card")
    ),
    db: AsyncSession = Depends(get_db),
) -> InventoryRollResponse:
    roll = await db.scalar(
        select(InventoryRoll).where(
            InventoryRoll.id == roll_id, InventoryRoll.tenant_id == actor.tenant_id
        )
    )
    if roll is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roll not found.")
    if roll.status not in {"IN_STOCK", "REMNANT"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Roll {roll.roll_barcode} is not available for issue (status={roll.status}).",
        )
    if _is_corona_expired(roll.corona_expiry_date) and not payload.allow_expired_corona_override:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Corona treatment expired on {roll.corona_expiry_date}; cannot issue without QC/warehouse override.",
        )

    jc = await db.scalar(
        select(JobCard).where(
            JobCard.id == payload.job_card_id, JobCard.tenant_id == actor.tenant_id
        )
    )
    if jc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job card not found.")

    roll.allocated_job_card_id = jc.id
    roll.status = "ALLOCATED"
    mat = await db.scalar(select(MaterialItem).where(MaterialItem.id == roll.material_id))

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="ROLL_ISSUED_TO_JOB",
        resource_type="inventory_roll",
        resource_id=roll.id,
        after_state={"roll_barcode": roll.roll_barcode, "job_card": jc.job_card_number},
    )
    await db.commit()
    await db.refresh(roll)
    return _to_roll_response(roll, mat)


@router.post("/rolls/{roll_id}/split-remnant", response_model=RollSplitResponse)
async def consume_and_split_remnant_roll(
    roll_id: uuid.UUID,
    payload: RollSplitRemnantRequest,
    actor: ActorContext = Depends(
        require_any_permission("mes:operate_station", "warehouse:roll_in")
    ),
    db: AsyncSession = Depends(get_db),
) -> RollSplitResponse:
    roll = await db.scalar(
        select(InventoryRoll).where(
            InventoryRoll.id == roll_id, InventoryRoll.tenant_id == actor.tenant_id
        )
    )
    if roll is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roll not found.")
    if roll.status == "CONSUMED":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Roll already consumed.")

    avail_m = Decimal(roll.remaining_length_m)
    consumed_m = Decimal(payload.consumed_meters)
    if consumed_m > avail_m:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Consumed meters ({consumed_m}) exceeds available roll length ({avail_m}).",
        )

    avail_kg = Decimal(roll.remaining_weight_kg)
    if payload.consumed_weight_kg is not None:
        consumed_kg = Decimal(payload.consumed_weight_kg)
    else:
        ratio = consumed_m / avail_m if avail_m > 0 else Decimal("1")
        consumed_kg = (avail_kg * ratio).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    if consumed_kg > avail_kg:
        consumed_kg = avail_kg

    rem_m = (avail_m - consumed_m).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    rem_kg = max(Decimal("0.000"), (avail_kg - consumed_kg).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))

    mat = await db.scalar(select(MaterialItem).where(MaterialItem.id == roll.material_id))

    # Update tooling lifecycle meters if roll is tied to a job card with tooling
    tooling_updated_code: str | None = None
    tooling_alert = False
    if roll.allocated_job_card_id:
        jc = await db.scalar(select(JobCard).where(JobCard.id == roll.allocated_job_card_id))
        if jc:
            order = await db.scalar(select(SalesOrder).where(SalesOrder.id == jc.order_id))
            if order and order.tooling_id:
                tool = await record_tooling_run_meters(
                    db,
                    tenant_id=actor.tenant_id,
                    tooling_id=order.tooling_id,
                    meters_printed=consumed_m,
                )
                if tool:
                    tooling_updated_code = tool.code
                    tooling_alert = tool.health_status != "ACTIVE"

    remnant_roll: InventoryRoll | None = None
    if rem_m >= Decimal("5.00") and rem_kg > Decimal("0.100"):
        rem_count = await db.scalar(
            select(func.count(InventoryRoll.id)).where(
                InventoryRoll.tenant_id == actor.tenant_id, InventoryRoll.roll_kind == "REMNANT"
            )
        )
        rem_barcode = f"REM-{int(rem_count or 0) + 1:06d}"
        remnant_roll = InventoryRoll(
            tenant_id=actor.tenant_id,
            roll_barcode=rem_barcode,
            material_id=roll.material_id,
            parent_roll_id=roll.id,
            roll_kind="REMNANT",
            width_mm=roll.width_mm,
            thickness_um=roll.thickness_um,
            initial_length_m=rem_m,
            remaining_length_m=rem_m,
            initial_net_weight_kg=rem_kg,
            remaining_weight_kg=rem_kg,
            supplier_batch_no=roll.supplier_batch_no,
            corona_expiry_date=roll.corona_expiry_date,
            status="EXPIRED_CORONA" if _is_corona_expired(roll.corona_expiry_date) else "REMNANT",
            warehouse_location=payload.remnant_location or roll.warehouse_location or "REMNANT-ZONE",
            notes=payload.notes or f"نیمه‌مصرف از رول {roll.roll_barcode}",
        )
        db.add(remnant_roll)

    roll.remaining_length_m = Decimal("0.00")
    roll.remaining_weight_kg = Decimal("0.000")
    roll.status = "CONSUMED"
    await db.flush()

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="ROLL_CONSUMED_AND_SPLIT",
        resource_type="inventory_roll",
        resource_id=roll.id,
        after_state={
            "consumed_meters": consumed_m,
            "remnant_barcode": remnant_roll.roll_barcode if remnant_roll else None,
            "remnant_meters": rem_m if remnant_roll else Decimal("0"),
        },
    )
    await db.commit()
    await db.refresh(roll)
    if remnant_roll:
        await db.refresh(remnant_roll)

    return RollSplitResponse(
        parent_roll=_to_roll_response(roll, mat),
        remnant_roll=_to_roll_response(remnant_roll, mat) if remnant_roll else None,
        tooling_updated_code=tooling_updated_code,
        tooling_alert_triggered=tooling_alert,
    )


@router.post("/finished-rolls", response_model=FinishedRollResponse, status_code=status.HTTP_201_CREATED)
async def weigh_and_register_finished_roll(
    payload: FinishedRollCreateRequest,
    actor: ActorContext = Depends(
        require_any_permission("warehouse:weigh_final", "mes:operate_station")
    ),
    db: AsyncSession = Depends(get_db),
) -> FinishedRollResponse:
    """Slitting + Digital Scale capture: checks Unwind Direction (1-8) and deducts core bobbin weight."""
    jc = await db.scalar(
        select(JobCard).where(
            JobCard.id == payload.job_card_id, JobCard.tenant_id == actor.tenant_id
        )
    )
    if jc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job card not found.")

    order = await db.scalar(
        select(SalesOrder).where(SalesOrder.id == jc.order_id, SalesOrder.tenant_id == actor.tenant_id)
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sales order not found.")
    customer = await db.scalar(select(Customer).where(Customer.id == order.customer_id))

    # Enforce customer machine Unwind Direction standard (1-8)
    expected_unwind = customer.unwind_direction_standard if customer else None
    if expected_unwind is not None and payload.unwind_direction != expected_unwind:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Unwind direction mismatch! Packaging profile expects Standard #{expected_unwind}, "
                f"but #{payload.unwind_direction} was entered."
            ),
        )

    net_kg = (Decimal(payload.gross_weight_kg) - Decimal(payload.core_weight_kg)).quantize(
        Decimal("0.001"), rounding=ROUND_HALF_UP
    )
    if net_kg <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Net roll weight (gross - core bobbin weight) must be positive.",
        )

    count = await db.scalar(
        select(func.count(FinishedRollPackage.id)).where(
            FinishedRollPackage.tenant_id == actor.tenant_id
        )
    )
    barcode = f"FIN-{int(count or 0) + 1:06d}"

    pkg = FinishedRollPackage(
        tenant_id=actor.tenant_id,
        slit_roll_barcode=barcode,
        job_card_id=jc.id,
        order_id=order.id,
        weighed_by_user_id=actor.user_id,
        slit_width_mm=payload.slit_width_mm,
        roll_length_m=payload.roll_length_m,
        estimated_label_count=payload.estimated_label_count,
        unwind_direction=payload.unwind_direction,
        unwind_direction_verified=True,
        stroboscope_inspected=payload.stroboscope_inspected,
        splice_count=payload.splice_count,
        gross_weight_kg=payload.gross_weight_kg,
        core_weight_kg=payload.core_weight_kg,
        net_weight_kg=net_kg,
        qc_status="PENDING_COA",
    )
    db.add(pkg)
    if order.station_status in {
        OrderStationStatus.SCHEDULED.value,
        OrderStationStatus.PRINTING.value,
        OrderStationStatus.CURING_ROOM.value,
    }:
        order.station_status = OrderStationStatus.SLITTING.value
    await db.flush()

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="FINISHED_ROLL_WEIGHED",
        resource_type="finished_roll_package",
        resource_id=pkg.id,
        after_state={
            "barcode": barcode,
            "net_weight_kg": net_kg,
            "unwind_direction": payload.unwind_direction,
        },
    )
    await db.commit()
    await db.refresh(pkg)
    return _to_finished_response(
        pkg, order=order, customer=customer, hide_customer_name=actor.hide_customer_identity
    )


@router.get("/finished-rolls", response_model=list[FinishedRollResponse])
async def list_finished_rolls(
    order_id: uuid.UUID | None = Query(default=None),
    actor: ActorContext = Depends(
        require_any_permission(
            "warehouse:weigh_final",
            "warehouse:dispatch",
            "qc:inspect",
            "planning:read",
            "mes:operate_station",
            "finance:approve_dispatch_release",
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> list[FinishedRollResponse]:
    stmt = (
        select(FinishedRollPackage, SalesOrder, Customer)
        .join(SalesOrder, SalesOrder.id == FinishedRollPackage.order_id)
        .join(Customer, Customer.id == SalesOrder.customer_id)
        .where(FinishedRollPackage.tenant_id == actor.tenant_id)
    )
    if order_id:
        stmt = stmt.where(FinishedRollPackage.order_id == order_id)
    rows = (await db.execute(stmt.order_by(FinishedRollPackage.created_at.desc()))).all()
    return [
        _to_finished_response(
            pkg, order=ord_, customer=cust, hide_customer_name=actor.hide_customer_identity
        )
        for pkg, ord_, cust in rows
    ]


@router.post("/finished-rolls/{package_id}/coa/approve", response_model=FinishedRollResponse)
async def approve_final_coa(
    package_id: uuid.UUID,
    payload: FinishedRollCoaRequest,
    actor: ActorContext = Depends(require_permissions("qc:approve_coa")),
    db: AsyncSession = Depends(get_db),
) -> FinishedRollResponse:
    pkg = await db.scalar(
        select(FinishedRollPackage).where(
            FinishedRollPackage.id == package_id,
            FinishedRollPackage.tenant_id == actor.tenant_id,
        )
    )
    if pkg is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Finished roll package not found."
        )

    order = await db.scalar(select(SalesOrder).where(SalesOrder.id == pkg.order_id))
    customer = (
        await db.scalar(select(Customer).where(Customer.id == order.customer_id)) if order else None
    )

    pkg.qc_inspector_id = actor.user_id
    pkg.coa_notes = payload.coa_notes
    if payload.approved:
        coa_cnt = await db.scalar(
            select(func.count(FinishedRollPackage.id)).where(
                FinishedRollPackage.tenant_id == actor.tenant_id,
                FinishedRollPackage.qc_status == "COA_APPROVED",
            )
        )
        pkg.qc_status = "COA_APPROVED"
        pkg.coa_certificate_no = f"COA-{int(coa_cnt or 0) + 1:06d}"
        pkg.coa_issued_at = datetime.now(timezone.utc)
        if order:
            order.station_status = OrderStationStatus.READY_TO_DISPATCH.value
    else:
        pkg.qc_status = "REJECTED"

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="FINAL_COA_ISSUED" if payload.approved else "FINAL_QC_REJECTED",
        resource_type="finished_roll_package",
        resource_id=pkg.id,
        after_state={"qc_status": pkg.qc_status, "coa_certificate_no": pkg.coa_certificate_no},
    )
    await db.commit()
    await db.refresh(pkg)
    return _to_finished_response(pkg, order=order, customer=customer, hide_customer_name=False)


@router.post("/dispatch-notes", response_model=DispatchNoteResponse, status_code=status.HTTP_201_CREATED)
async def create_dispatch_note(
    payload: DispatchCreateRequest,
    actor: ActorContext = Depends(require_permissions("warehouse:dispatch")),
    db: AsyncSession = Depends(get_db),
) -> DispatchNoteResponse:
    order = await db.scalar(
        select(SalesOrder).where(
            SalesOrder.id == payload.order_id, SalesOrder.tenant_id == actor.tenant_id
        )
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    customer = await db.scalar(select(Customer).where(Customer.id == order.customer_id))

    coa_rolls = (
        await db.scalars(
            select(FinishedRollPackage).where(
                FinishedRollPackage.tenant_id == actor.tenant_id,
                FinishedRollPackage.order_id == order.id,
                FinishedRollPackage.qc_status == "COA_APPROVED",
            )
        )
    ).all()
    if not coa_rolls:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot create Packing List: no COA-approved finished rolls found for this order.",
        )

    total_net = sum((Decimal(r.net_weight_kg) for r in coa_rolls), Decimal("0.000"))
    total_gross = sum((Decimal(r.gross_weight_kg) for r in coa_rolls), Decimal("0.000"))
    target_kg = Decimal(order.target_weight_kg or 0)
    variance_pct = (
        ((total_net - target_kg) / target_kg * Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if target_kg > 0
        else Decimal("0.00")
    )

    cnt = await db.scalar(
        select(func.count(DispatchNote.id)).where(DispatchNote.tenant_id == actor.tenant_id)
    )
    note = DispatchNote(
        tenant_id=actor.tenant_id,
        dispatch_number=f"DSP-{int(cnt or 0) + 1:06d}",
        order_id=order.id,
        total_net_weight_kg=total_net,
        total_gross_weight_kg=total_gross,
        roll_count=len(coa_rolls),
        tolerance_variance_pct=variance_pct,
        finance_release_approved=False,
        vehicle_plate=payload.vehicle_plate,
        driver_name=payload.driver_name,
        waybill_number=payload.waybill_number,
        status="PENDING_FINANCE_RELEASE",
        notes=payload.notes,
    )
    db.add(note)
    await db.flush()
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="DISPATCH_NOTE_CREATED_PENDING_FINANCE",
        resource_type="dispatch_note",
        resource_id=note.id,
        after_state={"dispatch_number": note.dispatch_number, "total_net_weight_kg": total_net},
    )
    await db.commit()
    await db.refresh(note)
    return _to_dispatch_response(note, order=order, customer=customer, hide_customer_name=False)


@router.get("/dispatch-notes", response_model=list[DispatchNoteResponse])
async def list_dispatch_notes(
    actor: ActorContext = Depends(
        require_any_permission(
            "warehouse:dispatch",
            "finance:approve_dispatch_release",
            "planning:read",
            "qc:inspect",
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> list[DispatchNoteResponse]:
    rows = (
        await db.execute(
            select(DispatchNote, SalesOrder, Customer)
            .join(SalesOrder, SalesOrder.id == DispatchNote.order_id)
            .join(Customer, Customer.id == SalesOrder.customer_id)
            .where(DispatchNote.tenant_id == actor.tenant_id)
            .order_by(DispatchNote.created_at.desc())
        )
    ).all()
    return [
        _to_dispatch_response(note, order=ord_, customer=cust, hide_customer_name=False)
        for note, ord_, cust in rows
    ]


@router.post("/dispatch-notes/{dispatch_id}/finance-release", response_model=DispatchNoteResponse)
async def approve_finance_dispatch_release(
    dispatch_id: uuid.UUID,
    actor: ActorContext = Depends(require_permissions("finance:approve_dispatch_release")),
    db: AsyncSession = Depends(get_db),
) -> DispatchNoteResponse:
    note = await db.scalar(
        select(DispatchNote).where(
            DispatchNote.id == dispatch_id, DispatchNote.tenant_id == actor.tenant_id
        )
    )
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispatch note not found.")

    order = await db.scalar(select(SalesOrder).where(SalesOrder.id == note.order_id))
    customer = (
        await db.scalar(select(Customer).where(Customer.id == order.customer_id)) if order else None
    )
    if customer and customer.credit_blocked:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Dispatch blocked: customer credit is blocked (bounced check / debt limit).",
        )

    note.finance_release_approved = True
    note.finance_released_by_id = actor.user_id
    note.finance_released_at = datetime.now(timezone.utc)
    note.status = "RELEASE_APPROVED"

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="FINANCE_DISPATCH_RELEASE_APPROVED",
        resource_type="dispatch_note",
        resource_id=note.id,
        after_state={"dispatch_number": note.dispatch_number},
    )
    await db.commit()
    await db.refresh(note)
    return _to_dispatch_response(note, order=order, customer=customer, hide_customer_name=False)


@router.post("/dispatch-notes/{dispatch_id}/execute", response_model=DispatchNoteResponse)
async def execute_warehouse_dispatch(
    dispatch_id: uuid.UUID,
    payload: DispatchExecuteRequest,
    actor: ActorContext = Depends(require_permissions("warehouse:dispatch")),
    db: AsyncSession = Depends(get_db),
) -> DispatchNoteResponse:
    """Strict Warehouse Gate: dispatch is impossible until Finance releases final settlement."""
    note = await db.scalar(
        select(DispatchNote).where(
            DispatchNote.id == dispatch_id, DispatchNote.tenant_id == actor.tenant_id
        )
    )
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispatch note not found.")

    if not note.finance_release_approved:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Warehouse dispatch blocked: Finance settlement release approval is required.",
        )
    if note.status == "DISPATCHED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Dispatch note already dispatched."
        )

    note.dispatched_by_warehouse_id = actor.user_id
    note.dispatched_at = datetime.now(timezone.utc)
    if payload.vehicle_plate:
        note.vehicle_plate = payload.vehicle_plate
    if payload.driver_name:
        note.driver_name = payload.driver_name
    if payload.waybill_number:
        note.waybill_number = payload.waybill_number
    note.status = "DISPATCHED"

    order = await db.scalar(select(SalesOrder).where(SalesOrder.id == note.order_id))
    customer = (
        await db.scalar(select(Customer).where(Customer.id == order.customer_id)) if order else None
    )
    if order:
        order.station_status = OrderStationStatus.DISPATCHED.value

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="WAREHOUSE_DISPATCH_EXECUTED",
        resource_type="dispatch_note",
        resource_id=note.id,
        after_state={
            "dispatch_number": note.dispatch_number,
            "waybill_number": note.waybill_number,
        },
    )
    await db.commit()
    await db.refresh(note)
    return _to_dispatch_response(note, order=order, customer=customer, hide_customer_name=False)

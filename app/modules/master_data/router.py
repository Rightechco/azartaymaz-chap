from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.master_data.models import Machine, MaterialItem, ToolingAsset
from app.modules.master_data.schemas import (
    MachineCreate,
    MachineResponse,
    MachineUpdate,
    MaterialCreate,
    MaterialResponse,
    ToolingCreate,
    ToolingResponse,
)
from app.modules.master_data.service import (
    compute_tooling_lifecycle,
    generate_machine_code,
    generate_material_code,
    generate_tooling_code,
)
from app.security.audit import record_audit_log
from app.security.dependencies import require_permissions
from app.security.rbac import ActorContext

router = APIRouter(prefix="/master-data", tags=["Master Data & Base Coding"])


def _to_material_resp(item: MaterialItem, actor: ActorContext) -> MaterialResponse:
    return MaterialResponse(
        id=item.id,
        code=item.code,
        name=item.name,
        category=item.category,
        grade=item.grade,
        thickness_um=item.thickness_um,
        density_g_cm3=item.density_g_cm3,
        standard_widths_mm=list(item.standard_widths_mm or []),
        unit_cost_irr=item.unit_cost_irr if actor.can_view_cost_formula else None,
        corona_shelf_life_days=item.corona_shelf_life_days,
        is_active=item.is_active,
        created_at=item.created_at,
    )


def _to_tooling_resp(tool: ToolingAsset) -> ToolingResponse:
    remaining, usage_pct, alert = compute_tooling_lifecycle(tool)
    return ToolingResponse(
        id=tool.id,
        code=tool.code,
        tool_type=tool.tool_type,
        name=tool.name,
        shelf_location=tool.shelf_location,
        customer_id=tool.customer_id,
        cylinder_circumference_mm=tool.cylinder_circumference_mm,
        gear_teeth_count=tool.gear_teeth_count,
        across_cavities=tool.across_cavities,
        around_cavities=tool.around_cavities,
        rated_life_meters=tool.rated_life_meters,
        used_meters=tool.used_meters,
        remaining_meters=remaining,
        usage_pct=usage_pct,
        lifecycle_alert_triggered=alert,
        health_status=tool.health_status,
        created_at=tool.created_at,
    )


def _to_machine_resp(machine: Machine, actor: ActorContext) -> MachineResponse:
    return MachineResponse(
        id=machine.id,
        code=machine.code,
        name=machine.name,
        machine_type=machine.machine_type,
        max_web_width_mm=machine.max_web_width_mm,
        color_stations=machine.color_stations,
        setup_waste_base_meters=machine.setup_waste_base_meters,
        setup_waste_per_color_meters=machine.setup_waste_per_color_meters,
        running_waste_pct=machine.running_waste_pct,
        hourly_overhead_cost_irr=(
            machine.hourly_overhead_cost_irr if actor.can_view_cost_formula else None
        ),
        cylinder_specs=list(machine.cylinder_specs or []),
        is_active=machine.is_active,
        created_at=machine.created_at,
    )


@router.post("/materials", response_model=MaterialResponse, status_code=status.HTTP_201_CREATED)
async def create_material(
    payload: MaterialCreate,
    actor: ActorContext = Depends(require_permissions("master_data:write")),
    db: AsyncSession = Depends(get_db),
) -> MaterialResponse:
    code = (
        payload.code.strip().upper()
        if payload.code
        else await generate_material_code(
            db, actor.tenant_id, payload.category.value, payload.grade
        )
    )
    exists = await db.scalar(
        select(MaterialItem).where(
            MaterialItem.tenant_id == actor.tenant_id, MaterialItem.code == code
        )
    )
    if exists is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Material code '{code}' already exists.",
        )

    item = MaterialItem(
        tenant_id=actor.tenant_id,
        code=code,
        name=payload.name.strip(),
        category=payload.category.value,
        grade=payload.grade.strip().upper(),
        thickness_um=payload.thickness_um,
        density_g_cm3=payload.density_g_cm3,
        standard_widths_mm=sorted(set(payload.standard_widths_mm)),
        unit_cost_irr=payload.unit_cost_irr,
        corona_shelf_life_days=payload.corona_shelf_life_days,
    )
    db.add(item)
    await db.flush()
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="MATERIAL_CREATED",
        resource_type="material_item",
        resource_id=item.id,
        after_state={"code": item.code, "category": item.category, "grade": item.grade},
    )
    await db.commit()
    await db.refresh(item)
    return _to_material_resp(item, actor)


@router.get("/materials", response_model=list[MaterialResponse])
async def list_materials(
    category: str | None = Query(default=None),
    actor: ActorContext = Depends(require_permissions("master_data:read")),
    db: AsyncSession = Depends(get_db),
) -> list[MaterialResponse]:
    stmt = select(MaterialItem).where(MaterialItem.tenant_id == actor.tenant_id)
    if category:
        stmt = stmt.where(MaterialItem.category == category)
    rows = (await db.scalars(stmt.order_by(MaterialItem.code.asc()))).all()
    return [_to_material_resp(r, actor) for r in rows]


@router.post("/tooling", response_model=ToolingResponse, status_code=status.HTTP_201_CREATED)
async def create_tooling(
    payload: ToolingCreate,
    actor: ActorContext = Depends(require_permissions("master_data:tooling:write")),
    db: AsyncSession = Depends(get_db),
) -> ToolingResponse:
    code = (
        payload.code.strip().upper()
        if payload.code
        else await generate_tooling_code(db, actor.tenant_id, payload.tool_type.value)
    )
    exists = await db.scalar(
        select(ToolingAsset).where(
            ToolingAsset.tenant_id == actor.tenant_id, ToolingAsset.code == code
        )
    )
    if exists is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Tooling code '{code}' already exists.",
        )

    tool = ToolingAsset(
        tenant_id=actor.tenant_id,
        code=code,
        tool_type=payload.tool_type.value,
        name=payload.name.strip(),
        shelf_location=payload.shelf_location,
        customer_id=payload.customer_id,
        cylinder_circumference_mm=payload.cylinder_circumference_mm,
        gear_teeth_count=payload.gear_teeth_count,
        across_cavities=payload.across_cavities,
        around_cavities=payload.around_cavities,
        rated_life_meters=payload.rated_life_meters,
        lifecycle_alert_threshold_pct=payload.lifecycle_alert_threshold_pct,
    )
    db.add(tool)
    await db.flush()
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="TOOLING_CREATED",
        resource_type="tooling_asset",
        resource_id=tool.id,
        after_state={"code": tool.code, "tool_type": tool.tool_type},
    )
    await db.commit()
    await db.refresh(tool)
    return _to_tooling_resp(tool)


@router.get("/tooling", response_model=list[ToolingResponse])
async def list_tooling(
    tool_type: str | None = Query(default=None),
    customer_id: uuid.UUID | None = Query(default=None),
    actor: ActorContext = Depends(require_permissions("master_data:read")),
    db: AsyncSession = Depends(get_db),
) -> list[ToolingResponse]:
    stmt = select(ToolingAsset).where(ToolingAsset.tenant_id == actor.tenant_id)
    if tool_type:
        stmt = stmt.where(ToolingAsset.tool_type == tool_type)
    if customer_id:
        stmt = stmt.where(ToolingAsset.customer_id == customer_id)
    rows = (await db.scalars(stmt.order_by(ToolingAsset.code.asc()))).all()
    return [_to_tooling_resp(r) for r in rows]


@router.post("/machines", response_model=MachineResponse, status_code=status.HTTP_201_CREATED)
async def create_machine(
    payload: MachineCreate,
    actor: ActorContext = Depends(require_permissions("master_data:write")),
    db: AsyncSession = Depends(get_db),
) -> MachineResponse:
    code = (
        payload.code.strip().upper()
        if payload.code
        else await generate_machine_code(db, actor.tenant_id, payload.machine_type.value)
    )
    exists = await db.scalar(
        select(Machine).where(Machine.tenant_id == actor.tenant_id, Machine.code == code)
    )
    if exists is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Machine code '{code}' already exists.",
        )

    machine = Machine(
        tenant_id=actor.tenant_id,
        code=code,
        name=payload.name.strip(),
        machine_type=payload.machine_type.value,
        max_web_width_mm=payload.max_web_width_mm,
        color_stations=payload.color_stations,
        setup_waste_base_meters=payload.setup_waste_base_meters,
        setup_waste_per_color_meters=payload.setup_waste_per_color_meters,
        running_waste_pct=payload.running_waste_pct,
        hourly_overhead_cost_irr=payload.hourly_overhead_cost_irr,
        cylinder_specs=[c.model_dump(mode="json") for c in payload.cylinder_specs],
    )
    db.add(machine)
    await db.flush()
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="MACHINE_CREATED",
        resource_type="machine",
        resource_id=machine.id,
        after_state={"code": machine.code, "machine_type": machine.machine_type},
    )
    await db.commit()
    await db.refresh(machine)
    return _to_machine_resp(machine, actor)


@router.get("/machines", response_model=list[MachineResponse])
async def list_machines(
    actor: ActorContext = Depends(require_permissions("master_data:read")),
    db: AsyncSession = Depends(get_db),
) -> list[MachineResponse]:
    rows = (
        await db.scalars(
            select(Machine)
            .where(Machine.tenant_id == actor.tenant_id)
            .order_by(Machine.code.asc())
        )
    ).all()
    return [_to_machine_resp(r, actor) for r in rows]


@router.patch("/machines/{machine_id}", response_model=MachineResponse)
async def update_machine(
    machine_id: uuid.UUID,
    payload: MachineUpdate,
    actor: ActorContext = Depends(require_permissions("master_data:write")),
    db: AsyncSession = Depends(get_db),
) -> MachineResponse:
    machine = await db.scalar(
        select(Machine).where(Machine.id == machine_id, Machine.tenant_id == actor.tenant_id)
    )
    if machine is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="دستگاه یافت نشد.")

    before = {
        "running_waste_pct": str(machine.running_waste_pct),
        "max_web_width_mm": machine.max_web_width_mm,
    }
    if payload.running_waste_pct is not None:
        machine.running_waste_pct = payload.running_waste_pct
    if payload.max_web_width_mm is not None:
        machine.max_web_width_mm = payload.max_web_width_mm
    if payload.setup_waste_base_meters is not None:
        machine.setup_waste_base_meters = payload.setup_waste_base_meters
    if payload.setup_waste_per_color_meters is not None:
        machine.setup_waste_per_color_meters = payload.setup_waste_per_color_meters
    if payload.is_active is not None:
        machine.is_active = payload.is_active

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="MACHINE_UPDATED",
        resource_type="machine",
        resource_id=machine.id,
        before_state=before,
        after_state={
            "running_waste_pct": str(machine.running_waste_pct),
            "max_web_width_mm": machine.max_web_width_mm,
        },
    )
    await db.commit()
    await db.refresh(machine)
    return _to_machine_resp(machine, actor)

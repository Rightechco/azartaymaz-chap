from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.crm.models import Customer
from app.modules.master_data.models import Machine, MaterialItem
from app.modules.pricing.calculator import (
    MachinePricingProfile,
    ResolvedLayer,
    calculate_proforma_pricing,
)
from app.modules.pricing.machine_selector import recommend_machine_and_material
from app.modules.pricing.models import ProformaInvoice
from app.modules.pricing.schemas import (
    MachineCutOptionResponse,
    MachineSelectionRequest,
    MachineSelectionResponse,
    PricingCalculateRequest,
    PricingQuoteResult,
    ProformaCreateRequest,
    ProformaResponse,
)
from app.modules.tenants.models import Tenant
from app.security.audit import record_audit_log
from app.security.dependencies import require_internal_actor, require_permissions
from app.security.rbac import ActorContext

router = APIRouter(prefix="/pricing", tags=["Sales Engineering & Proforma Engine"])


async def _resolve_pricing_inputs(
    payload: PricingCalculateRequest,
    actor: ActorContext,
    db: AsyncSession,
    *,
    compute_internal_always: bool = False,
) -> PricingQuoteResult:
    tenant = await db.scalar(select(Tenant).where(Tenant.id == actor.tenant_id))
    t_cfg = tenant.settings_json if tenant else {}

    resolved_layers: list[ResolvedLayer] = []
    for layer_in in payload.layers:
        cost = layer_in.cost_per_kg_irr
        thickness = layer_in.thickness_um
        density = layer_in.density_g_cm3
        name = layer_in.name

        if layer_in.material_id is not None:
            mat = await db.scalar(
                select(MaterialItem).where(
                    MaterialItem.id == layer_in.material_id,
                    MaterialItem.tenant_id == actor.tenant_id,
                )
            )
            if mat is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Material '{layer_in.material_id}' not found.",
                )
            if cost is None:
                cost = mat.unit_cost_irr
            if mat.thickness_um > 0:
                thickness = mat.thickness_um
            if mat.density_g_cm3 > 0:
                density = mat.density_g_cm3
            name = mat.name

        if cost is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Layer '{name}' requires either material_id or cost_per_kg_irr.",
            )
        resolved_layers.append(
            ResolvedLayer(
                name=name,
                thickness_um=thickness,
                density_g_cm3=density,
                cost_per_kg_irr=cost,
            )
        )

    if payload.machine_id is not None:
        m = await db.scalar(
            select(Machine).where(
                Machine.id == payload.machine_id,
                Machine.tenant_id == actor.tenant_id,
            )
        )
        if m is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Machine not found."
            )
        machine_profile = MachinePricingProfile(
            max_web_width_mm=m.max_web_width_mm,
            setup_waste_base_meters=m.setup_waste_base_meters,
            setup_waste_per_color_meters=m.setup_waste_per_color_meters,
            running_waste_pct=m.running_waste_pct,
            hourly_overhead_cost_irr=m.hourly_overhead_cost_irr,
        )
    else:
        machine_profile = MachinePricingProfile(
            max_web_width_mm=1200,
            setup_waste_base_meters=Decimal(str(t_cfg.get("default_setup_waste_meters_base", "80"))),
            setup_waste_per_color_meters=Decimal(
                str(t_cfg.get("default_setup_waste_meters_per_color", "35"))
            ),
            running_waste_pct=Decimal(str(t_cfg.get("default_running_waste_pct", "3.5"))),
            hourly_overhead_cost_irr=Decimal("2500000"),
        )

    margin = (
        payload.override_profit_margin_pct
        if (payload.override_profit_margin_pct is not None and actor.can_view_cost_formula)
        else Decimal(str(t_cfg.get("default_profit_margin_pct", "18.0")))
    )
    if payload.override_profit_margin_pct is not None and not actor.can_view_cost_formula:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only CEO/Finance Manager can override factory profit margins.",
        )

    vat_rate = Decimal(str(t_cfg.get("vat_rate_pct", "10.0")))
    lamination_waste = Decimal(str(t_cfg.get("default_lamination_waste_pct", "2.0")))

    try:
        return calculate_proforma_pricing(
            layers=resolved_layers,
            label_width_mm=payload.label_width_mm,
            label_length_mm=payload.label_length_mm,
            gap_across_mm=payload.gap_across_mm,
            gap_around_mm=payload.gap_around_mm,
            side_trim_total_mm=payload.side_trim_total_mm,
            quantity_labels=payload.quantity_labels,
            color_count=payload.color_count,
            candidate_roll_widths_mm=payload.candidate_roll_widths_mm,
            machine=machine_profile,
            cylinder_circumference_mm=payload.cylinder_circumference_mm,
            finishing_ops=payload.finishing_ops,
            lamination_waste_pct=lamination_waste,
            tooling_amortization_irr=payload.tooling_amortization_irr,
            profit_margin_pct=margin,
            vat_rate_pct=vat_rate,
            is_official_vat=payload.is_official_vat,
            include_internal_cost=compute_internal_always or actor.can_view_cost_formula,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc


def _to_proforma_resp(p: ProformaInvoice, actor: ActorContext) -> ProformaResponse:
    return ProformaResponse(
        id=p.id,
        proforma_number=p.proforma_number,
        customer_id=p.customer_id,
        assigned_sales_user_id=p.assigned_sales_user_id,
        product_title=p.product_title,
        product_type=p.product_type,
        quantity_labels=p.quantity_labels,
        is_official_vat=p.is_official_vat,
        status=p.status,
        imposition=p.imposition_json,
        finished_net_weight_kg=p.finished_net_weight_kg,
        gross_consumed_weight_kg=p.gross_consumed_weight_kg,
        net_linear_meters=p.net_linear_meters,
        gross_linear_meters=p.gross_linear_meters,
        unit_price_per_kg_irr=p.unit_price_per_kg_irr,
        unit_price_per_label_irr=p.unit_price_per_label_irr,
        unit_price_per_meter_irr=p.unit_price_per_meter_irr,
        subtotal_irr=p.subtotal_irr,
        vat_irr=p.vat_irr,
        grand_total_irr=p.grand_total_irr,
        internal_cost=p.internal_cost_json if actor.can_view_cost_formula else None,
        created_at=p.created_at,
    )


@router.post("/calculate", response_model=PricingQuoteResult)
async def simulate_pricing(
    payload: PricingCalculateRequest,
    actor: ActorContext = Depends(require_permissions("pricing:calculate")),
    db: AsyncSession = Depends(get_db),
) -> PricingQuoteResult:
    return await _resolve_pricing_inputs(payload, actor, db)


@router.post("/proformas", response_model=ProformaResponse, status_code=status.HTTP_201_CREATED)
async def create_proforma(
    payload: ProformaCreateRequest,
    actor: ActorContext = Depends(require_permissions("pricing:proforma:create")),
    db: AsyncSession = Depends(get_db),
) -> ProformaResponse:
    customer = await db.scalar(
        select(Customer).where(
            Customer.id == payload.customer_id,
            Customer.tenant_id == actor.tenant_id,
        )
    )
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    if actor.own_customers_only and customer.assigned_sales_user_id != actor.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot issue proforma for another salesperson's customer.",
        )

    # Calculate internal cost always for DB archive, but mask in API response per actor role
    quote = await _resolve_pricing_inputs(payload, actor, db, compute_internal_always=True)
    internal_cost_dict = (
        quote.internal_cost.model_dump(mode="json") if quote.internal_cost else {}
    )

    count = await db.scalar(
        select(func.count(ProformaInvoice.id)).where(
            ProformaInvoice.tenant_id == actor.tenant_id
        )
    )
    seq = int(count or 0) + 1
    proforma_number = f"PF-{seq:06d}"

    proforma = ProformaInvoice(
        tenant_id=actor.tenant_id,
        proforma_number=proforma_number,
        customer_id=customer.id,
        created_by_user_id=actor.user_id,
        assigned_sales_user_id=customer.assigned_sales_user_id or actor.user_id,
        product_title=payload.product_title.strip(),
        product_type=payload.product_type.value,
        quantity_labels=payload.quantity_labels,
        is_official_vat=payload.is_official_vat,
        status="ISSUED",
        spec_json=payload.model_dump(mode="json"),
        imposition_json=quote.imposition.model_dump(mode="json"),
        internal_cost_json=internal_cost_dict,
        finished_net_weight_kg=quote.finished_net_weight_kg,
        gross_consumed_weight_kg=quote.gross_consumed_weight_kg,
        net_linear_meters=quote.imposition.net_linear_meters,
        gross_linear_meters=quote.imposition.gross_linear_meters,
        unit_price_per_kg_irr=quote.unit_price_per_kg_irr,
        unit_price_per_label_irr=quote.unit_price_per_label_irr,
        unit_price_per_meter_irr=quote.unit_price_per_meter_irr,
        subtotal_irr=quote.subtotal_irr,
        vat_irr=quote.vat_irr,
        grand_total_irr=quote.grand_total_irr,
    )
    db.add(proforma)
    await db.flush()
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="PROFORMA_CREATED",
        resource_type="proforma_invoice",
        resource_id=proforma.id,
        after_state={
            "proforma_number": proforma.proforma_number,
            "customer_id": customer.id,
            "grand_total_irr": proforma.grand_total_irr,
        },
    )
    await db.commit()
    await db.refresh(proforma)
    return _to_proforma_resp(proforma, actor)


@router.get("/proformas", response_model=list[ProformaResponse])
async def list_proformas(
    actor: ActorContext = Depends(require_internal_actor),
    db: AsyncSession = Depends(get_db),
) -> list[ProformaResponse]:
    if not (
        actor.has_permission("pricing:proforma:read_all")
        or actor.has_permission("pricing:proforma:read_own")
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Proforma access denied."
        )

    stmt = select(ProformaInvoice).where(ProformaInvoice.tenant_id == actor.tenant_id)
    if actor.own_customers_only and not actor.has_permission("pricing:proforma:read_all"):
        stmt = stmt.where(ProformaInvoice.assigned_sales_user_id == actor.user_id)
    rows = (await db.scalars(stmt.order_by(ProformaInvoice.created_at.desc()))).all()
    return [_to_proforma_resp(r, actor) for r in rows]


@router.post("/recommend-machine", response_model=MachineSelectionResponse)
async def recommend_best_machine(
    payload: MachineSelectionRequest,
    actor: ActorContext = Depends(require_permissions("pricing:calculate")),
    db: AsyncSession = Depends(get_db),
) -> MachineSelectionResponse:
    """Selects the machine & cylinder with the closest cut and computes required rolls & material meters."""
    db_machines = (
        await db.scalars(
            select(Machine).where(
                Machine.tenant_id == actor.tenant_id,
                Machine.is_active.is_(True),
            )
        )
    ).all()

    machines_with_cyls = [
        {
            "code": m.code,
            "name": m.name,
            "max_web_width_mm": m.max_web_width_mm,
            "color_stations": m.color_stations,
            "setup_waste_base_meters": m.setup_waste_base_meters,
            "setup_waste_per_color_meters": m.setup_waste_per_color_meters,
            "running_waste_pct": m.running_waste_pct,
            "cylinder_specs": m.cylinder_specs,
        }
        for m in db_machines
        if m.cylinder_specs
    ]

    try:
        best, alts = recommend_machine_and_material(
            label_width_mm=payload.label_width_mm,
            label_length_mm=payload.label_length_mm,
            quantity_labels=payload.quantity_labels,
            gap_across_mm=payload.gap_across_mm,
            gap_around_mm=payload.gap_around_mm,
            side_trim_total_mm=payload.side_trim_total_mm,
            color_count=payload.color_count,
            labels_per_roll=payload.labels_per_roll,
            raw_roll_length_meters=payload.raw_roll_length_meters,
            candidate_web_widths_mm=payload.candidate_web_widths_mm,
            machines=machines_with_cyls if machines_with_cyls else None,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return MachineSelectionResponse(
        best_option=MachineCutOptionResponse(**best.__dict__),
        alternatives=[MachineCutOptionResponse(**a.__dict__) for a in alts],
    )

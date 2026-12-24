from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.crm.models import Customer
from app.modules.finance.models import (
    FinancialInvoice,
    JobCostingSnapshot,
    MoadianSubmission,
    SayadiCheck,
)
from app.modules.master_data.models import Machine, MaterialItem
from app.modules.mes.models import InkDispenseLog, ProductionStationLog
from app.modules.orders.models import JobCard, SalesOrder
from app.modules.pricing.models import ProformaInvoice
from app.modules.tenants.models import DEFAULT_TENANT_SETTINGS, Tenant
from app.modules.warehouse.models import DispatchNote, FinishedRollPackage, InventoryRoll

_COMPONENT_DEFAULT_COST_PER_KG_IRR: dict[str, Decimal] = {
    "INK": Decimal("2850000.00"),
    "SOLVENT": Decimal("1150000.00"),
    "ADHESIVE": Decimal("2150000.00"),
}


def q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def q3(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _luhn_check_digit(num_str: str) -> str:
    digits = [int(ch) for ch in num_str if ch.isdigit()]
    total = 0
    for idx, d in enumerate(reversed(digits)):
        if idx % 2 == 0:
            doubled = d * 2
            total += doubled - 9 if doubled > 9 else doubled
        else:
            total += d
    return str((10 - (total % 10)) % 10)


def compute_moadian_tax_id_22(memory_id: str, serial_num: int, issued_at: datetime) -> str:
    """Generate a 22-char Iran Taxpayer System (Moadian) Unique Tax ID."""
    mem = "".join(ch for ch in memory_id.upper() if ch.isalnum())[:6].ljust(6, "0")
    days_since_epoch = max(1, int(_as_utc(issued_at).timestamp() // 86400))
    ts_hex5 = f"{days_since_epoch:05X}"[-5:]
    serial_10 = f"{serial_num:010d}"[-10:]
    numeric_body = "".join(str(ord(ch) % 10) for ch in mem + ts_hex5) + serial_10
    chk = _luhn_check_digit(numeric_body)
    return f"{mem}{ts_hex5}{serial_10}{chk}"


def build_moadian_payload_signature(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def sync_invoice_balance(inv: FinancialInvoice) -> None:
    """Recompute remaining invoice balance and payment status uniformly."""
    credited = Decimal(inv.prepayment_credited_irr) + Decimal(inv.paid_amount_irr)
    remaining = q2(max(Decimal("0.00"), Decimal(inv.grand_total_irr) - credited))
    inv.remaining_balance_irr = remaining
    if inv.status == "CANCELLED":
        return
    if remaining <= Decimal("0.00"):
        inv.status = "PAID"
    elif Decimal(inv.paid_amount_irr) > Decimal("0.00") or Decimal(inv.prepayment_credited_irr) > Decimal("0.00"):
        inv.status = "PARTIALLY_PAID"
    else:
        inv.status = "ISSUED"


async def recompute_customer_credit_state(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    customer: Customer,
) -> tuple[Decimal, int]:
    """Recalculate open invoice receivables and enforce automatic Credit Lock on bounced check or limit breach."""
    open_debt = await db.scalar(
        select(func.coalesce(func.sum(FinancialInvoice.remaining_balance_irr), 0)).where(
            FinancialInvoice.tenant_id == tenant_id,
            FinancialInvoice.customer_id == customer.id,
            FinancialInvoice.status != "CANCELLED",
        )
    )
    bounced_count = int(
        await db.scalar(
            select(func.count(SayadiCheck.id)).where(
                SayadiCheck.tenant_id == tenant_id,
                SayadiCheck.customer_id == customer.id,
                SayadiCheck.status == "BOUNCED",
            )
        )
        or 0
    )

    debt_dec = q2(Decimal(open_debt or 0))
    customer.current_debt_irr = debt_dec
    limit_dec = Decimal(customer.credit_limit_irr or 0)
    if bounced_count > 0 or (limit_dec > Decimal("0") and debt_dec > limit_dec):
        customer.credit_blocked = True

    return debt_dec, bounced_count


async def get_tenant_fiscal_settings(db: AsyncSession, tenant_id: uuid.UUID) -> dict[str, Any]:
    tenant = await db.scalar(select(Tenant).where(Tenant.id == tenant_id))
    merged = dict(DEFAULT_TENANT_SETTINGS)
    if tenant and tenant.settings_json:
        merged.update(tenant.settings_json)
    return merged


async def resolve_order_scale_weight(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    order: SalesOrder,
) -> tuple[Decimal, uuid.UUID | None]:
    """Use DispatchNote or COA/weighed FinishedRollPackage net weight if available, else target order weight."""
    dispatch = await db.scalar(
        select(DispatchNote)
        .where(DispatchNote.tenant_id == tenant_id, DispatchNote.order_id == order.id)
        .order_by(DispatchNote.created_at.desc())
    )
    if dispatch is not None and Decimal(dispatch.total_net_weight_kg) > 0:
        return q3(Decimal(dispatch.total_net_weight_kg)), dispatch.id

    weighed_sum = await db.scalar(
        select(func.coalesce(func.sum(FinishedRollPackage.net_weight_kg), 0)).where(
            FinishedRollPackage.tenant_id == tenant_id,
            FinishedRollPackage.order_id == order.id,
        )
    )
    if weighed_sum and Decimal(weighed_sum) > 0:
        return q3(Decimal(weighed_sum)), None

    return q3(Decimal(order.target_weight_kg)), None


async def compute_actual_job_costing(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    job_card_id: uuid.UUID,
    actor_user_id: uuid.UUID,
) -> JobCostingSnapshot:
    """Aggregate real Phase 3 film, scrap, ink/solvent, and machine hours into Management Job Costing."""
    jc = await db.scalar(
        select(JobCard).where(JobCard.id == job_card_id, JobCard.tenant_id == tenant_id)
    )
    if jc is None:
        raise ValueError("Job card not found.")

    order = await db.scalar(select(SalesOrder).where(SalesOrder.id == jc.order_id))
    if order is None:
        raise ValueError("Order not found.")
    proforma = await db.scalar(select(ProformaInvoice).where(ProformaInvoice.id == order.proforma_id))

    station_logs = (
        await db.scalars(
            select(ProductionStationLog).where(
                ProductionStationLog.tenant_id == tenant_id,
                ProductionStationLog.job_card_id == jc.id,
            )
        )
    ).all()
    ink_logs = (
        await db.scalars(
            select(InkDispenseLog).where(
                InkDispenseLog.tenant_id == tenant_id,
                InkDispenseLog.job_card_id == jc.id,
            )
        )
    ).all()
    rolls = (
        await db.scalars(
            select(InventoryRoll).where(
                InventoryRoll.tenant_id == tenant_id,
                InventoryRoll.allocated_job_card_id == jc.id,
            )
        )
    ).all()

    # Include any input rolls referenced directly on station logs even if not formally allocated
    referenced_roll_ids = {s.input_roll_id for s in station_logs if s.input_roll_id} - {
        r.id for r in rolls
    }
    if referenced_roll_ids:
        extra_rolls = (
            await db.scalars(
                select(InventoryRoll).where(
                    InventoryRoll.tenant_id == tenant_id,
                    InventoryRoll.id.in_(referenced_roll_ids),
                )
            )
        ).all()
        rolls = list(rolls) + list(extra_rolls)

    # Load referenced materials and machines in bulk
    mat_ids = {r.material_id for r in rolls} | {i.material_id for i in ink_logs if i.material_id}
    mat_map: dict[uuid.UUID, MaterialItem] = {}
    if mat_ids:
        for m in (
            await db.scalars(select(MaterialItem).where(MaterialItem.id.in_(mat_ids)))
        ).all():
            mat_map[m.id] = m

    mach_ids = {s.machine_id for s in station_logs if s.machine_id}
    if jc.machine_id:
        mach_ids.add(jc.machine_id)
    mach_map: dict[uuid.UUID, Machine] = {}
    if mach_ids:
        for mc in (await db.scalars(select(Machine).where(Machine.id.in_(mach_ids)))).all():
            mach_map[mc.id] = mc

    # Fallback unit film cost per kg from proforma layers if no stock roll matched
    spec_layers = (proforma.spec_json or {}).get("layers", []) if proforma else []
    fallback_film_cost_per_kg = Decimal("1900000")
    if spec_layers:
        costs = [Decimal(str(l.get("cost_per_kg_irr", "0"))) for l in spec_layers if l.get("cost_per_kg_irr")]
        if costs:
            fallback_film_cost_per_kg = sum(costs, Decimal("0")) / Decimal(len(costs))

    # 1. Actual film consumed & cost from allocated/split inventory rolls
    film_consumed_kg = Decimal("0.000")
    film_cost_irr = Decimal("0.00")
    avg_film_unit_cost = fallback_film_cost_per_kg
    unit_cost_samples: list[Decimal] = []

    for roll in rolls:
        used_kg = max(
            Decimal("0.000"),
            Decimal(roll.initial_net_weight_kg) - Decimal(roll.remaining_weight_kg),
        )
        # If roll was split and child remnant exists, child tracks remaining weight, so parent delta = net used
        mat = mat_map.get(roll.material_id)
        unit_cost = Decimal(mat.unit_cost_irr) if mat and Decimal(mat.unit_cost_irr) > 0 else fallback_film_cost_per_kg
        if used_kg > 0:
            film_consumed_kg += used_kg
            film_cost_irr += used_kg * unit_cost
            unit_cost_samples.append(unit_cost)

    if unit_cost_samples:
        avg_film_unit_cost = sum(unit_cost_samples, Decimal("0")) / Decimal(len(unit_cost_samples))

    # Fallback film weight if operator recorded station meters without splitting a stock roll
    total_produced_m = sum((Decimal(s.produced_meters) for s in station_logs), Decimal("0.00"))
    total_scrap_m = sum((Decimal(s.scrap_meters) for s in station_logs), Decimal("0.00"))
    total_scrap_kg = sum((Decimal(s.scrap_weight_kg) for s in station_logs), Decimal("0.000"))

    if film_consumed_kg <= 0 and proforma and Decimal(proforma.net_linear_meters) > 0:
        ratio = (total_produced_m + total_scrap_m) / Decimal(proforma.net_linear_meters)
        if ratio <= 0:
            ratio = Decimal("1.0")
        film_consumed_kg = Decimal(proforma.finished_net_weight_kg) * ratio
        film_cost_irr = film_consumed_kg * avg_film_unit_cost

    # 2. Scrap cost (use recorded scrap weight, or estimate from scrap meters ratio)
    if total_scrap_kg <= 0 and total_scrap_m > 0 and proforma and Decimal(proforma.net_linear_meters) > 0:
        total_scrap_kg = Decimal(proforma.finished_net_weight_kg) * (
            total_scrap_m / Decimal(proforma.net_linear_meters)
        )
    scrap_cost_irr = q2(total_scrap_kg * avg_film_unit_cost)

    # 3. Ink, solvent & adhesive actual consumed
    ink_kg = Decimal("0.000")
    ink_cost_irr = Decimal("0.00")
    for il in ink_logs:
        qty = (
            Decimal(il.net_consumed_weight_kg)
            if il.net_consumed_weight_kg is not None
            else Decimal(il.issued_weight_kg)
        )
        mat = mat_map.get(il.material_id) if il.material_id else None
        unit_cost = (
            Decimal(mat.unit_cost_irr)
            if mat and Decimal(mat.unit_cost_irr) > 0
            else _COMPONENT_DEFAULT_COST_PER_KG_IRR.get(il.component_type, Decimal("2500000.00"))
        )
        ink_kg += qty
        ink_cost_irr += qty * unit_cost

    # 4. Machine runtime overhead (subtract downtime minutes, floor 0.5h if log active without ended_at)
    machine_hours = Decimal("0.00")
    machine_overhead_irr = Decimal("0.00")
    now_utc = datetime.now(timezone.utc)
    for st in station_logs:
        if st.station_type == "CURING_ROOM":
            continue
        end_t = _as_utc(st.ended_at) if st.ended_at else now_utc
        elapsed_min = max(Decimal("0"), Decimal((end_t - _as_utc(st.started_at)).total_seconds()) / Decimal("60"))
        net_run_min = max(Decimal("15"), elapsed_min - Decimal(st.downtime_minutes or 0))
        hrs = net_run_min / Decimal("60")
        mc = mach_map.get(st.machine_id) if st.machine_id else mach_map.get(jc.machine_id) if jc.machine_id else None
        hourly_rate = Decimal(mc.hourly_overhead_cost_irr) if mc else Decimal("3500000")
        machine_hours += hrs
        machine_overhead_irr += hrs * hourly_rate

    internal_est = (proforma.internal_cost_json or {}) if proforma else {}
    estimated_cost_irr = q2(Decimal(str(internal_est.get("total_factory_cost_irr", "0"))))
    tooling_amort_irr = q2(Decimal(str(internal_est.get("tooling_amortization_irr", "0"))))

    actual_total_cost = q2(
        q2(film_cost_irr)
        + scrap_cost_irr
        + q2(ink_cost_irr)
        + q2(machine_overhead_irr)
        + tooling_amort_irr
    )
    cost_variance = q2(actual_total_cost - estimated_cost_irr)

    # Recognized revenue from issued FinancialInvoices (subtotal excl. VAT) or proforma subtotal
    inv_subtotal = await db.scalar(
        select(func.coalesce(func.sum(FinancialInvoice.subtotal_irr), 0)).where(
            FinancialInvoice.tenant_id == tenant_id,
            FinancialInvoice.order_id == order.id,
            FinancialInvoice.status != "CANCELLED",
        )
    )
    recognized_revenue = (
        q2(Decimal(inv_subtotal))
        if inv_subtotal and Decimal(inv_subtotal) > 0
        else q2(Decimal(proforma.subtotal_irr) if proforma else Decimal("0.00"))
    )
    actual_profit = q2(recognized_revenue - actual_total_cost)
    actual_margin_pct = (
        q2((actual_profit / recognized_revenue) * Decimal("100"))
        if recognized_revenue > 0
        else Decimal("0.00")
    )

    breakdown = {
        "rolls_evaluated": len(rolls),
        "station_logs_evaluated": len(station_logs),
        "ink_dispense_entries": len(ink_logs),
        "produced_meters": str(q2(total_produced_m)),
        "avg_film_unit_cost_irr": str(q2(avg_film_unit_cost)),
        "revenue_source": "INVOICE" if inv_subtotal and Decimal(inv_subtotal) > 0 else "PROFORMA",
    }

    snapshot = await db.scalar(
        select(JobCostingSnapshot).where(
            JobCostingSnapshot.tenant_id == tenant_id,
            JobCostingSnapshot.job_card_id == jc.id,
        )
    )
    if snapshot is None:
        snapshot = JobCostingSnapshot(
            tenant_id=tenant_id,
            job_card_id=jc.id,
            order_id=order.id,
            customer_id=order.customer_id,
            computed_by_user_id=actor_user_id,
            computed_at=now_utc,
        )
        db.add(snapshot)

    snapshot.computed_by_user_id = actor_user_id
    snapshot.estimated_cost_irr = estimated_cost_irr
    snapshot.actual_film_kg = q3(film_consumed_kg)
    snapshot.actual_film_cost_irr = q2(film_cost_irr)
    snapshot.actual_scrap_meters = q2(total_scrap_m)
    snapshot.actual_scrap_kg = q3(total_scrap_kg)
    snapshot.actual_scrap_cost_irr = scrap_cost_irr
    snapshot.actual_ink_solvent_kg = q3(ink_kg)
    snapshot.actual_ink_solvent_cost_irr = q2(ink_cost_irr)
    snapshot.actual_machine_hours = q2(machine_hours)
    snapshot.actual_machine_overhead_irr = q2(machine_overhead_irr)
    snapshot.tooling_amortization_irr = tooling_amort_irr
    snapshot.actual_total_cost_irr = actual_total_cost
    snapshot.cost_variance_irr = cost_variance
    snapshot.recognized_revenue_irr = recognized_revenue
    snapshot.actual_profit_irr = actual_profit
    snapshot.actual_margin_pct = actual_margin_pct
    snapshot.computed_at = now_utc
    snapshot.breakdown_json = breakdown
    await db.flush()
    return snapshot

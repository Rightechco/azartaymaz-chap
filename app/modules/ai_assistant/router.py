from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.ai_assistant.schemas import (
    AIChatRequest,
    AIChatResponse,
    ExecutiveBriefResponse,
    FactoryAnomalyItem,
    ImpositionAdvisorRequest,
    ImpositionAdvisorResponse,
    ReorderForecastInsight,
)
from app.modules.ai_assistant.service import (
    analyze_factory_anomalies,
    generate_executive_brief,
    process_ai_copilot_chat,
)
from app.modules.crm.models import Customer
from app.modules.crm.service import evaluate_reorder_alert
from app.modules.pricing.calculator import (
    MachinePricingProfile,
    calculate_optimal_imposition,
)
from app.security.dependencies import require_permissions
from app.security.rbac import ActorContext

router = APIRouter(prefix="/ai", tags=["AI Optimization & Industrial Copilot"])


@router.get("/reorder-insights", response_model=list[ReorderForecastInsight])
async def get_ai_reorder_insights(
    actor: ActorContext = Depends(require_permissions("ai:view_forecasts")),
    db: AsyncSession = Depends(get_db),
) -> list[ReorderForecastInsight]:
    """RBAC-aware demand forecast & reorder priority queue for sales/planning."""
    stmt = select(Customer).where(
        Customer.tenant_id == actor.tenant_id,
        Customer.reorder_cycle_days.is_not(None),
        Customer.last_order_at.is_not(None),
    )
    if actor.own_customers_only and not actor.has_permission("crm:customer:read_all"):
        stmt = stmt.where(Customer.assigned_sales_user_id == actor.user_id)

    customers = (await db.scalars(stmt)).all()
    insights: list[ReorderForecastInsight] = []
    for cust in customers:
        alert = evaluate_reorder_alert(cust)
        if alert is None:
            continue
        days_left = int(alert["days_until_expected_order"])  # type: ignore[arg-type]
        urgency = str(alert["urgency"])
        action = (
            "تماس فوری برای ثبت سفارش مجدد و رزرو ظرفیت ماشین"
            if urgency == "OVERDUE"
            else f"پیگیری پیش‌فاکتور و استعلام موجودی رول تا {days_left} روز آینده"
        )
        insights.append(
            ReorderForecastInsight(
                customer_id=cust.id,
                company_name=cust.company_name,
                urgency=urgency,
                days_until_expected_order=days_left,
                predicted_demand_kg=cust.avg_order_kg,
                recommended_action_fa=action,
            )
        )
    insights.sort(key=lambda i: i.days_until_expected_order)
    return insights


@router.post("/imposition-advice", response_model=ImpositionAdvisorResponse)
async def suggest_optimal_imposition(
    payload: ImpositionAdvisorRequest,
    actor: ActorContext = Depends(require_permissions("pricing:calculate")),
) -> ImpositionAdvisorResponse:
    """Evaluates mother roll widths and returns lowest-trim imposition layout."""
    result = calculate_optimal_imposition(
        label_width_mm=payload.label_width_mm,
        label_length_mm=payload.label_length_mm,
        gap_across_mm=payload.gap_across_mm,
        gap_around_mm=payload.gap_around_mm,
        side_trim_total_mm=payload.side_trim_total_mm,
        quantity_labels=payload.quantity_labels,
        color_count=payload.color_count,
        candidate_roll_widths_mm=payload.candidate_roll_widths_mm,
        machine=MachinePricingProfile(
            max_web_width_mm=payload.max_machine_width_mm,
            setup_waste_base_meters=Decimal("80"),
            setup_waste_per_color_meters=Decimal("35"),
            running_waste_pct=Decimal("3.5"),
            hourly_overhead_cost_irr=Decimal("0"),
        ),
        cylinder_circumference_mm=None,
        lamination_waste_pct=Decimal("0"),
        finishing_ops=[],
        is_multi_layer=False,
    )
    return ImpositionAdvisorResponse(
        recommended_roll_width_mm=result.chosen_roll_width_mm,
        across_count=result.across_count,
        trim_waste_pct=result.trim_waste_pct,
        gross_linear_meters=result.gross_linear_meters,
        summary_fa=(
            f"عرض رول مادر {result.chosen_roll_width_mm} میلی‌متر با چیدمان "
            f"{result.across_count} ردیف در عرض و کمترین ضایعات کناره ({result.trim_waste_pct}%) پیشنهاد می‌شود."
        ),
    )


@router.post("/chat", response_model=AIChatResponse)
async def chat_with_copilot(
    payload: AIChatRequest,
    actor: ActorContext = Depends(require_permissions("ai:copilot")),
    db: AsyncSession = Depends(get_db),
) -> AIChatResponse:
    """Industrial AI Copilot responding to shop-floor telemetry, OEE, remnant matching, costing, and credit queries."""
    return await process_ai_copilot_chat(
        db=db,
        tenant_id=actor.tenant_id,
        actor=actor,
        request=payload,
    )


@router.get("/diagnostics/anomalies", response_model=list[FactoryAnomalyItem])
async def get_factory_anomalies(
    actor: ActorContext = Depends(require_permissions("ai:copilot")),
    db: AsyncSession = Depends(get_db),
) -> list[FactoryAnomalyItem]:
    """Automated operational diagnostic scanner detecting anomalies across maintenance, quality, inventory, schedule, and finance."""
    return await analyze_factory_anomalies(db=db, tenant_id=actor.tenant_id)


@router.get("/executive-brief", response_model=ExecutiveBriefResponse)
async def get_executive_brief(
    actor: ActorContext = Depends(require_permissions("ai:copilot")),
    db: AsyncSession = Depends(get_db),
) -> ExecutiveBriefResponse:
    """Factory health score (0-100), operational OEE summaries, bottleneck radar, and strategic executive advice."""
    return await generate_executive_brief(db=db, tenant_id=actor.tenant_id)

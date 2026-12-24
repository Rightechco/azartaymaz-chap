from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from app.modules.crm.models import Customer, Lead


def calculate_lead_score(
    *,
    monthly_consumption_kg: Decimal | None,
    monthly_print_run: int | None,
    packaging_machine_type: str | None,
    current_competitors: str | None,
) -> int:
    """Deterministic B2B lead qualification score (0-100) from Step 1 fields."""
    score = 10  # base capture
    if packaging_machine_type:
        score += 20
    if current_competitors:
        score += 15
    if monthly_consumption_kg is not None:
        if monthly_consumption_kg >= Decimal("5000"):
            score += 35
        elif monthly_consumption_kg >= Decimal("1000"):
            score += 25
        elif monthly_consumption_kg > Decimal("0"):
            score += 15
    if monthly_print_run is not None and monthly_print_run > 0:
        score += 20 if monthly_print_run >= 50_000 else 10
    return min(score, 100)


def evaluate_reorder_alert(
    customer: Customer, now: datetime | None = None
) -> dict[str, object] | None:
    """Trigger re-order alert when customer approaches their consumption cycle end."""
    if not customer.reorder_cycle_days or not customer.last_order_at:
        return None
    ref = now or datetime.now(timezone.utc)
    last_order = customer.last_order_at
    if last_order.tzinfo is None:
        last_order = last_order.replace(tzinfo=timezone.utc)
    days_elapsed = max(0, (ref - last_order).days)
    trigger_day = max(1, customer.reorder_cycle_days - customer.reorder_alert_lead_days)
    if days_elapsed < trigger_day:
        return None

    days_until = customer.reorder_cycle_days - days_elapsed
    if days_until <= 0:
        urgency = "OVERDUE"
    elif days_until <= 7:
        urgency = "HIGH"
    else:
        urgency = "NORMAL"

    return {
        "customer_id": customer.id,
        "company_name": customer.company_name,
        "assigned_sales_user_id": customer.assigned_sales_user_id,
        "reorder_cycle_days": customer.reorder_cycle_days,
        "days_since_last_order": days_elapsed,
        "days_until_expected_order": days_until,
        "avg_order_kg": customer.avg_order_kg,
        "urgency": urgency,
    }


def can_qualify_to_opportunity(lead: Lead) -> bool:
    return bool(
        lead.packaging_machine_type
        and (lead.monthly_consumption_kg is not None or lead.monthly_print_run is not None)
    )

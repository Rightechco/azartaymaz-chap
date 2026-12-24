from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP

from app.modules.pricing.schemas import (
    FinishingOp,
    ImpositionResult,
    InternalCostBreakdown,
    PricingQuoteResult,
)

THOUSAND = Decimal("1000")
HUNDRED = Decimal("100")

_FINISHING_COST_PER_M2_IRR: dict[FinishingOp, Decimal] = {
    FinishingOp.UV_SPOT: Decimal("35000"),
    FinishingOp.LAMINATION: Decimal("45000"),
    FinishingOp.HOT_FOIL: Decimal("75000"),
    FinishingOp.MATTE_VARNISH: Decimal("25000"),
}


def q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def q3(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def compute_layer_weight_kg(
    area_m2: Decimal, thickness_um: Decimal, density_g_cm3: Decimal
) -> Decimal:
    """Exact Step 3 formula: Weight (kg) = Area (m^2) * Thickness (um) * Density (g/cm^3) / 1000."""
    return (area_m2 * thickness_um * density_g_cm3) / THOUSAND


@dataclass(frozen=True)
class ResolvedLayer:
    name: str
    thickness_um: Decimal
    density_g_cm3: Decimal
    cost_per_kg_irr: Decimal


@dataclass(frozen=True)
class MachinePricingProfile:
    max_web_width_mm: int
    setup_waste_base_meters: Decimal
    setup_waste_per_color_meters: Decimal
    running_waste_pct: Decimal
    hourly_overhead_cost_irr: Decimal
    estimated_speed_m_per_hour: Decimal = Decimal("3600")


def calculate_optimal_imposition(
    *,
    label_width_mm: Decimal,
    label_length_mm: Decimal,
    gap_across_mm: Decimal,
    gap_around_mm: Decimal,
    side_trim_total_mm: Decimal,
    quantity_labels: int,
    color_count: int,
    candidate_roll_widths_mm: list[int],
    machine: MachinePricingProfile,
    cylinder_circumference_mm: Decimal | None,
    lamination_waste_pct: Decimal,
    finishing_ops: list[FinishingOp],
    is_multi_layer: bool,
) -> ImpositionResult:
    """Find optimal mother roll width maximizing Across fit and minimizing trim waste."""
    best: tuple[Decimal, int, int, Decimal] | None = None  # (trim_pct, -across, roll_w, used_w)
    for raw_width in sorted(set(candidate_roll_widths_mm)):
        if raw_width > machine.max_web_width_mm:
            continue
        usable = Decimal(raw_width) - side_trim_total_mm
        if usable < label_width_mm:
            continue
        unit_across = label_width_mm + gap_across_mm
        across = int(((usable + gap_across_mm) / unit_across).to_integral_value(rounding="ROUND_FLOOR"))
        if across < 1:
            continue
        used_width = Decimal(across) * label_width_mm + Decimal(across - 1) * gap_across_mm
        trim_pct = ((Decimal(raw_width) - used_width) / Decimal(raw_width)) * HUNDRED
        candidate_key = (trim_pct, -across, raw_width, used_width)
        if best is None or candidate_key < best:
            best = candidate_key

    if best is None:
        raise ValueError(
            "No candidate mother roll width fits the label width within machine web limits."
        )

    trim_waste_pct, neg_across, chosen_roll_width_mm, used_web_width_mm = best
    across_count = -neg_across

    around_count: int | None = None
    unit_around = label_length_mm + gap_around_mm
    if cylinder_circumference_mm is not None:
        around_count = int(
            (cylinder_circumference_mm / unit_around).to_integral_value(rounding="ROUND_FLOOR")
        )
        if around_count < 1:
            raise ValueError("Cylinder circumference is smaller than a single label repeat.")
        repeat_pitch_mm = cylinder_circumference_mm / Decimal(around_count)
    else:
        repeat_pitch_mm = unit_around

    rows_needed = int(
        (Decimal(quantity_labels) / Decimal(across_count)).to_integral_value(
            rounding=ROUND_CEILING
        )
    )
    net_linear_meters = Decimal(rows_needed) * (repeat_pitch_mm / THOUSAND)

    setup_waste_meters = machine.setup_waste_base_meters + (
        Decimal(color_count) * machine.setup_waste_per_color_meters
    )
    total_running_waste_pct = machine.running_waste_pct
    if is_multi_layer or FinishingOp.LAMINATION in finishing_ops:
        total_running_waste_pct += lamination_waste_pct
    if FinishingOp.HOT_FOIL in finishing_ops or FinishingOp.UV_SPOT in finishing_ops:
        total_running_waste_pct += Decimal("1.5")

    running_waste_meters = net_linear_meters * (total_running_waste_pct / HUNDRED)
    gross_linear_meters = net_linear_meters + running_waste_meters + setup_waste_meters

    finished_net_area_m2 = (used_web_width_mm / THOUSAND) * net_linear_meters
    gross_consumed_area_m2 = (Decimal(chosen_roll_width_mm) / THOUSAND) * gross_linear_meters

    return ImpositionResult(
        chosen_roll_width_mm=chosen_roll_width_mm,
        across_count=across_count,
        around_count=around_count,
        used_web_width_mm=q2(used_web_width_mm),
        trim_waste_pct=q2(trim_waste_pct),
        repeat_pitch_mm=q2(repeat_pitch_mm),
        net_linear_meters=q2(net_linear_meters),
        setup_waste_meters=q2(setup_waste_meters),
        running_waste_meters=q2(running_waste_meters),
        gross_linear_meters=q2(gross_linear_meters),
        finished_net_area_m2=q2(finished_net_area_m2),
        gross_consumed_area_m2=q2(gross_consumed_area_m2),
    )


def calculate_proforma_pricing(
    *,
    layers: list[ResolvedLayer],
    label_width_mm: Decimal,
    label_length_mm: Decimal,
    gap_across_mm: Decimal,
    gap_around_mm: Decimal,
    side_trim_total_mm: Decimal,
    quantity_labels: int,
    color_count: int,
    candidate_roll_widths_mm: list[int],
    machine: MachinePricingProfile,
    cylinder_circumference_mm: Decimal | None,
    finishing_ops: list[FinishingOp],
    lamination_waste_pct: Decimal,
    tooling_amortization_irr: Decimal,
    profit_margin_pct: Decimal,
    vat_rate_pct: Decimal,
    is_official_vat: bool,
    include_internal_cost: bool,
) -> PricingQuoteResult:
    """Compute imposition, dual UOM weight, waste-adjusted pricing, and RBAC-safe output."""
    imposition = calculate_optimal_imposition(
        label_width_mm=label_width_mm,
        label_length_mm=label_length_mm,
        gap_across_mm=gap_across_mm,
        gap_around_mm=gap_around_mm,
        side_trim_total_mm=side_trim_total_mm,
        quantity_labels=quantity_labels,
        color_count=color_count,
        candidate_roll_widths_mm=candidate_roll_widths_mm,
        machine=machine,
        cylinder_circumference_mm=cylinder_circumference_mm,
        lamination_waste_pct=lamination_waste_pct,
        finishing_ops=finishing_ops,
        is_multi_layer=len(layers) > 1,
    )

    finished_net_weight_kg = Decimal("0")
    gross_consumed_weight_kg = Decimal("0")
    film_cost_irr = Decimal("0")

    for layer in layers:
        layer_net_kg = compute_layer_weight_kg(
            imposition.finished_net_area_m2, layer.thickness_um, layer.density_g_cm3
        )
        layer_gross_kg = compute_layer_weight_kg(
            imposition.gross_consumed_area_m2, layer.thickness_um, layer.density_g_cm3
        )
        finished_net_weight_kg += layer_net_kg
        gross_consumed_weight_kg += layer_gross_kg
        film_cost_irr += layer_gross_kg * layer.cost_per_kg_irr

    # Ink & solvent usage scales with print colors and gross web area
    ink_solvent_cost_irr = (
        imposition.gross_consumed_area_m2 * Decimal(color_count) * Decimal("22000")
    )
    finishing_cost_irr = sum(
        (imposition.gross_consumed_area_m2 * _FINISHING_COST_PER_M2_IRR[op] for op in finishing_ops),
        start=Decimal("0"),
    )
    machine_hours = imposition.gross_linear_meters / machine.estimated_speed_m_per_hour
    machine_overhead_irr = machine_hours * machine.hourly_overhead_cost_irr

    total_factory_cost_irr = (
        film_cost_irr
        + ink_solvent_cost_irr
        + finishing_cost_irr
        + machine_overhead_irr
        + tooling_amortization_irr
    )
    profit_amount_irr = total_factory_cost_irr * (profit_margin_pct / HUNDRED)
    subtotal_irr = total_factory_cost_irr + profit_amount_irr

    vat_irr = subtotal_irr * (vat_rate_pct / HUNDRED) if is_official_vat else Decimal("0")
    grand_total_irr = subtotal_irr + vat_irr

    unit_price_per_kg_irr = (
        subtotal_irr / finished_net_weight_kg
        if finished_net_weight_kg > 0
        else Decimal("0")
    )
    unit_price_per_label_irr = subtotal_irr / Decimal(quantity_labels)
    unit_price_per_meter_irr = (
        subtotal_irr / imposition.net_linear_meters
        if imposition.net_linear_meters > 0
        else Decimal("0")
    )

    internal_cost = (
        InternalCostBreakdown(
            film_cost_irr=q2(film_cost_irr),
            ink_solvent_cost_irr=q2(ink_solvent_cost_irr),
            finishing_cost_irr=q2(finishing_cost_irr),
            machine_overhead_irr=q2(machine_overhead_irr),
            tooling_amortization_irr=q2(tooling_amortization_irr),
            total_factory_cost_irr=q2(total_factory_cost_irr),
            profit_margin_pct=q2(profit_margin_pct),
            profit_amount_irr=q2(profit_amount_irr),
        )
        if include_internal_cost
        else None
    )

    return PricingQuoteResult(
        imposition=imposition,
        finished_net_weight_kg=q3(finished_net_weight_kg),
        gross_consumed_weight_kg=q3(gross_consumed_weight_kg),
        unit_price_per_kg_irr=q2(unit_price_per_kg_irr),
        unit_price_per_label_irr=q2(unit_price_per_label_irr),
        unit_price_per_meter_irr=q2(unit_price_per_meter_irr),
        subtotal_irr=q2(subtotal_irr),
        vat_irr=q2(vat_irr),
        grand_total_irr=q2(grand_total_irr),
        internal_cost=internal_cost,
    )

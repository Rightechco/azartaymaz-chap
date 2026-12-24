from __future__ import annotations

from decimal import Decimal

from app.modules.pricing.calculator import (
    MachinePricingProfile,
    ResolvedLayer,
    calculate_proforma_pricing,
    compute_layer_weight_kg,
)
from app.modules.pricing.schemas import FinishingOp


def test_exact_dual_uom_weight_formula() -> None:
    """Verify Weight (kg) = Area (m^2) * Thickness (um) * Density (g/cm^3) / 1000."""
    area = Decimal("1000")
    bopp_kg = compute_layer_weight_kg(area, Decimal("20"), Decimal("0.905"))
    cpp_kg = compute_layer_weight_kg(area, Decimal("25"), Decimal("0.900"))
    assert bopp_kg == Decimal("18.1")
    assert cpp_kg == Decimal("22.5")
    assert bopp_kg + cpp_kg == Decimal("40.6")


def test_short_run_setup_waste_increases_unit_price() -> None:
    """Low print run amortizes setup waste so unit price is higher than high run."""
    layers = [
        ResolvedLayer("BOPP 20 mic", Decimal("20"), Decimal("0.905"), Decimal("1850000")),
        ResolvedLayer("CPP 25 mic", Decimal("25"), Decimal("0.900"), Decimal("1750000")),
    ]
    machine = MachinePricingProfile(
        max_web_width_mm=1200,
        setup_waste_base_meters=Decimal("100"),
        setup_waste_per_color_meters=Decimal("40"),
        running_waste_pct=Decimal("3.5"),
        hourly_overhead_cost_irr=Decimal("3000000"),
    )

    short_run = calculate_proforma_pricing(
        layers=layers,
        label_width_mm=Decimal("95"),
        label_length_mm=Decimal("120"),
        gap_across_mm=Decimal("3"),
        gap_around_mm=Decimal("3"),
        side_trim_total_mm=Decimal("20"),
        quantity_labels=5_000,
        color_count=6,
        candidate_roll_widths_mm=[600, 800, 1000],
        machine=machine,
        cylinder_circumference_mm=Decimal("492"),
        finishing_ops=[FinishingOp.LAMINATION],
        lamination_waste_pct=Decimal("2.0"),
        tooling_amortization_irr=Decimal("0"),
        profit_margin_pct=Decimal("20"),
        vat_rate_pct=Decimal("10"),
        is_official_vat=True,
        include_internal_cost=True,
    )

    long_run = calculate_proforma_pricing(
        layers=layers,
        label_width_mm=Decimal("95"),
        label_length_mm=Decimal("120"),
        gap_across_mm=Decimal("3"),
        gap_around_mm=Decimal("3"),
        side_trim_total_mm=Decimal("20"),
        quantity_labels=500_000,
        color_count=6,
        candidate_roll_widths_mm=[600, 800, 1000],
        machine=machine,
        cylinder_circumference_mm=Decimal("492"),
        finishing_ops=[FinishingOp.LAMINATION],
        lamination_waste_pct=Decimal("2.0"),
        tooling_amortization_irr=Decimal("0"),
        profit_margin_pct=Decimal("20"),
        vat_rate_pct=Decimal("10"),
        is_official_vat=True,
        include_internal_cost=True,
    )

    assert short_run.imposition.across_count >= 1
    assert short_run.imposition.around_count == 4
    assert short_run.unit_price_per_label_irr > long_run.unit_price_per_label_irr
    assert short_run.unit_price_per_kg_irr > long_run.unit_price_per_kg_irr
    assert short_run.internal_cost is not None
    assert short_run.vat_irr == (short_run.subtotal_irr * Decimal("0.10")).quantize(
        Decimal("0.01")
    )

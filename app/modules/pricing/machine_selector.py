from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
from typing import Any


def _q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _q3(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


AZAR_TAIMAZ_MACHINES_CATALOG: list[dict[str, Any]] = [
    {
        "code": "NILPETER-FA4",
        "name": "دستگاه نیل‌پتر (NILPETER-FA4) ۹ رنگ",
        "machine_type": "FLEXO_PRESS",
        "max_web_width_mm": 340,
        "color_stations": 9,
        "setup_waste_base_meters": Decimal("0"),
        "setup_waste_per_color_meters": Decimal("0"),
        "running_waste_pct": Decimal("6.0"),
        "hourly_overhead_cost_irr": Decimal("4500000"),
        "cylinder_specs": [
            {"teeth": 104, "qty": 9, "circumference_mm": 330.2, "distortion_pct": -8.75},
            {"teeth": 112, "qty": 9, "circumference_mm": 355.6, "distortion_pct": -8.75},
            {"teeth": 116, "qty": 9, "circumference_mm": 368.3, "distortion_pct": -8.75},
            {"teeth": 120, "qty": 9, "circumference_mm": 381.0, "distortion_pct": -8.75},
            {"teeth": 126, "qty": 9, "circumference_mm": 400.5, "distortion_pct": -5.5},
            {"teeth": 132, "qty": 9, "circumference_mm": 419.1, "distortion_pct": -8.75},
            {"teeth": 140, "qty": 9, "circumference_mm": 444.5, "distortion_pct": -8.75},
            {"teeth": 149, "qty": 9, "circumference_mm": 473.075, "distortion_pct": -8.75},
            {"teeth": 158, "qty": 9, "circumference_mm": 501.65, "distortion_pct": -8.75},
            {"teeth": 178, "qty": 9, "circumference_mm": 565.15, "distortion_pct": -8.75},
        ],
    },
    {
        "code": "ZBS-PERPENDICULAR-10UNIT",
        "name": "دستگاه زد بی اس (ZBS-PERPENDICULAR-10UNIT) ۱۰ یونیت",
        "machine_type": "FLEXO_PRESS",
        "max_web_width_mm": 285,
        "color_stations": 10,
        "setup_waste_base_meters": Decimal("0"),
        "setup_waste_per_color_meters": Decimal("0"),
        "running_waste_pct": Decimal("5.0"),
        "hourly_overhead_cost_irr": Decimal("4200000"),
        "cylinder_specs": [
            {"teeth": 60, "qty": 10, "circumference_mm": 190.5, "distortion_pct": -5.9817},
            {"teeth": 62, "qty": 7, "circumference_mm": 196.85, "distortion_pct": -5.98424},
            {"teeth": 68, "qty": 9, "circumference_mm": 215.9, "distortion_pct": -5.98043},
            {"teeth": 70, "qty": 7, "circumference_mm": 222.25, "distortion_pct": -5.978525},
            {"teeth": 75, "qty": 8, "circumference_mm": 238.125, "distortion_pct": -5.9769375},
            {"teeth": 78, "qty": 10, "circumference_mm": 247.65, "distortion_pct": -5.99313},
            {"teeth": 80, "qty": 10, "circumference_mm": 254.0, "distortion_pct": -5.9944},
            {"teeth": 88, "qty": 10, "circumference_mm": 279.4, "distortion_pct": -5.97916},
            {"teeth": 90, "qty": 10, "circumference_mm": 285.75, "distortion_pct": -6.00075},
            {"teeth": 98, "qty": 10, "circumference_mm": 311.15, "distortion_pct": -5.97408},
            {"teeth": 104, "qty": 10, "circumference_mm": 330.2, "distortion_pct": -5.97662},
        ],
    },
    {
        "code": "TESFLEX-LATERAL-6UNIT",
        "name": "دستگاه تس‌فلکس (TESFLEX-LATERAL-6UNIT) ۶ یونیت",
        "machine_type": "FLEXO_PRESS",
        "max_web_width_mm": 285,
        "color_stations": 6,
        "setup_waste_base_meters": Decimal("0"),
        "setup_waste_per_color_meters": Decimal("0"),
        "running_waste_pct": Decimal("5.0"),
        "hourly_overhead_cost_irr": Decimal("3500000"),
        "cylinder_specs": [
            {"teeth": 60, "qty": 1, "circumference_mm": 190.5, "distortion_pct": 3.5},
            {"teeth": 68, "qty": 6, "circumference_mm": 215.9, "distortion_pct": -5.4},
            {"teeth": 79, "qty": 6, "circumference_mm": 251.0, "distortion_pct": -4.6},
            {"teeth": 94, "qty": 6, "circumference_mm": 349.25, "distortion_pct": -6.07},
            {"teeth": 98, "qty": 6, "circumference_mm": 311.15, "distortion_pct": -6.4},
            {"teeth": 110, "qty": 6, "circumference_mm": 349.25, "distortion_pct": -6.5},
        ],
    },
    {
        "code": "HONTEC-460-10UNIT",
        "name": "دستگاه هانتک (HONTEC-460-10UNIT) ۱۰ رنگ",
        "machine_type": "FLEXO_PRESS",
        "max_web_width_mm": 460,
        "color_stations": 10,
        "setup_waste_base_meters": Decimal("0"),
        "setup_waste_per_color_meters": Decimal("0"),
        "running_waste_pct": Decimal("5.0"),
        "hourly_overhead_cost_irr": Decimal("4600000"),
        "cylinder_specs": [
            {"teeth": 64, "qty": 10, "circumference_mm": 203.2, "distortion_pct": -5.98},
            {"teeth": 71, "qty": 10, "circumference_mm": 225.425, "distortion_pct": -5.98},
            {"teeth": 78, "qty": 10, "circumference_mm": 247.65, "distortion_pct": -5.98},
            {"teeth": 84, "qty": 10, "circumference_mm": 266.7, "distortion_pct": -5.98},
            {"teeth": 90, "qty": 10, "circumference_mm": 285.75, "distortion_pct": -5.98},
            {"teeth": 93, "qty": 10, "circumference_mm": 295.275, "distortion_pct": -5.98},
            {"teeth": 98, "qty": 10, "circumference_mm": 311.15, "distortion_pct": -5.98},
            {"teeth": 104, "qty": 10, "circumference_mm": 330.2, "distortion_pct": -5.98},
            {"teeth": 109, "qty": 10, "circumference_mm": 346.075, "distortion_pct": -5.98},
            {"teeth": 116, "qty": 10, "circumference_mm": 368.3, "distortion_pct": -5.98},
            {"teeth": 120, "qty": 10, "circumference_mm": 381.0, "distortion_pct": -5.98},
            {"teeth": 122, "qty": 10, "circumference_mm": 387.35, "distortion_pct": -5.98},
            {"teeth": 140, "qty": 10, "circumference_mm": 444.5, "distortion_pct": -5.98},
        ],
    },
]

STANDARD_SLITTING_WIDTHS_MM = [170, 204, 255, 340]
DEFAULT_CANDIDATE_WEB_WIDTHS_MM = [170, 204, 255, 285, 340]


@dataclass
class MachineCutOption:
    machine_code: str
    machine_name: str
    color_stations: int
    max_web_width_mm: int
    cylinder_teeth: int
    cylinder_qty_available: int
    cylinder_circumference_mm: Decimal
    distortion_pct: Decimal
    around_count: int
    across_count: int
    labels_per_revolution: int
    chosen_web_width_mm: int
    actual_gap_around_mm: Decimal
    around_waste_mm: Decimal
    around_waste_pct: Decimal
    trim_waste_pct: Decimal
    combined_waste_score_pct: Decimal
    labels_per_1000m: int
    net_linear_meters: Decimal
    setup_waste_meters: Decimal
    running_waste_meters: Decimal
    gross_linear_meters: Decimal
    net_area_m2: Decimal
    gross_area_m2: Decimal
    raw_rolls_needed_exact: Decimal
    raw_rolls_needed_ceil: int
    finished_rolls_count: int
    color_feasible: bool
    selection_reason_fa: str


def recommend_machine_and_material(
    *,
    label_width_mm: Decimal,
    label_length_mm: Decimal,
    quantity_labels: int,
    gap_across_mm: Decimal = Decimal("3"),
    gap_around_mm: Decimal = Decimal("3"),
    side_trim_total_mm: Decimal = Decimal("10"),
    color_count: int = 4,
    labels_per_roll: int = 1000,
    raw_roll_length_meters: Decimal = Decimal("1000"),
    candidate_web_widths_mm: list[int] | None = None,
    machines: list[dict[str, Any]] | None = None,
) -> tuple[MachineCutOption, list[MachineCutOption]]:
    """
    Evaluates all machines and their cylinder inventories to pick the machine + cylinder
    with the closest cut (minimum around waste & side trim waste) and computes exact
    material length (m), area (m2), and raw/finished roll counts.
    """
    widths = sorted(set(candidate_web_widths_mm or DEFAULT_CANDIDATE_WEB_WIDTHS_MM))
    machine_pool = machines if machines else AZAR_TAIMAZ_MACHINES_CATALOG
    if gap_across_mm < Decimal("3") or gap_around_mm < Decimal("3"):
        raise ValueError("فاصله بین دو لیبل در طول سیلندر و عرض کاغذ نباید کمتر از ۳ میلی‌متر باشد.")
    unit_around = label_length_mm + gap_around_mm
    unit_across = label_width_mm + gap_across_mm
    thousand = Decimal("1000")
    hundred = Decimal("100")

    candidates: list[tuple[tuple[int, Decimal, Decimal, Decimal], MachineCutOption]] = []

    for m in machine_pool:
        cylinders = m.get("cylinder_specs") or []
        if not cylinders:
            continue
        m_code = str(m["code"]).upper()
        is_nilpeter = "NILPETER" in m_code
        is_hontec = "HONTEC" in m_code
        # Enforce max paper widths: Nilpeter 340mm, Hontec 460mm, Tesflex/ZBS 285mm
        if is_nilpeter:
            max_web = 340
        elif is_hontec:
            max_web = int(m.get("max_web_width_mm", 460))
        else:
            max_web = min(int(m["max_web_width_mm"]), 285)
        color_stations = int(m["color_stations"])
        # All waste (setup + errors + running) is unified in running_waste_pct per machine
        running_waste_pct = Decimal(str(m.get("running_waste_pct", 6.0 if is_nilpeter else 5.0)))

        # Paper width calculation formula from handwritten sheet:
        # (single_width + 3mm) * max_across  (+8mm for Nilpeter)
        # Snap to standard slitting widths [170, 204, 255, 340] if within 1cm (10mm).
        nilpeter_extra = Decimal("8") if is_nilpeter else Decimal("0")
        best_web: tuple[int, int, Decimal, int] | None = None  # (-across, not_std, trim_pct, chosen_w)

        if candidate_web_widths_mm:
            # Manual web width override selected by user (with -1mm tolerance against (width+gap)*across + nilpeter_extra)
            for raw_w in sorted(set(candidate_web_widths_mm)):
                if raw_w > max_web:
                    continue
                usable = Decimal(raw_w) - nilpeter_extra
                if usable < unit_across - Decimal("1"):
                    continue
                across = int(((usable + Decimal("1")) / unit_across).to_integral_value(rounding=ROUND_FLOOR))
                if across < 1:
                    continue
                needed_w = Decimal(across) * unit_across + nilpeter_extra
                if Decimal(raw_w) < needed_w - Decimal("1"):
                    continue
                used_w = Decimal(across) * label_width_mm + Decimal(max(0, across - 1)) * gap_across_mm
                trim_pct = max(Decimal("0"), ((Decimal(raw_w) - used_w) / Decimal(raw_w)) * hundred)
                not_std = 0 if raw_w in STANDARD_SLITTING_WIDTHS_MM else 1
                key = (-across, not_std, trim_pct, raw_w)
                if best_web is None or key < best_web:
                    best_web = key
        else:
            max_possible_across = int(((Decimal(max_web) + Decimal("1")) / unit_across).to_integral_value(rounding=ROUND_FLOOR)) + 1
            for across in range(1, max(2, max_possible_across + 1)):
                calc_w = unit_across * Decimal(across) + nilpeter_extra
                if calc_w - Decimal("1") > Decimal(max_web):
                    continue

                # Check if within 10mm (1cm) of a standard slitting width (170, 204, 255, 340), allowing -1mm tolerance
                snapped_std: int | None = None
                best_diff = Decimal("999")
                for sw in STANDARD_SLITTING_WIDTHS_MM:
                    if sw > max_web:
                        continue
                    diff = abs(Decimal(sw) - calc_w)
                    if diff <= Decimal("10") and Decimal(sw) >= calc_w - Decimal("1"):
                        if diff < best_diff:
                            best_diff = diff
                            snapped_std = sw

                chosen_w = (
                    snapped_std
                    if snapped_std is not None
                    else min(max_web, int(calc_w.to_integral_value(rounding=ROUND_CEILING)))
                )
                if chosen_w > max_web:
                    continue
                used_w = Decimal(across) * label_width_mm + Decimal(max(0, across - 1)) * gap_across_mm
                trim_pct = max(Decimal("0"), ((Decimal(chosen_w) - used_w) / Decimal(chosen_w)) * hundred)
                not_std = 0 if snapped_std is not None else 1
                key = (-across, not_std, trim_pct, chosen_w)
                if best_web is None or key < best_web:
                    best_web = key

        if best_web is None:
            continue

        neg_across, _not_std, trim_waste_pct, chosen_web_width_mm = best_web
        across_count = -neg_across

        for cyl in cylinders:
            circ = Decimal(str(cyl["circumference_mm"]))
            teeth = int(cyl["teeth"])
            qty_avail = int(cyl["qty"])
            distortion = Decimal(str(cyl["distortion_pct"]))

            # Cylinder length can be calculated with up to 3mm less tolerance
            around_count = int((circ / label_length_mm).to_integral_value(rounding=ROUND_FLOOR))
            if around_count < 1:
                continue

            effective_pitch_mm = circ / Decimal(around_count)
            actual_gap_around_mm = effective_pitch_mm - label_length_mm
            # Allow up to 3mm less (i.e. actual_gap >= 0 instead of strictly >= 3)
            if actual_gap_around_mm < Decimal("0"):
                continue

            used_around = Decimal(around_count) * unit_around
            around_waste_mm = max(Decimal("0"), circ - used_around)
            around_waste_pct = (around_waste_mm / circ) * hundred

            # Formula from handwritten sheet:
            # ((1000 / cylinder_m) * (around * across)) - waste%
            labels_per_1000m_gross = (thousand / (circ / thousand)) * Decimal(around_count * across_count)
            labels_per_1000m = int(
                (labels_per_1000m_gross * (Decimal("1") - (running_waste_pct / hundred))).to_integral_value(
                    rounding=ROUND_FLOOR
                )
            )

            rows_needed = int(
                (Decimal(quantity_labels) / Decimal(across_count)).to_integral_value(rounding=ROUND_CEILING)
            )
            net_linear_meters = Decimal(rows_needed) * (effective_pitch_mm / thousand)
            setup_waste_meters = Decimal("0")
            running_waste_meters = net_linear_meters * (running_waste_pct / hundred)
            gross_linear_meters = net_linear_meters + running_waste_meters

            web_m = Decimal(chosen_web_width_mm) / thousand
            net_area_m2 = net_linear_meters * web_m
            gross_area_m2 = gross_linear_meters * web_m

            raw_rolls_exact = gross_linear_meters / raw_roll_length_meters
            raw_rolls_ceil = int(raw_rolls_exact.to_integral_value(rounding=ROUND_CEILING))
            finished_rolls = int(
                (Decimal(quantity_labels) / Decimal(labels_per_roll)).to_integral_value(rounding=ROUND_CEILING)
            )

            color_feasible = (color_stations >= color_count) and (qty_avail >= color_count)
            combined_score = around_waste_pct + (trim_waste_pct * Decimal("0.35"))

            reason = (
                f"برش بهینه با سیلندر {teeth} دنده ({_q2(circ)} میلی‌متر) در {around_count} ردیف طولی و "
                f"{across_count} ردیف عرضی (عرض رول {chosen_web_width_mm}mm)؛ "
                f"اختلاف برش دور سیلندر فقط {_q2(around_waste_mm)} میلی‌متر ({_q2(around_waste_pct)}٪)."
            )

            opt = MachineCutOption(
                machine_code=str(m["code"]),
                machine_name=str(m["name"]),
                color_stations=color_stations,
                max_web_width_mm=max_web,
                cylinder_teeth=teeth,
                cylinder_qty_available=qty_avail,
                cylinder_circumference_mm=_q3(circ),
                distortion_pct=distortion,
                around_count=around_count,
                across_count=across_count,
                labels_per_revolution=around_count * across_count,
                chosen_web_width_mm=chosen_web_width_mm,
                actual_gap_around_mm=_q2(actual_gap_around_mm),
                around_waste_mm=_q2(around_waste_mm),
                around_waste_pct=_q2(around_waste_pct),
                trim_waste_pct=_q2(trim_waste_pct),
                combined_waste_score_pct=_q2(combined_score),
                labels_per_1000m=labels_per_1000m,
                net_linear_meters=_q2(net_linear_meters),
                setup_waste_meters=_q2(setup_waste_meters),
                running_waste_meters=_q2(running_waste_meters),
                gross_linear_meters=_q2(gross_linear_meters),
                net_area_m2=_q2(net_area_m2),
                gross_area_m2=_q2(gross_area_m2),
                raw_rolls_needed_exact=_q2(raw_rolls_exact),
                raw_rolls_needed_ceil=raw_rolls_ceil,
                finished_rolls_count=finished_rolls,
                color_feasible=color_feasible,
                selection_reason_fa=reason,
            )

            sort_key = (
                0 if color_feasible else 1,
                _q2(abs(actual_gap_around_mm - Decimal("3"))),
                _q2(around_waste_pct),
                _q2(gross_linear_meters),
                _q2(combined_score),
            )
            candidates.append((sort_key, opt))

    if not candidates:
        raise ValueError(
            "هیچ سیلندر یا دستگاهی با ابعاد لیبل واردشده تطابق ندارد. لطفاً ابعاد لیبل یا عرض رول را بررسی کنید."
        )

    candidates.sort(key=lambda item: item[0])
    best = candidates[0][1]

    # Pick top unique-machine or top overall alternatives (up to 6)
    alternatives = [item[1] for item in candidates[1:7]]
    return best, alternatives

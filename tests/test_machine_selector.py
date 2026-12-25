from __future__ import annotations

from decimal import Decimal
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.demo_seed import DEMO_PASSWORD, seed_demo_factory
from tests.test_saas_rbac_and_flow import _login


@pytest.mark.asyncio
async def test_azar_taimaz_three_machines_and_smart_cut_selector(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await seed_demo_factory(db_session)
    sales = await _login(client, "alborz-pack", "sales@alborz.ir", DEMO_PASSWORD)
    hdr = {"Authorization": f"Bearer {sales['access_token']}"}

    # 1. Verify the 3 machines are listed with their exact cylinder inventories
    res_m = await client.get("/api/v1/internal/master-data/machines", headers=hdr)
    assert res_m.status_code == 200
    machines = {m["code"]: m for m in res_m.json()}
    assert "NILPETER-FA4" in machines
    assert "ZBS-PERPENDICULAR-10UNIT" in machines
    assert "TESFLEX-LATERAL-6UNIT" in machines
    assert "HONTEC-460-10UNIT" in machines
    assert len(machines["NILPETER-FA4"]["cylinder_specs"]) == 10
    assert len(machines["ZBS-PERPENDICULAR-10UNIT"]["cylinder_specs"]) == 11
    assert len(machines["TESFLEX-LATERAL-6UNIT"]["cylinder_specs"]) == 6
    assert len(machines["HONTEC-460-10UNIT"]["cylinder_specs"]) == 13

    # 2. Test smart machine & cylinder recommendation for 50mm x 60.5mm label (50,000 labels)
    # 60.5 + 3 gap = 63.5mm -> 63.5 * 6 = 381.0mm on NILPETER-FA4 120-teeth cylinder (0.00mm waste!)
    res_rec = await client.post(
        "/api/v1/internal/pricing/recommend-machine",
        headers=hdr,
        json={
            "label_width_mm": "50",
            "label_length_mm": "60.5",
            "quantity_labels": 50000,
            "gap_across_mm": "3",
            "gap_around_mm": "3",
            "color_count": 4,
            "labels_per_roll": 1000,
            "raw_roll_length_meters": "1000",
        },
    )
    assert res_rec.status_code == 200, res_rec.text
    data = res_rec.json()
    best = data["best_option"]
    assert best["machine_code"] in {"NILPETER-FA4", "HONTEC-460-10UNIT"}
    assert best["cylinder_teeth"] == 120
    assert Decimal(str(best["cylinder_circumference_mm"])) == Decimal("381.000")
    assert best["around_count"] == 6
    assert Decimal(str(best["around_waste_mm"])) == Decimal("0.00")
    assert Decimal(str(best["gross_linear_meters"])) > Decimal(str(best["net_linear_meters"]))
    assert best["raw_rolls_needed_ceil"] >= 1
    assert best["finished_rolls_count"] == 50
    assert len(data["alternatives"]) >= 3

    # 2b. Test 10-color job -> ZBS-PERPENDICULAR-10UNIT is the only 10-unit press!
    # 104 teeth * 3.175 = 330.2mm -> 330.2 / 4 = 82.55mm (79.55mm length + 3mm gap)
    res_zbs = await client.post(
        "/api/v1/internal/pricing/recommend-machine",
        headers=hdr,
        json={
            "label_width_mm": "45",
            "label_length_mm": "79.55",
            "quantity_labels": 40000,
            "gap_across_mm": "3",
            "gap_around_mm": "3",
            "color_count": 10,
            "labels_per_roll": 1000,
            "raw_roll_length_meters": "1000",
        },
    )
    assert res_zbs.status_code == 200, res_zbs.text
    best_zbs = res_zbs.json()["best_option"]
    assert best_zbs["machine_code"] in {"ZBS-PERPENDICULAR-10UNIT", "HONTEC-460-10UNIT"}
    assert best_zbs["cylinder_teeth"] in {78, 104}
    assert Decimal(str(best_zbs["around_waste_mm"])) == Decimal("0.00")

    # 2c. Test TESFLEX-LATERAL-6UNIT unique cylinder 79 teeth (251.0mm): 122.5mm + 3mm = 125.5 * 2 = 251.0mm
    res_tes = await client.post(
        "/api/v1/internal/pricing/recommend-machine",
        headers=hdr,
        json={
            "label_width_mm": "50",
            "label_length_mm": "122.5",
            "quantity_labels": 30000,
            "gap_across_mm": "3",
            "gap_around_mm": "3",
            "color_count": 6,
            "labels_per_roll": 1000,
            "raw_roll_length_meters": "1000",
        },
    )
    assert res_tes.status_code == 200, res_tes.text
    best_tes = res_tes.json()["best_option"]
    assert best_tes["machine_code"] == "TESFLEX-LATERAL-6UNIT"
    assert best_tes["cylinder_teeth"] == 79
    assert Decimal(str(best_tes["around_waste_mm"])) == Decimal("0.00")

    # 3. Verify gap < 3mm is rejected with 422 (minimum 3mm required between labels)
    res_bad_gap = await client.post(
        "/api/v1/internal/pricing/recommend-machine",
        headers=hdr,
        json={
            "label_width_mm": "50",
            "label_length_mm": "60",
            "quantity_labels": 10000,
            "gap_across_mm": "2.5",
            "gap_around_mm": "3",
        },
    )
    assert res_bad_gap.status_code == 422

    # 4. Verify handwritten sheet example: 100mm label -> 311.15mm (98 teeth) / 3 - 100 = 3.72mm >= 3mm
    res_100 = await client.post(
        "/api/v1/internal/pricing/recommend-machine",
        headers=hdr,
        json={
            "label_width_mm": "40",
            "label_length_mm": "100",
            "quantity_labels": 50000,
            "gap_across_mm": "3",
            "gap_around_mm": "3",
        },
    )
    assert res_100.status_code == 200, res_100.text
    best_100 = res_100.json()["best_option"]
    assert Decimal(str(best_100["actual_gap_around_mm"])) >= Decimal("3.00")
    assert best_100["labels_per_1000m"] > 0

    # 3. Test another size: 70mm x 110mm label -> should pick cylinder near 339mm or 452mm
    res_rec2 = await client.post(
        "/api/v1/internal/pricing/recommend-machine",
        headers=hdr,
        json={
            "label_width_mm": "70",
            "label_length_mm": "110",
            "quantity_labels": 100000,
            "gap_across_mm": "3",
            "gap_around_mm": "3",
            "color_count": 6,
            "labels_per_roll": 2000,
            "raw_roll_length_meters": "1500",
        },
    )
    assert res_rec2.status_code == 200, res_rec2.text
    best2 = res_rec2.json()["best_option"]
    assert best2["finished_rolls_count"] == 50
    assert best2["color_feasible"] is True
    assert Decimal(str(best2["gross_area_m2"])) > 0

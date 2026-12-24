from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.master_data.models import ToolingAsset
from app.modules.mes.models import ProductionStationLog
from tests.test_saas_rbac_and_flow import _login, _onboard_factory


async def test_phase3_warehouse_remnant_mes_fai_curing_lock_scale_and_dispatch(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _onboard_factory(client, "sepahan-pack", "ceo@sepahan.ir")
    ceo = await _login(client, "sepahan-pack", "ceo@sepahan.ir", "StrongPassword123!")
    hdr_ceo = {"Authorization": f"Bearer {ceo['access_token']}"}

    # Create all Phase 3 specialized roles
    role_specs = [
        ("sales@sepahan.ir", "SALES_EXPERT"),
        ("fin@sepahan.ir", "ACCOUNTANT_OFFICIAL"),
        ("finmgr@sepahan.ir", "FINANCE_MANAGER"),
        ("pre@sepahan.ir", "PREPRESS_DESIGNER"),
        ("plan@sepahan.ir", "PRODUCTION_PLANNER"),
        ("wh@sepahan.ir", "WAREHOUSE_KEEPER"),
        ("op@sepahan.ir", "MACHINE_OPERATOR"),
        ("qc@sepahan.ir", "QC_INSPECTOR"),
    ]
    for email, role in role_specs:
        r = await client.post(
            "/api/v1/internal/users",
            headers=hdr_ceo,
            json={
                "email": email,
                "full_name": role,
                "password": "UserPass123!",
                "role_code": role,
            },
        )
        assert r.status_code == 201, r.text

    async def _hdr(email: str) -> dict[str, str]:
        tok = await _login(client, "sepahan-pack", email, "UserPass123!")
        return {"Authorization": f"Bearer {tok['access_token']}"}

    hdr_sales = await _hdr("sales@sepahan.ir")
    hdr_fin = await _hdr("fin@sepahan.ir")
    hdr_finmgr = await _hdr("finmgr@sepahan.ir")
    hdr_pre = await _hdr("pre@sepahan.ir")
    hdr_plan = await _hdr("plan@sepahan.ir")
    hdr_wh = await _hdr("wh@sepahan.ir")
    hdr_op = await _hdr("op@sepahan.ir")
    hdr_qc = await _hdr("qc@sepahan.ir")

    # Master data: Film material, Flexo machine, Customer (unwind #3), Cylinder Tooling
    bopp = (
        await client.post(
            "/api/v1/internal/master-data/materials",
            headers=hdr_ceo,
            json={
                "name": "BOPP 20 Clear",
                "category": "FILM_ROLL",
                "grade": "BOPP",
                "thickness_um": "20",
                "density_g_cm3": "0.905",
                "standard_widths_mm": [800, 1000],
                "unit_cost_irr": "2000000",
                "corona_shelf_life_days": 180,
            },
        )
    ).json()

    machine = (
        await client.post(
            "/api/v1/internal/master-data/machines",
            headers=hdr_ceo,
            json={
                "name": "Flexo Line 1",
                "machine_type": "FLEXO_PRESS",
                "max_web_width_mm": 1000,
                "color_stations": 8,
            },
        )
    ).json()

    cust = (
        await client.post(
            "/api/v1/internal/crm/customers",
            headers=hdr_sales,
            json={
                "company_name": "Secret Brand Foods",
                "contact_name": "Karimi",
                "phone": "09131112233",
                "industry": "FOOD",
                "unwind_direction_standard": 3,
            },
        )
    ).json()

    tool = (
        await client.post(
            "/api/v1/internal/master-data/tooling",
            headers=hdr_pre,
            json={
                "tool_type": "GRAVURE_CYLINDER",
                "name": "Secret Brand Cylinder",
                "customer_id": cust["id"],
                "cylinder_circumference_mm": "480",
                "rated_life_meters": "10000",
                "lifecycle_alert_threshold_pct": "80.00",
            },
        )
    ).json()

    assert (
        await client.post(
            "/api/v1/internal/users",
            headers=hdr_ceo,
            json={
                "email": "b2b@secret.ir",
                "full_name": "Secret Buyer",
                "password": "UserPass123!",
                "role_code": "CUSTOMER_B2B",
                "customer_id": cust["id"],
            },
        )
    ).status_code == 201
    hdr_b2b = await _hdr("b2b@secret.ir")

    # Proforma -> Order -> Pass Phase 2 gates -> Job Card
    pf = (
        await client.post(
            "/api/v1/internal/pricing/proformas",
            headers=hdr_sales,
            json={
                "customer_id": cust["id"],
                "product_title": "BOPP Yogurt Wrap",
                "product_type": "CELLOPHANE_WRAP",
                "layers": [{"material_id": bopp["id"], "name": bopp["name"], "thickness_um": "20", "density_g_cm3": "0.905"}],
                "label_width_mm": "95",
                "label_length_mm": "120",
                "quantity_labels": 50000,
                "color_count": 4,
            },
        )
    ).json()
    order = (
        await client.post(
            "/api/v1/internal/orders",
            headers=hdr_sales,
            json={"proforma_id": pf["id"], "job_type": "REPEAT_JOB", "tooling_id": tool["id"]},
        )
    ).json()
    oid = order["id"]

    await client.post(
        f"/api/v1/internal/orders/{oid}/finance-gate/approve",
        headers=hdr_fin,
        json={"prepayment_amount_irr": "400000000", "prepayment_reference": "PAY-301"},
    )
    await client.patch(
        f"/api/v1/internal/prepress/orders/{oid}/preflight",
        headers=hdr_pre,
        json={"preflight_status": "PASSED", "eyemark_verified": True},
    )
    await client.post(
        f"/api/v1/internal/prepress/orders/{oid}/proof-sheet",
        headers=hdr_pre,
        data={"proof_notes": "Checked"},
    )
    await client.post(
        f"/api/v1/portal/orders/{oid}/proof/sign",
        headers=hdr_b2b,
        json={"signer_full_name": "Karimi", "legal_acknowledgment_accepted": True},
    )
    await client.patch(
        f"/api/v1/internal/prepress/orders/{oid}/tooling",
        headers=hdr_pre,
        json={"tooling_mode": "REPEAT_JOB", "physical_health_verified": True},
    )
    await client.post(f"/api/v1/internal/prepress/orders/{oid}/approve", headers=hdr_pre)

    jc = (
        await client.post(
            f"/api/v1/internal/orders/{oid}/job-cards",
            headers=hdr_plan,
            json={"machine_id": machine["id"]},
        )
    ).json()
    jc_id = jc["id"]

    # Operator RBAC privacy check: schedule MUST NOT expose customer_name!
    aps = await client.get("/api/v1/internal/mes/planning/schedule", headers=hdr_op)
    assert aps.status_code == 200
    assert aps.json()[0]["customer_name"] is None
    assert aps.json()[0]["job_card_number"] == jc["job_card_number"]

    # 1. Warehouse registers a Jumbo Roll & Expired Corona roll
    jumbo = (
        await client.post(
            "/api/v1/internal/warehouse/rolls",
            headers=hdr_wh,
            json={
                "material_id": bopp["id"],
                "width_mm": 1000,
                "length_m": "2000",
                "net_weight_kg": "36.200",
                "supplier_batch_no": "BATCH-2026-A",
                "corona_expiry_date": (date.today() + timedelta(days=90)).isoformat(),
                "warehouse_location": "RACK-1",
            },
        )
    )
    assert jumbo.status_code == 201, jumbo.text
    jumbo_id = jumbo.json()["id"]

    expired = (
        await client.post(
            "/api/v1/internal/warehouse/rolls",
            headers=hdr_wh,
            json={
                "material_id": bopp["id"],
                "width_mm": 1000,
                "length_m": "1000",
                "net_weight_kg": "18.100",
                "supplier_batch_no": "BATCH-OLD",
                "corona_expiry_date": (date.today() - timedelta(days=10)).isoformat(),
            },
        )
    ).json()
    # Expired corona roll cannot be issued normally
    assert (
        await client.post(
            f"/api/v1/internal/warehouse/rolls/{expired['id']}/issue-to-job",
            headers=hdr_wh,
            json={"job_card_id": jc_id},
        )
    ).status_code == 409

    # Issue valid Jumbo roll to JobCard
    issued_roll = await client.post(
        f"/api/v1/internal/warehouse/rolls/{jumbo_id}/issue-to-job",
        headers=hdr_wh,
        json={"job_card_id": jc_id},
    )
    assert issued_roll.status_code == 200
    assert issued_roll.json()["status"] == "ALLOCATED"

    # 2. Ink Kitchen dispense & leftover return
    disp = (
        await client.post(
            f"/api/v1/internal/mes/job-cards/{jc_id}/ink-dispense",
            headers=hdr_op,
            json={
                "component_type": "INK",
                "color_or_grade_name": "Pantone Red 485",
                "pantone_code": "485C",
                "issued_weight_kg": "12.500",
            },
        )
    ).json()
    ret = (
        await client.post(
            f"/api/v1/internal/mes/ink-dispense/{disp['id']}/return",
            headers=hdr_op,
            json={"returned_weight_kg": "4.250"},
        )
    ).json()
    assert ret["net_consumed_weight_kg"] == "8.250"

    # 3. PRINTING station starts -> FAI Gate blocks premature production run!
    print_st = (
        await client.post(
            f"/api/v1/internal/mes/job-cards/{jc_id}/stations/start",
            headers=hdr_op,
            json={"station_type": "PRINTING", "input_roll_id": jumbo_id},
        )
    ).json()
    assert print_st["customer_name"] is None
    assert (
        await client.post(
            f"/api/v1/internal/mes/stations/{print_st['id']}/progress",
            headers=hdr_op,
            json={"produced_meters": "500"},
        )
    ).status_code == 409

    # QC approves FAI -> operator logs 900m run + 100m scrap & downtime -> completes PRINTING
    fai = await client.post(
        f"/api/v1/internal/mes/stations/{print_st['id']}/fai/approve",
        headers=hdr_qc,
        json={"approved": True, "spectro_delta_e": "0.95", "scotch_tape_passed": True},
    )
    assert fai.status_code == 200 and fai.json()["fai_approved"] is True

    prog = await client.post(
        f"/api/v1/internal/mes/stations/{print_st['id']}/progress",
        headers=hdr_op,
        json={
            "produced_meters": "1400",
            "scrap_meters": "80",
            "scrap_weight_kg": "2.400",
            "downtime_minutes": 20,
            "downtime_reason": "FILM_BREAK",
            "complete_station": True,
        },
    )
    assert prog.status_code == 200 and prog.json()["status"] == "COMPLETED"

    # Split roll -> generates REMNANT barcode & deducts tooling life (alert triggered because 10000m rated < used 8500+...)
    split = await client.post(
        f"/api/v1/internal/warehouse/rolls/{jumbo_id}/split-remnant",
        headers=hdr_wh,
        json={"consumed_meters": "1500"},
    )
    assert split.status_code == 200, split.text
    assert split.json()["remnant_roll"]["roll_barcode"].startswith("REM-")
    assert split.json()["remnant_roll"]["remaining_length_m"] == "500.00"

    # Verify suggest-for-job ranks REMNANT roll ahead of any untouched Jumbo!
    sug = await client.get(
        f"/api/v1/internal/warehouse/rolls/suggest-for-job/{jc_id}", headers=hdr_plan
    )
    assert sug.status_code == 200
    assert sug.json()[0]["is_remnant"] is True

    # Verify Cylinder meters accumulated automatically
    tool_row = await db_session.scalar(
        select(ToolingAsset).where(ToolingAsset.id == uuid.UUID(tool["id"]))
    )
    assert tool_row is not None and Decimal(tool_row.used_meters) == Decimal("2980.00")

    # 4. CURING ROOM HARD LOCK -> blocks premature SLITTING & premature QC release!
    cure = (
        await client.post(
            f"/api/v1/internal/mes/job-cards/{jc_id}/stations/start",
            headers=hdr_op,
            json={"station_type": "CURING_ROOM", "curing_min_hours": 24, "curing_temperature_c": "45.0"},
        )
    ).json()
    assert cure["curing_lock_active"] is True

    # Slitting MUST be blocked while Curing Room locked
    assert (
        await client.post(
            f"/api/v1/internal/mes/job-cards/{jc_id}/stations/start",
            headers=hdr_op,
            json={"station_type": "SLITTING"},
        )
    ).status_code == 409

    # Even QC cannot release Curing Room before 24 hours elapsed
    assert (
        await client.post(
            f"/api/v1/internal/mes/stations/{cure['id']}/curing/release",
            headers=hdr_qc,
            json={},
        )
    ).status_code == 409

    # Simulate 25 hours elapsed in curing chamber
    cure_db = await db_session.scalar(
        select(ProductionStationLog).where(ProductionStationLog.id == uuid.UUID(cure["id"]))
    )
    assert cure_db is not None
    cure_db.curing_entry_at = datetime.now(timezone.utc) - timedelta(hours=25)
    await db_session.commit()

    rel = await client.post(
        f"/api/v1/internal/mes/stations/{cure['id']}/curing/release",
        headers=hdr_qc,
        json={"notes": "Bond strength passed after 25h"},
    )
    assert rel.status_code == 200 and rel.json()["curing_lock_active"] is False

    # Now SLITTING succeeds!
    slit_st = await client.post(
        f"/api/v1/internal/mes/job-cards/{jc_id}/stations/start",
        headers=hdr_op,
        json={"station_type": "SLITTING"},
    )
    assert slit_st.status_code == 201

    # 5. Finished Roll Scale Weight & Unwind Direction Guard (expected #3!)
    bad_unwind = await client.post(
        "/api/v1/internal/warehouse/finished-rolls",
        headers=hdr_wh,
        json={
            "job_card_id": jc_id,
            "slit_width_mm": 190,
            "roll_length_m": "1400",
            "estimated_label_count": 50000,
            "unwind_direction": 5,
            "gross_weight_kg": "25.450",
            "core_weight_kg": "0.450",
        },
    )
    assert bad_unwind.status_code == 409

    fin_roll = await client.post(
        "/api/v1/internal/warehouse/finished-rolls",
        headers=hdr_wh,
        json={
            "job_card_id": jc_id,
            "slit_width_mm": 190,
            "roll_length_m": "1400",
            "estimated_label_count": 50000,
            "unwind_direction": 3,
            "gross_weight_kg": "25.450",
            "core_weight_kg": "0.450",
        },
    )
    assert fin_roll.status_code == 201, fin_roll.text
    assert fin_roll.json()["net_weight_kg"] == "25.000"
    pkg_id = fin_roll.json()["id"]

    # Dispatch blocked before COA + Finance release
    assert (
        await client.post(
            "/api/v1/internal/warehouse/dispatch-notes",
            headers=hdr_wh,
            json={"order_id": oid},
        )
    ).status_code == 409

    # QC issues COA
    coa_resp = await client.post(
        f"/api/v1/internal/warehouse/finished-rolls/{pkg_id}/coa/approve",
        headers=hdr_qc,
        json={"approved": True, "coa_notes": "All specs nominal"},
    )
    assert coa_resp.status_code == 200 and coa_resp.json()["coa_certificate_no"].startswith("COA-")

    # Warehouse creates Dispatch Note -> blocked until Finance Release
    dsp = await client.post(
        "/api/v1/internal/warehouse/dispatch-notes",
        headers=hdr_wh,
        json={"order_id": oid},
    )
    assert dsp.status_code == 201
    dsp_id = dsp.json()["id"]
    assert (
        await client.post(
            f"/api/v1/internal/warehouse/dispatch-notes/{dsp_id}/execute",
            headers=hdr_wh,
            json={"vehicle_plate": "12B345-11"},
        )
    ).status_code == 409

    # Finance Manager releases -> Warehouse executes Dispatch -> Portal reflects COA & Dispatch!
    assert (
        await client.post(
            f"/api/v1/internal/warehouse/dispatch-notes/{dsp_id}/finance-release",
            headers=hdr_finmgr,
        )
    ).status_code == 200
    done_dsp = await client.post(
        f"/api/v1/internal/warehouse/dispatch-notes/{dsp_id}/execute",
        headers=hdr_wh,
        json={"vehicle_plate": "12B345-11", "driver_name": "Reza", "waybill_number": "WB-991"},
    )
    assert done_dsp.status_code == 200 and done_dsp.json()["status"] == "DISPATCHED"

    # Check OEE Dashboard & B2B Portal Sync
    oee = await client.get("/api/v1/internal/mes/oee", headers=hdr_plan)
    assert oee.status_code == 200
    assert Decimal(oee.json()["total_produced_meters"]) == Decimal("1400.00")
    assert oee.json()["downtime_by_reason"]["FILM_BREAK"] == 20

    portal_coa = await client.get(f"/api/v1/portal/orders/{oid}/coa", headers=hdr_b2b)
    assert portal_coa.status_code == 200 and len(portal_coa.json()) == 1
    assert portal_coa.json()[0]["net_weight_kg"] == "25.000"

    portal_tr = await client.get(f"/api/v1/portal/orders/{oid}/tracking", headers=hdr_b2b)
    assert portal_tr.status_code == 200 and portal_tr.json()["current_station"] == "DISPATCHED"

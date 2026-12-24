from __future__ import annotations

import pymupdf
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.demo_seed import DEMO_PASSWORD, seed_demo_factory
from app.modules.crm.models import Customer
from tests.test_saas_rbac_and_flow import _login, _onboard_factory


def _make_sample_pdf_bytes(width_mm: float = 95.0, height_mm: float = 120.0) -> bytes:
    doc = pymupdf.open()
    pt_w = width_mm * 72.0 / 25.4
    pt_h = height_mm * 72.0 / 25.4
    page = doc.new_page(width=pt_w, height=pt_h)
    page.insert_text((10, 20), "PrintPack Label Artwork 95x120mm")
    data = doc.tobytes()
    doc.close()
    return data


async def test_phase2_full_gate_flow_and_real_pdf_preflight(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _onboard_factory(client, "aria-print", "ceo@aria.ir")
    ceo = await _login(client, "aria-print", "ceo@aria.ir", "StrongPassword123!")
    hdr_ceo = {"Authorization": f"Bearer {ceo['access_token']}"}

    # Create role users
    for email, role in [
        ("sales@aria.ir", "SALES_EXPERT"),
        ("fin@aria.ir", "ACCOUNTANT_OFFICIAL"),
        ("pre@aria.ir", "PREPRESS_DESIGNER"),
        ("plan@aria.ir", "PRODUCTION_PLANNER"),
    ]:
        assert (
            await client.post(
                "/api/v1/internal/users",
                headers=hdr_ceo,
                json={
                    "email": email,
                    "full_name": role,
                    "password": "UserPass123!",
                    "role_code": role,
                },
            )
        ).status_code == 201

    hdr_sales = {
        "Authorization": f"Bearer {(await _login(client, 'aria-print', 'sales@aria.ir', 'UserPass123!'))['access_token']}"
    }
    hdr_fin = {
        "Authorization": f"Bearer {(await _login(client, 'aria-print', 'fin@aria.ir', 'UserPass123!'))['access_token']}"
    }
    hdr_pre = {
        "Authorization": f"Bearer {(await _login(client, 'aria-print', 'pre@aria.ir', 'UserPass123!'))['access_token']}"
    }
    hdr_plan = {
        "Authorization": f"Bearer {(await _login(client, 'aria-print', 'plan@aria.ir', 'UserPass123!'))['access_token']}"
    }

    # Customer & B2B user
    cust = (
        await client.post(
            "/api/v1/internal/crm/customers",
            headers=hdr_sales,
            json={
                "company_name": "Golrang Pack",
                "contact_name": "Naseri",
                "phone": "09128887766",
                "industry": "DETERGENT",
            },
        )
    ).json()
    assert (
        await client.post(
            "/api/v1/internal/users",
            headers=hdr_ceo,
            json={
                "email": "b2b@golrang.ir",
                "full_name": "Golrang Buyer",
                "password": "UserPass123!",
                "role_code": "CUSTOMER_B2B",
                "customer_id": cust["id"],
            },
        )
    ).status_code == 201
    hdr_b2b = {
        "Authorization": f"Bearer {(await _login(client, 'aria-print', 'b2b@golrang.ir', 'UserPass123!'))['access_token']}"
    }

    # Sales creates proforma & submits order
    pf = (
        await client.post(
            "/api/v1/internal/pricing/proformas",
            headers=hdr_sales,
            json={
                "customer_id": cust["id"],
                "product_title": "Detergent Label",
                "product_type": "SELF_ADHESIVE_LABEL",
                "layers": [
                    {
                        "name": "PP White",
                        "thickness_um": "60",
                        "density_g_cm3": "0.91",
                        "cost_per_kg_irr": "2200000",
                    }
                ],
                "label_width_mm": "95",
                "label_length_mm": "120",
                "quantity_labels": 80000,
                "color_count": 5,
            },
        )
    ).json()

    order = (
        await client.post(
            "/api/v1/internal/orders",
            headers=hdr_sales,
            json={"proforma_id": pf["id"], "job_type": "NEW_JOB"},
        )
    ).json()
    order_id = order["id"]
    assert order["station_status"] == "PENDING_FINANCE_GATE"

    # Gate checks: Prepress & Planning MUST be blocked before Financial Gate
    assert (
        await client.patch(
            f"/api/v1/internal/prepress/orders/{order_id}/preflight",
            headers=hdr_pre,
            json={"preflight_status": "PASSED"},
        )
    ).status_code == 409
    assert (
        await client.post(
            f"/api/v1/internal/orders/{order_id}/job-cards",
            headers=hdr_plan,
            json={},
        )
    ).status_code == 409

    # Step 1: Financial Gate Approved
    fin_resp = await client.post(
        f"/api/v1/internal/orders/{order_id}/finance-gate/approve",
        headers=hdr_fin,
        json={"prepayment_amount_irr": "500000000", "prepayment_reference": "TX-1001"},
    )
    assert fin_resp.status_code == 200
    assert fin_resp.json()["station_status"] == "IN_PREPRESS"

    # Step 2: B2B Customer uploads real PDF artwork -> automated PyMuPDF check runs
    pdf_bytes = _make_sample_pdf_bytes(95.0, 120.0)
    up_resp = await client.post(
        f"/api/v1/portal/orders/{order_id}/artwork",
        headers=hdr_b2b,
        files={"file": ("detergent_label.pdf", pdf_bytes, "application/pdf")},
    )
    assert up_resp.status_code == 200, up_resp.text
    auto = up_resp.json()["preflight_summary"]["automated"]
    assert auto["file_type"] == "PDF"
    assert abs(auto["width_mm"] - 95.0) < 0.5
    assert abs(auto["height_mm"] - 120.0) < 0.5

    # Step 3: Prepress verifies technical check & publishes proof sheet
    assert (
        await client.patch(
            f"/api/v1/internal/prepress/orders/{order_id}/preflight",
            headers=hdr_pre,
            json={
                "preflight_status": "PASSED",
                "pantone_codes": ["Pantone 286C"],
                "eyemark_verified": True,
                "eyemark_spec": "5x10mm Black",
            },
        )
    ).status_code == 200
    pub_resp = await client.post(
        f"/api/v1/internal/prepress/orders/{order_id}/proof-sheet",
        headers=hdr_pre,
        data={"proof_notes": "Die lines and eye-mark verified."},
    )
    assert pub_resp.status_code == 200

    # Step 4: B2B Customer Digital Signature (must fail without legal acceptance)
    assert (
        await client.post(
            f"/api/v1/portal/orders/{order_id}/proof/sign",
            headers=hdr_b2b,
            json={"signer_full_name": "Naseri", "legal_acknowledgment_accepted": False},
        )
    ).status_code == 422

    sign_resp = await client.post(
        f"/api/v1/portal/orders/{order_id}/proof/sign",
        headers=hdr_b2b,
        json={"signer_full_name": "Ali Naseri", "legal_acknowledgment_accepted": True},
    )
    assert sign_resp.status_code == 200
    assert sign_resp.json()["proof_approved"] is True
    assert len(sign_resp.json()["customer_signature_hash"]) == 64

    # Step 5: Tooling readiness + Prepress Gate Approval
    assert (
        await client.post(
            f"/api/v1/internal/prepress/orders/{order_id}/approve",
            headers=hdr_pre,
        )
    ).status_code == 409  # missing tooling order / health verification

    assert (
        await client.patch(
            f"/api/v1/internal/prepress/orders/{order_id}/tooling",
            headers=hdr_pre,
            json={
                "tooling_mode": "NEW_JOB",
                "tooling_order_code": "PLT-NEW-77",
                "physical_health_verified": True,
            },
        )
    ).status_code == 200

    assert (
        await client.post(
            f"/api/v1/internal/prepress/orders/{order_id}/approve",
            headers=hdr_pre,
        )
    ).status_code == 200

    # Step 6: Production Planner can NOW issue Job Card
    jc_resp = await client.post(
        f"/api/v1/internal/orders/{order_id}/job-cards",
        headers=hdr_plan,
        json={"notes": "Ready for Flexo line 1"},
    )
    assert jc_resp.status_code == 201, jc_resp.text
    assert jc_resp.json()["job_card_number"] == "JC-000001"

    # Step 7: Customer sees live tracking at SCHEDULED
    tr_resp = await client.get(
        f"/api/v1/portal/orders/{order_id}/tracking", headers=hdr_b2b
    )
    assert tr_resp.status_code == 200
    assert tr_resp.json()["current_station"] == "SCHEDULED"

    # Credit-blocked customer test
    cust_row = await db_session.scalar(
        select(Customer).where(Customer.company_name == "Golrang Pack")
    )
    assert cust_row is not None
    cust_row.credit_blocked = True
    await db_session.commit()
    assert (
        await client.post(
            f"/api/v1/internal/orders/{order_id}/finance-gate/approve",
            headers=hdr_fin,
            json={"prepayment_amount_irr": "1000", "prepayment_reference": "TX-2"},
        )
    ).status_code == 409


async def test_phase2_one_click_reorder_and_demo_console(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await seed_demo_factory(db_session)

    # Verify HTML Live Console loads cleanly
    html_resp = await client.get("/")
    assert html_resp.status_code == 200
    assert "PrintPack ERP SaaS" in html_resp.text

    # Customer logs in and executes 1-Click Reorder on seeded active cylinder
    b2b = await _login(client, "alborz-pack", "buyer@kalleh.ir", DEMO_PASSWORD)
    hdr_b2b = {"Authorization": f"Bearer {b2b['access_token']}"}

    tools = (await client.get("/api/v1/portal/tooling", headers=hdr_b2b)).json()
    assert len(tools) == 1

    reorder_resp = await client.post(
        "/api/v1/portal/reorder",
        headers=hdr_b2b,
        json={"tooling_id": tools[0]["id"], "quantity_labels": 200000},
    )
    assert reorder_resp.status_code == 201, reorder_resp.text
    assert reorder_resp.json()["job_type"] == "REPEAT_JOB"
    assert reorder_resp.json()["station_status"] == "PENDING_FINANCE_GATE"

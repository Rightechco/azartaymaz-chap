from __future__ import annotations

from datetime import datetime, timedelta, timezone

from httpx import AsyncClient


async def _onboard_factory(client: AsyncClient, slug: str, admin_email: str) -> dict:
    resp = await client.post(
        "/api/v1/saas/tenants/onboard",
        json={
            "factory_name": f"Factory {slug}",
            "slug": slug,
            "plan_tier": "ENTERPRISE",
            "admin_full_name": "CEO Admin",
            "admin_email": admin_email,
            "admin_password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _login(
    client: AsyncClient,
    slug: str,
    email: str,
    password: str,
    *,
    set_cookies: bool = False,
) -> dict:
    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "tenant_slug": slug,
            "email": email,
            "password": password,
            "device_type": "WEB_NEXTJS" if set_cookies else "MOBILE_FLUTTER",
            "set_cookies": set_cookies,
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


async def test_multi_tenant_isolation_rbac_and_phase1_flow(client: AsyncClient) -> None:
    # 1. Onboard two separate SaaS factory tenants
    await _onboard_factory(client, "alborz-pack", "ceo@alborz.ir")
    await _onboard_factory(client, "pars-label", "ceo@pars.ir")

    ceo_alborz = await _login(client, "alborz-pack", "ceo@alborz.ir", "StrongPassword123!")
    ceo_pars = await _login(client, "pars-label", "ceo@pars.ir", "StrongPassword123!")

    hdr_ceo_alborz = {"Authorization": f"Bearer {ceo_alborz['access_token']}"}
    hdr_ceo_pars = {"Authorization": f"Bearer {ceo_pars['access_token']}"}

    # 2. Verify refresh token rotation (old token fails once rotated)
    rot_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": ceo_alborz["refresh_token"]},
    )
    assert rot_resp.status_code == 200
    reused_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": ceo_alborz["refresh_token"]},
    )
    assert reused_resp.status_code == 401

    # 3. CEO of Alborz creates standardized materials and a Flexo machine
    bopp_resp = await client.post(
        "/api/v1/internal/master-data/materials",
        headers=hdr_ceo_alborz,
        json={
            "name": "BOPP Transparent 20 mic",
            "category": "FILM_ROLL",
            "grade": "BOPP",
            "thickness_um": "20",
            "density_g_cm3": "0.905",
            "standard_widths_mm": [600, 800, 1000],
            "unit_cost_irr": "1900000",
            "corona_shelf_life_days": 180,
        },
    )
    assert bopp_resp.status_code == 201, bopp_resp.text
    bopp = bopp_resp.json()
    assert bopp["code"].startswith("FLM-BOPP-")
    assert bopp["unit_cost_irr"] == "1900000.00"

    machine_resp = await client.post(
        "/api/v1/internal/master-data/machines",
        headers=hdr_ceo_alborz,
        json={
            "name": "Flexo 8-Color 1000mm",
            "machine_type": "FLEXO_PRESS",
            "max_web_width_mm": 1000,
            "color_stations": 8,
            "setup_waste_base_meters": "80",
            "setup_waste_per_color_meters": "35",
            "running_waste_pct": "3.5",
            "hourly_overhead_cost_irr": "4000000",
        },
    )
    assert machine_resp.status_code == 201, machine_resp.text
    machine_id = machine_resp.json()["id"]

    # Tenant B (Pars) MUST NOT see Tenant A's materials
    pars_mats = await client.get(
        "/api/v1/internal/master-data/materials", headers=hdr_ceo_pars
    )
    assert pars_mats.status_code == 200
    assert pars_mats.json() == []

    # 4. Create Sales Rep 1, Sales Rep 2, Machine Operator, and verify RBAC restrictions
    for email, role, name in [
        ("sales1@alborz.ir", "SALES_EXPERT", "Sales One"),
        ("sales2@alborz.ir", "SALES_EXPERT", "Sales Two"),
        ("op1@alborz.ir", "MACHINE_OPERATOR", "Operator One"),
    ]:
        u_resp = await client.post(
            "/api/v1/internal/users",
            headers=hdr_ceo_alborz,
            json={
                "email": email,
                "full_name": name,
                "password": "UserPass123!",
                "role_code": role,
            },
        )
        assert u_resp.status_code == 201, u_resp.text

    s1_tok = await _login(client, "alborz-pack", "sales1@alborz.ir", "UserPass123!")
    s2_tok = await _login(client, "alborz-pack", "sales2@alborz.ir", "UserPass123!")
    op_tok = await _login(client, "alborz-pack", "op1@alborz.ir", "UserPass123!")

    hdr_s1 = {"Authorization": f"Bearer {s1_tok['access_token']}"}
    hdr_s2 = {"Authorization": f"Bearer {s2_tok['access_token']}"}
    hdr_op = {"Authorization": f"Bearer {op_tok['access_token']}"}

    # Operator sees material technical specs, NEVER unit_cost_irr, and cannot access CRM
    op_mats = await client.get("/api/v1/internal/master-data/materials", headers=hdr_op)
    assert op_mats.status_code == 200
    assert op_mats.json()[0]["unit_cost_irr"] is None
    assert (await client.get("/api/v1/internal/crm/customers", headers=hdr_op)).status_code == 403

    # 5. Sales Rep 1 creates Lead -> Sample -> Qualify -> Convert to Customer
    lead_resp = await client.post(
        "/api/v1/internal/crm/leads",
        headers=hdr_s1,
        json={
            "company_name": "Kalleh Dairy Co",
            "contact_name": "Reza Ahmadi",
            "phone": "09121112233",
            "source": "EXHIBITION",
            "industry": "FOOD",
            "monthly_consumption_kg": "5000",
            "packaging_machine_type": "High-Speed HFFS",
            "current_competitors": "Competitor X",
        },
    )
    assert lead_resp.status_code == 201, lead_resp.text
    lead_id = lead_resp.json()["id"]
    assert lead_resp.json()["qualification_score"] >= 70

    # Sales Rep 2 MUST NOT see Sales Rep 1's lead
    s2_leads = await client.get("/api/v1/internal/crm/leads", headers=hdr_s2)
    assert s2_leads.status_code == 200
    assert s2_leads.json() == []

    # Sample kit tracking
    sample_resp = await client.post(
        "/api/v1/internal/crm/samples",
        headers=hdr_s1,
        json={
            "lead_id": lead_id,
            "requested_items": ["BOPP", "METALLIZED", "FREE_TEST_ROLL"],
            "includes_free_test_roll": True,
        },
    )
    assert sample_resp.status_code == 201

    # Convert lead to customer
    cust_resp = await client.post(
        f"/api/v1/internal/crm/leads/{lead_id}/convert", headers=hdr_s1
    )
    assert cust_resp.status_code == 201, cust_resp.text
    customer_id = cust_resp.json()["id"]

    # 6. Sales Rep 1 issues Proforma using material_id; internal_cost MUST be masked from Sales Rep!
    proforma_payload = {
        "customer_id": customer_id,
        "product_title": "Yogurt Lid BOPP 20",
        "product_type": "CELLOPHANE_WRAP",
        "layers": [
            {
                "material_id": bopp["id"],
                "name": "BOPP 20",
                "thickness_um": "20",
                "density_g_cm3": "0.905",
            }
        ],
        "label_width_mm": "110",
        "label_length_mm": "140",
        "quantity_labels": 100000,
        "color_count": 6,
        "machine_id": machine_id,
        "candidate_roll_widths_mm": [600, 800, 1000],
        "is_official_vat": True,
    }
    pf_s1 = await client.post(
        "/api/v1/internal/pricing/proformas", headers=hdr_s1, json=proforma_payload
    )
    assert pf_s1.status_code == 201, pf_s1.text
    pf_data = pf_s1.json()
    assert pf_data["internal_cost"] is None  # Strictly hidden from Sales!
    assert float(pf_data["unit_price_per_kg_irr"]) > 0
    assert float(pf_data["unit_price_per_label_irr"]) > 0

    # Sales Rep cannot override factory profit margin
    pf_override = await client.post(
        "/api/v1/internal/pricing/proformas",
        headers=hdr_s1,
        json={**proforma_payload, "override_profit_margin_pct": "5.0"},
    )
    assert pf_override.status_code == 403

    # CEO DOES see the full internal cost & margin breakdown on the persisted proforma
    ceo_pfs = await client.get("/api/v1/internal/pricing/proformas", headers=hdr_ceo_alborz)
    assert ceo_pfs.status_code == 200
    assert ceo_pfs.json()[0]["internal_cost"] is not None
    assert "total_factory_cost_irr" in ceo_pfs.json()[0]["internal_cost"]

    # 7. B2B Portal Isolation: create CUSTOMER_B2B linked to customer_id + test Next.js HttpOnly cookie
    b2b_user_resp = await client.post(
        "/api/v1/internal/users",
        headers=hdr_ceo_alborz,
        json={
            "email": "buyer@kalleh.ir",
            "full_name": "Kalleh Procurement",
            "password": "BuyerPass123!",
            "role_code": "CUSTOMER_B2B",
            "customer_id": customer_id,
        },
    )
    assert b2b_user_resp.status_code == 201, b2b_user_resp.text

    # Login with Next.js HttpOnly cookie flow
    b2b_login = await _login(
        client, "alborz-pack", "buyer@kalleh.ir", "BuyerPass123!", set_cookies=True
    )
    assert b2b_login["user"]["role_code"] == "CUSTOMER_B2B"

    # B2B customer MUST be blocked from all internal factory endpoints
    blocked_internal = await client.get("/api/v1/internal/crm/customers")
    assert blocked_internal.status_code == 403

    # B2B customer CAN access isolated portal endpoints via HttpOnly cookie
    portal_pfs = await client.get("/api/v1/portal/proformas")
    assert portal_pfs.status_code == 200
    assert len(portal_pfs.json()) == 1
    assert "internal_cost" not in portal_pfs.json()[0]
    assert "gross_consumed_weight_kg" not in portal_pfs.json()[0]

    approve_resp = await client.post(f"/api/v1/portal/proformas/{pf_data['id']}/approve")
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "CUSTOMER_APPROVED"

    # 8. Re-order Alert & AI Forecast check (45-day cycle, last order 35 days ago -> triggered at day 30!)
    last_order = (datetime.now(timezone.utc) - timedelta(days=35)).isoformat()
    c_alert_resp = await client.post(
        "/api/v1/internal/crm/customers",
        headers=hdr_ceo_alborz,
        json={
            "company_name": "Repeat Buyer Co",
            "contact_name": "Ali",
            "phone": "09129998877",
            "industry": "FOOD",
            "reorder_cycle_days": 45,
            "reorder_alert_lead_days": 15,
            "avg_order_kg": "5000",
            "last_order_at": last_order,
        },
    )
    assert c_alert_resp.status_code == 201

    alerts = await client.get("/api/v1/internal/crm/alerts/reorder", headers=hdr_ceo_alborz)
    assert alerts.status_code == 200
    assert len(alerts.json()) == 1
    assert alerts.json()[0]["company_name"] == "Repeat Buyer Co"

    ai_insights = await client.get("/api/v1/internal/ai/reorder-insights", headers=hdr_ceo_alborz)
    assert ai_insights.status_code == 200
    assert len(ai_insights.json()) == 1

    ai_imposition = await client.post(
        "/api/v1/internal/ai/imposition-advice",
        headers=hdr_s1,
        json={
            "label_width_mm": "95",
            "label_length_mm": "120",
            "quantity_labels": 50000,
        },
    )
    assert ai_imposition.status_code == 200
    assert ai_imposition.json()["across_count"] >= 1

    # 9. Audit Log contains all key actions and is accessible only to CEO_ADMIN
    assert (await client.get("/api/v1/internal/audit-logs", headers=hdr_s1)).status_code == 403
    audit_resp = await client.get("/api/v1/internal/audit-logs", headers=hdr_ceo_alborz)
    assert audit_resp.status_code == 200
    actions = {item["action"] for item in audit_resp.json()}
    assert {"TENANT_ONBOARDED", "PROFORMA_CREATED", "B2B_PROFORMA_APPROVED"} <= actions

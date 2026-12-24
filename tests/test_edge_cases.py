from __future__ import annotations

from decimal import Decimal

from httpx import AsyncClient

from app.modules.master_data.models import ToolingAsset
from app.modules.master_data.service import compute_tooling_lifecycle
from tests.test_saas_rbac_and_flow import _login, _onboard_factory


async def test_cross_customer_b2b_isolation_and_tooling_visibility(
    client: AsyncClient,
) -> None:
    await _onboard_factory(client, "kavir-print", "ceo@kavir.ir")
    ceo = await _login(client, "kavir-print", "ceo@kavir.ir", "StrongPassword123!")
    hdr_ceo = {"Authorization": f"Bearer {ceo['access_token']}"}

    # Create two distinct customers in the same factory tenant
    c1 = (
        await client.post(
            "/api/v1/internal/crm/customers",
            headers=hdr_ceo,
            json={
                "company_name": "Customer Alpha",
                "contact_name": "Alpha",
                "phone": "09120000001",
                "industry": "PHARMA",
            },
        )
    ).json()
    c2 = (
        await client.post(
            "/api/v1/internal/crm/customers",
            headers=hdr_ceo,
            json={
                "company_name": "Customer Beta",
                "contact_name": "Beta",
                "phone": "09120000002",
                "industry": "COSMETICS",
            },
        )
    ).json()

    # Create prepress designer and tooling linked to Customer Alpha
    assert (
        await client.post(
            "/api/v1/internal/users",
            headers=hdr_ceo,
            json={
                "email": "prepress@kavir.ir",
                "full_name": "Prepress Lead",
                "password": "UserPass123!",
                "role_code": "PREPRESS_DESIGNER",
            },
        )
    ).status_code == 201
    prepress = await _login(client, "kavir-print", "prepress@kavir.ir", "UserPass123!")
    hdr_prepress = {"Authorization": f"Bearer {prepress['access_token']}"}

    tool_resp = await client.post(
        "/api/v1/internal/master-data/tooling",
        headers=hdr_prepress,
        json={
            "tool_type": "GRAVURE_CYLINDER",
            "name": "Alpha Pharma Foil Cylinder",
            "shelf_location": "RACK-B-12",
            "customer_id": c1["id"],
            "cylinder_circumference_mm": "480",
            "rated_life_meters": "800000",
        },
    )
    assert tool_resp.status_code == 201, tool_resp.text
    assert tool_resp.json()["code"] == "CYL-0001"

    # Prepress designer CANNOT access pricing proformas or audit logs
    assert (
        await client.get("/api/v1/internal/pricing/proformas", headers=hdr_prepress)
    ).status_code == 403
    assert (
        await client.get("/api/v1/internal/audit-logs", headers=hdr_prepress)
    ).status_code == 403

    # Create a proforma for Customer Alpha
    pf_alpha = (
        await client.post(
            "/api/v1/internal/pricing/proformas",
            headers=hdr_ceo,
            json={
                "customer_id": c1["id"],
                "product_title": "Pharma Blister Foil",
                "product_type": "CELLOPHANE_WRAP",
                "layers": [
                    {
                        "name": "BOPP 25",
                        "thickness_um": "25",
                        "density_g_cm3": "0.905",
                        "cost_per_kg_irr": "2100000",
                    }
                ],
                "label_width_mm": "80",
                "label_length_mm": "100",
                "quantity_labels": 50000,
                "color_count": 4,
                "is_official_vat": True,
            },
        )
    ).json()

    # Create portal accounts for both Alpha and Beta
    for email, cid in [("alpha@portal.ir", c1["id"]), ("beta@portal.ir", c2["id"])]:
        assert (
            await client.post(
                "/api/v1/internal/users",
                headers=hdr_ceo,
                json={
                    "email": email,
                    "full_name": email,
                    "password": "PortalPass123!",
                    "role_code": "CUSTOMER_B2B",
                    "customer_id": cid,
                },
            )
        ).status_code == 201

    alpha_tok = await _login(client, "kavir-print", "alpha@portal.ir", "PortalPass123!")
    beta_tok = await _login(client, "kavir-print", "beta@portal.ir", "PortalPass123!")
    hdr_alpha = {"Authorization": f"Bearer {alpha_tok['access_token']}"}
    hdr_beta = {"Authorization": f"Bearer {beta_tok['access_token']}"}

    # Alpha sees its tooling and proforma; Beta sees NEITHER and gets 404 on Alpha's proforma
    assert len((await client.get("/api/v1/portal/tooling", headers=hdr_alpha)).json()) == 1
    assert (await client.get("/api/v1/portal/tooling", headers=hdr_beta)).json() == []
    assert len((await client.get("/api/v1/portal/proformas", headers=hdr_alpha)).json()) == 1
    assert (await client.get("/api/v1/portal/proformas", headers=hdr_beta)).json() == []
    assert (
        await client.post(
            f"/api/v1/portal/proformas/{pf_alpha['id']}/approve", headers=hdr_beta
        )
    ).status_code == 404


def test_gravure_cylinder_800k_lifecycle_alert() -> None:
    tool = ToolingAsset(
        code="CYL-0001",
        tool_type="GRAVURE_CYLINDER",
        name="Test Cylinder",
        rated_life_meters=Decimal("800000"),
        used_meters=Decimal("680000"),
        lifecycle_alert_threshold_pct=Decimal("85.00"),
    )
    remaining, usage_pct, alert = compute_tooling_lifecycle(tool)
    assert remaining == Decimal("120000")
    assert usage_pct == Decimal("85.00")
    assert alert is True


async def test_tenant_settings_update_audit_and_pricing_effect(
    client: AsyncClient,
) -> None:
    await _onboard_factory(client, "sadaf-pack", "ceo@sadaf.ir")
    ceo = await _login(client, "sadaf-pack", "ceo@sadaf.ir", "StrongPassword123!")
    hdr_ceo = {"Authorization": f"Bearer {ceo['access_token']}"}

    calc_payload = {
        "product_title": "Detergent Wrap",
        "product_type": "CELLOPHANE_WRAP",
        "layers": [
            {
                "name": "BOPP 20",
                "thickness_um": "20",
                "density_g_cm3": "0.905",
                "cost_per_kg_irr": "2000000",
            }
        ],
        "label_width_mm": "100",
        "label_length_mm": "150",
        "quantity_labels": 40000,
        "color_count": 4,
        "is_official_vat": True,
    }

    quote_before = (
        await client.post(
            "/api/v1/internal/pricing/calculate", headers=hdr_ceo, json=calc_payload
        )
    ).json()

    patch_resp = await client.patch(
        "/api/v1/internal/tenant/settings",
        headers=hdr_ceo,
        json={"settings_json": {"default_profit_margin_pct": "30.0"}},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["settings_json"]["default_profit_margin_pct"] == "30.0"

    quote_after = (
        await client.post(
            "/api/v1/internal/pricing/calculate", headers=hdr_ceo, json=calc_payload
        )
    ).json()
    assert Decimal(quote_after["subtotal_irr"]) > Decimal(quote_before["subtotal_irr"])
    assert quote_after["internal_cost"]["profit_margin_pct"] == "30.00"

from __future__ import annotations

from decimal import Decimal
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.demo_seed import DEMO_PASSWORD, seed_demo_factory
from tests.test_saas_rbac_and_flow import _login


@pytest.mark.asyncio
async def test_azar_taimaz_manual_order_form_pricing_and_dual_approval(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    # 1. Seed demo factory
    await seed_demo_factory(db_session)

    # 2. Login actors
    sales = await _login(client, "alborz-pack", "sales@alborz.ir", DEMO_PASSWORD)
    planner = await _login(client, "alborz-pack", "planner@alborz.ir", DEMO_PASSWORD)
    ceo = await _login(client, "alborz-pack", "ceo@alborz.ir", DEMO_PASSWORD)

    hdr_sales = {"Authorization": f"Bearer {sales['access_token']}"}
    hdr_planner = {"Authorization": f"Bearer {planner['access_token']}"}
    hdr_ceo = {"Authorization": f"Bearer {ceo['access_token']}"}

    # 3. Submit Azar Taimaz Paper Order Form - Official Invoice (با ارزش افزوده)
    payload_official = {
        "order_taker": "محمد اکبری",
        "order_date": "1405/08/28",
        "customer_name": "شرکت صنایع غذایی رامک",
        "product_title": "لیبل رول ماست موسیر ۵۰۰ گرمی",
        "material_type": "فیلم صدفی چسبدار (BOPP)",
        "liner_type": "گلاسین زرد",
        "adhesive_type": "هات‌ملت / گرم فریزری",
        "quantity_labels": 80000,
        "color_match_reference": "نمونه چاپی فیزیکی",
        "cylinder_length_mm": 120.0,
        "paper_width_mm": 95.0,
        "gap_cylinder_length_mm": 3.0,
        "gap_paper_width_mm": 3.0,
        "labels_per_roll": 1000,
        "lamination_type": "براق",
        "foil_type": "سرد",
        "foil_color": "طلایی",
        "foil_width_mm": 40.0,
        "uv_type": "موضعی",
        "selected_cylinder": "سیلندر روتاری Z=96",
        "allocated_paper_width_mm": 100.0,
        "imposition_around": 2,
        "imposition_across": 4,
        "assigned_machine": "دستگاه چاپ فلکسو ۸ رنگ",
        "invoice_type": "OFFICIAL",
        "delivery_time_text": "۱۰ روز کاری",
        "plate_and_tooling_cost_irr": 45000000.0,
        "payment_terms_text": "۴۰٪ نقد، مابقی چک صیادی ۴۵ روزه",
        "management_notes": "تایید اولیه فنی توسط سرپرست شیفت بررسی شد.",
    }

    res_off = await client.post(
        "/api/v1/internal/orders/form-order",
        headers=hdr_sales,
        json=payload_official,
    )
    assert res_off.status_code == 201, res_off.text
    order_off = res_off.json()
    assert order_off["order_number"].startswith("ORD-")
    assert order_off["invoice_type"] == "OFFICIAL"
    assert order_off["production_approved"] is False
    assert order_off["ceo_approved"] is False
    assert Decimal(str(order_off["unit_price_per_label_irr"])) > 0
    assert Decimal(str(order_off["vat_amount_irr"])) > 0  # 10% VAT for official
    assert order_off["order_form_details"] is not None

    order_id = order_off["id"]

    # 4. Submit Azar Taimaz Paper Order Form - Unofficial Invoice (غیر رسمی / بدون ارزش افزوده)
    payload_unofficial = dict(payload_official)
    payload_unofficial["invoice_type"] = "UNOFFICIAL"
    payload_unofficial["product_title"] = "لیبل دوم غیررسمی"
    res_unoff = await client.post(
        "/api/v1/internal/orders/form-order",
        headers=hdr_sales,
        json=payload_unofficial,
    )
    assert res_unoff.status_code == 201
    order_unoff = res_unoff.json()
    assert order_unoff["invoice_type"] == "UNOFFICIAL"
    assert Decimal(str(order_unoff["vat_amount_irr"])) == Decimal("0")  # 0% VAT

    # 5. Dual Approval Workflow:
    # Attempt CEO approval by regular sales expert -> must fail with 403
    res_fake_ceo = await client.post(
        f"/api/v1/internal/orders/{order_id}/approve/ceo",
        headers=hdr_sales,
        json={"notes": "تایید غیرمجاز"},
    )
    assert res_fake_ceo.status_code == 403

    # Step A: Production Manager approves technical spec and feasibility
    res_prod_app = await client.post(
        f"/api/v1/internal/orders/{order_id}/approve/production",
        headers=hdr_planner,
        json={"notes": "سیلندر و قالب دایکات موجود است و زمان تحویل ۱۰ روزه تایید می‌شود."},
    )
    assert res_prod_app.status_code == 200
    order_prod = res_prod_app.json()
    assert order_prod["production_approved"] is True
    assert order_prod["ceo_approved"] is False

    # Attempt to issue Job Card now (CEO approval is still missing) -> must fail with 409
    res_jc_blocked = await client.post(
        f"/api/v1/internal/orders/{order_id}/job-cards",
        headers=hdr_planner,
        json={"notes": "کارت کارگاه قبل از تایید مدیرعامل"},
    )
    assert res_jc_blocked.status_code == 409
    assert "مدیرعامل" in res_jc_blocked.json()["detail"]

    # Step B: CEO approves pricing, invoice type, and commercial terms
    res_ceo_app = await client.post(
        f"/api/v1/internal/orders/{order_id}/approve/ceo",
        headers=hdr_ceo,
        json={"notes": "قیمت و شرایط پرداخت ۴۵ روزه تایید شد، جهت لیتوگرافی و تولید اقدام شود."},
    )
    assert res_ceo_app.status_code == 200
    order_ceo = res_ceo_app.json()
    assert order_ceo["production_approved"] is True
    assert order_ceo["ceo_approved"] is True

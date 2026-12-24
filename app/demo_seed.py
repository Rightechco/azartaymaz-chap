from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.modules.auth.models import User
from app.modules.crm.models import Customer, Lead, SampleRequest
from app.modules.finance.models import (
    FinancialInvoice,
    MoadianSubmission,
    SayadiCheck,
    TreasuryTransaction,
)
from app.modules.finance.service import (
    build_moadian_payload_signature,
    compute_actual_job_costing,
    compute_moadian_tax_id_22,
    q2,
    recompute_customer_credit_state,
    sync_invoice_balance,
)
from app.modules.master_data.models import Machine, MaterialItem, ToolingAsset
from app.modules.mes.models import InkDispenseLog, ProductionStationLog
from app.modules.orders.models import JobCard, SalesOrder
from app.modules.orders.schemas import OrderStationStatus
from app.modules.orders.service import create_order_with_prepress
from app.modules.pricing.calculator import (
    MachinePricingProfile,
    ResolvedLayer,
    calculate_proforma_pricing,
)
from app.modules.pricing.machine_selector import AZAR_TAIMAZ_MACHINES_CATALOG
from app.modules.pricing.models import ProformaInvoice
from app.modules.tenants.models import DEFAULT_TENANT_SETTINGS, Tenant
from app.modules.warehouse.models import FinishedRollPackage, InventoryRoll
from app.security.audit import record_audit_log
from app.security.rbac import RoleCode, UserType

DEMO_PASSWORD = "DemoPass123!"


async def seed_demo_factory(db: AsyncSession) -> None:
    """Idempotently seeds a realistic demo factory tenant ('alborz-pack') for Phase 1 & 2."""
    existing = await db.scalar(select(Tenant).where(Tenant.slug == "alborz-pack"))
    if existing is not None:
        return

    tenant = Tenant(
        name="کارخانه چاپ و بسته‌بندی سلفون البرز",
        slug="alborz-pack",
        plan_tier="ENTERPRISE",
        is_active=True,
        settings_json=dict(DEFAULT_TENANT_SETTINGS),
    )
    db.add(tenant)
    await db.flush()

    pw = hash_password(DEMO_PASSWORD)
    users_spec = [
        ("ceo@alborz.ir", "مهندس راد (مدیرعامل)", RoleCode.CEO_ADMIN, UserType.INTERNAL),
        ("sales@alborz.ir", "سارا کریمی (کارشناس فروش)", RoleCode.SALES_EXPERT, UserType.INTERNAL),
        ("finance@alborz.ir", "محمدی (حسابدار رسمی)", RoleCode.ACCOUNTANT_OFFICIAL, UserType.INTERNAL),
        ("finmanager@alborz.ir", "دکتر شریعتی (مدیر مالی)", RoleCode.FINANCE_MANAGER, UserType.INTERNAL),
        ("prepress@alborz.ir", "مهندس حسینی (مسئول لیتوگرافی)", RoleCode.PREPRESS_DESIGNER, UserType.INTERNAL),
        ("planner@alborz.ir", "مهندس نادری (برنامه‌ریزی تولید)", RoleCode.PRODUCTION_PLANNER, UserType.INTERNAL),
        ("operator@alborz.ir", "اکبری (اپراتور دستگاه چاپ)", RoleCode.MACHINE_OPERATOR, UserType.INTERNAL),
        ("qc@alborz.ir", "مهندس امینی (بازرس کنترل کیفیت QC)", RoleCode.QC_INSPECTOR, UserType.INTERNAL),
        ("warehouse@alborz.ir", "جلالی (انباردار مواد و محصول)", RoleCode.WAREHOUSE_KEEPER, UserType.INTERNAL),
    ]
    user_map: dict[str, User] = {}
    for email, name, role, utype in users_spec:
        u = User(
            tenant_id=tenant.id,
            email=email,
            full_name=name,
            password_hash=pw,
            role_code=role.value,
            user_type=utype.value,
            is_active=True,
        )
        db.add(u)
        user_map[email] = u
    await db.flush()

    # Materials
    bopp = MaterialItem(
        tenant_id=tenant.id,
        code="FLM-BOPP-0001",
        name="فیلم BOPP شفاف ۲۰ میکرون",
        category="FILM_ROLL",
        grade="BOPP",
        thickness_um=Decimal("20"),
        density_g_cm3=Decimal("0.9050"),
        standard_widths_mm=[600, 800, 1000],
        unit_cost_irr=Decimal("1950000"),
        corona_shelf_life_days=180,
    )
    cpp = MaterialItem(
        tenant_id=tenant.id,
        code="FLM-CPP-0002",
        name="فیلم CPP حرارتی ۲۵ میکرون",
        category="FILM_ROLL",
        grade="CPP",
        thickness_um=Decimal("25"),
        density_g_cm3=Decimal("0.9000"),
        standard_widths_mm=[600, 800, 1000],
        unit_cost_irr=Decimal("1820000"),
        corona_shelf_life_days=180,
    )
    db.add_all([bopp, cpp])

    # Machines
    flexo = Machine(
        tenant_id=tenant.id,
        code="FLX-01",
        name="چاپ فلکسو ۸ رنگ عرض ۱۰۰۰",
        machine_type="FLEXO_PRESS",
        max_web_width_mm=1000,
        color_stations=8,
        setup_waste_base_meters=Decimal("80"),
        setup_waste_per_color_meters=Decimal("35"),
        running_waste_pct=Decimal("3.5"),
        hourly_overhead_cost_irr=Decimal("4200000"),
    )
    lam = Machine(
        tenant_id=tenant.id,
        code="LML-01",
        name="لمینت بدون حلال عرض ۱۰۰۰",
        machine_type="LAMINATOR_SOLVENTLESS",
        max_web_width_mm=1000,
        color_stations=1,
        setup_waste_base_meters=Decimal("40"),
        setup_waste_per_color_meters=Decimal("0"),
        running_waste_pct=Decimal("2.0"),
        hourly_overhead_cost_irr=Decimal("3100000"),
    )
    slitter = Machine(
        tenant_id=tenant.id,
        code="SLT-01",
        name="برش طولی و استروبوسکوپ ۱۲۰۰",
        machine_type="SLITTER",
        max_web_width_mm=1200,
        color_stations=1,
        setup_waste_base_meters=Decimal("20"),
        setup_waste_per_color_meters=Decimal("0"),
        running_waste_pct=Decimal("1.0"),
        hourly_overhead_cost_irr=Decimal("2200000"),
    )
    db.add_all([flexo, lam, slitter])
    for spec in AZAR_TAIMAZ_MACHINES_CATALOG:
        db.add(
            Machine(
                tenant_id=tenant.id,
                code=spec["code"],
                name=spec["name"],
                machine_type=spec["machine_type"],
                max_web_width_mm=spec["max_web_width_mm"],
                color_stations=spec["color_stations"],
                setup_waste_base_meters=spec["setup_waste_base_meters"],
                setup_waste_per_color_meters=spec["setup_waste_per_color_meters"],
                running_waste_pct=spec["running_waste_pct"],
                hourly_overhead_cost_irr=spec["hourly_overhead_cost_irr"],
                cylinder_specs=spec["cylinder_specs"],
            )
        )
    await db.flush()

    # Customers (one due for reorder alert!)
    cust_kalleh = Customer(
        tenant_id=tenant.id,
        company_name="لبنیات کاله (B2B)",
        contact_name="مهندس رضایی",
        phone="09121112233",
        email="buyer@kalleh.ir",
        national_id="10102233445",
        economic_code="411122334455",
        industry="FOOD",
        packaging_machine_type="HFFS پرسرعت افقی",
        unwind_direction_standard=3,
        assigned_sales_user_id=user_map["sales@alborz.ir"].id,
        credit_limit_irr=Decimal("5000000000"),
        reorder_cycle_days=45,
        reorder_alert_lead_days=15,
        avg_order_kg=Decimal("5000"),
        last_order_at=datetime.now(timezone.utc) - timedelta(days=36),
    )
    db.add(cust_kalleh)
    await db.flush()

    # B2B Customer Portal User
    b2b_user = User(
        tenant_id=tenant.id,
        email="buyer@kalleh.ir",
        full_name="واحد خرید لبنیات کاله",
        password_hash=pw,
        role_code=RoleCode.CUSTOMER_B2B.value,
        user_type=UserType.EXTERNAL_B2B.value,
        customer_id=cust_kalleh.id,
        is_active=True,
    )
    db.add(b2b_user)

    # Active tooling for 1-Click Reorder
    cyl = ToolingAsset(
        tenant_id=tenant.id,
        code="CYL-0001",
        tool_type="GRAVURE_CYLINDER",
        name="سیلندر درب لیوان ماست همزده کاله",
        shelf_location="RACK-A-03",
        customer_id=cust_kalleh.id,
        cylinder_circumference_mm=Decimal("492"),
        across_cavities=6,
        around_cavities=4,
        rated_life_meters=Decimal("800000"),
        used_meters=Decimal("240000"),
        health_status="ACTIVE",
    )
    db.add(cyl)

    # Lead & Sample Kit
    lead = Lead(
        tenant_id=tenant.id,
        company_name="داروسازی رازی",
        contact_name="دکتر شریفی",
        phone="09123334455",
        source="EXHIBITION",
        industry="PHARMA",
        monthly_consumption_kg=Decimal("3200"),
        packaging_machine_type="بلیسترپک روتاری",
        current_competitors="چاپ رقیب پارس",
        qualification_score=80,
        status="OPPORTUNITY",
        assigned_sales_user_id=user_map["sales@alborz.ir"].id,
    )
    db.add(lead)
    await db.flush()

    db.add(
        SampleRequest(
            tenant_id=tenant.id,
            lead_id=lead.id,
            assigned_sales_user_id=user_map["sales@alborz.ir"].id,
            requested_items=["BOPP", "METALLIZED", "FREE_TEST_ROLL"],
            includes_free_test_roll=True,
            shipping_status="DELIVERED",
            test_result="PENDING",
        )
    )

    # Proforma & Order ready at PENDING_FINANCE_GATE so user can walk through Phase 2 gates!
    quote = calculate_proforma_pricing(
        layers=[
            ResolvedLayer(bopp.name, bopp.thickness_um, bopp.density_g_cm3, bopp.unit_cost_irr),
            ResolvedLayer(cpp.name, cpp.thickness_um, cpp.density_g_cm3, cpp.unit_cost_irr),
        ],
        label_width_mm=Decimal("95"),
        label_length_mm=Decimal("120"),
        gap_across_mm=Decimal("3"),
        gap_around_mm=Decimal("3"),
        side_trim_total_mm=Decimal("20"),
        quantity_labels=120_000,
        color_count=6,
        candidate_roll_widths_mm=[600, 800, 1000],
        machine=MachinePricingProfile(
            max_web_width_mm=flexo.max_web_width_mm,
            setup_waste_base_meters=flexo.setup_waste_base_meters,
            setup_waste_per_color_meters=flexo.setup_waste_per_color_meters,
            running_waste_pct=flexo.running_waste_pct,
            hourly_overhead_cost_irr=flexo.hourly_overhead_cost_irr,
        ),
        cylinder_circumference_mm=Decimal("492"),
        finishing_ops=[],
        lamination_waste_pct=Decimal("2.0"),
        tooling_amortization_irr=Decimal("0"),
        profit_margin_pct=Decimal("18.0"),
        vat_rate_pct=Decimal("10.0"),
        is_official_vat=True,
        include_internal_cost=True,
    )

    pf = ProformaInvoice(
        tenant_id=tenant.id,
        proforma_number="PF-000001",
        customer_id=cust_kalleh.id,
        created_by_user_id=user_map["sales@alborz.ir"].id,
        assigned_sales_user_id=user_map["sales@alborz.ir"].id,
        product_title="لفاف دولایه ماست همزده (BOPP20 + CPP25)",
        product_type="CELLOPHANE_WRAP",
        quantity_labels=120_000,
        is_official_vat=True,
        status="CUSTOMER_APPROVED",
        spec_json={
            "product_type": "CELLOPHANE_WRAP",
            "layers": [
                {"name": bopp.name, "thickness_um": "20", "density_g_cm3": "0.905", "cost_per_kg_irr": "1950000"},
                {"name": cpp.name, "thickness_um": "25", "density_g_cm3": "0.900", "cost_per_kg_irr": "1820000"},
            ],
            "label_width_mm": "95",
            "label_length_mm": "120",
            "color_count": 6,
        },
        imposition_json=quote.imposition.model_dump(mode="json"),
        internal_cost_json=quote.internal_cost.model_dump(mode="json") if quote.internal_cost else {},
        finished_net_weight_kg=quote.finished_net_weight_kg,
        gross_consumed_weight_kg=quote.gross_consumed_weight_kg,
        net_linear_meters=quote.imposition.net_linear_meters,
        gross_linear_meters=quote.imposition.gross_linear_meters,
        unit_price_per_kg_irr=quote.unit_price_per_kg_irr,
        unit_price_per_label_irr=quote.unit_price_per_label_irr,
        unit_price_per_meter_irr=quote.unit_price_per_meter_irr,
        subtotal_irr=quote.subtotal_irr,
        vat_irr=quote.vat_irr,
        grand_total_irr=quote.grand_total_irr,
    )
    db.add(pf)
    await db.flush()

    order = await create_order_with_prepress(
        db,
        tenant_id=tenant.id,
        proforma=pf,
        job_type="REPEAT_JOB",
        tooling_id=cyl.id,
        notes="سفارش نمونه برای آزمایش گیت‌های مالی، لیتوگرافی، امضای مشتری و صدور کارت تولید",
    )

    # --- Phase 3 Demo Data: Second Customer, Inventory Jumbo/Remnant Rolls, Live MES & Curing Room ---
    cust_shafa = Customer(
        tenant_id=tenant.id,
        company_name="داروسازی شفا (نمونه فاز ۳)",
        contact_name="دکتر کاظمی",
        phone="09124445566",
        email="info@shafa-pharma.ir",
        national_id="10105566778",
        economic_code="411155667788",
        industry="PHARMA",
        packaging_machine_type="بلیستر روتاری تمام‌اتومات",
        unwind_direction_standard=3,
        assigned_sales_user_id=user_map["sales@alborz.ir"].id,
        credit_limit_irr=Decimal("6000000000"),
    )
    db.add(cust_shafa)
    await db.flush()

    now_utc = datetime.now(timezone.utc)
    pf2 = ProformaInvoice(
        tenant_id=tenant.id,
        proforma_number="PF-000002",
        customer_id=cust_kalleh.id,
        created_by_user_id=user_map["sales@alborz.ir"].id,
        assigned_sales_user_id=user_map["sales@alborz.ir"].id,
        product_title="لفاف شیر استریل BOPP20 + CPP25 (تیراژ فعال)",
        product_type="CELLOPHANE_WRAP",
        quantity_labels=90_000,
        is_official_vat=True,
        status="CUSTOMER_APPROVED",
        spec_json={"product_type": "CELLOPHANE_WRAP", "color_count": 6},
        imposition_json={"chosen_roll_width_mm": 800, "across_count": 8},
        internal_cost_json={},
        finished_net_weight_kg=Decimal("420.000"),
        gross_consumed_weight_kg=Decimal("455.000"),
        net_linear_meters=Decimal("1800.00"),
        gross_linear_meters=Decimal("1980.00"),
        unit_price_per_kg_irr=quote.unit_price_per_kg_irr,
        unit_price_per_label_irr=quote.unit_price_per_label_irr,
        unit_price_per_meter_irr=quote.unit_price_per_meter_irr,
        subtotal_irr=quote.subtotal_irr,
        vat_irr=quote.vat_irr,
        grand_total_irr=quote.grand_total_irr,
    )
    pf3 = ProformaInvoice(
        tenant_id=tenant.id,
        proforma_number="PF-000003",
        customer_id=cust_shafa.id,
        created_by_user_id=user_map["sales@alborz.ir"].id,
        assigned_sales_user_id=user_map["sales@alborz.ir"].id,
        product_title="لفاف دارویی ۳ لایه (آماده خروج از اتاق پخت)",
        product_type="CELLOPHANE_WRAP",
        quantity_labels=60_000,
        is_official_vat=True,
        status="CUSTOMER_APPROVED",
        spec_json={"product_type": "CELLOPHANE_WRAP", "color_count": 4},
        imposition_json={"chosen_roll_width_mm": 600, "across_count": 6},
        internal_cost_json={},
        finished_net_weight_kg=Decimal("280.000"),
        gross_consumed_weight_kg=Decimal("310.000"),
        net_linear_meters=Decimal("1200.00"),
        gross_linear_meters=Decimal("1340.00"),
        unit_price_per_kg_irr=quote.unit_price_per_kg_irr,
        unit_price_per_label_irr=quote.unit_price_per_label_irr,
        unit_price_per_meter_irr=quote.unit_price_per_meter_irr,
        subtotal_irr=quote.subtotal_irr,
        vat_irr=quote.vat_irr,
        grand_total_irr=quote.grand_total_irr,
    )
    db.add_all([pf2, pf3])
    await db.flush()

    ord2 = SalesOrder(
        tenant_id=tenant.id,
        order_number="ORD-000002",
        proforma_id=pf2.id,
        customer_id=cust_kalleh.id,
        assigned_sales_user_id=user_map["sales@alborz.ir"].id,
        job_type="REPEAT_JOB",
        product_title=pf2.product_title,
        product_type="CELLOPHANE_WRAP",
        quantity_labels=90_000,
        target_weight_kg=Decimal("420.000"),
        tooling_id=cyl.id,
        station_status=OrderStationStatus.PRINTING.value,
        finance_gate_passed=True,
        finance_approved_by_id=user_map["finance@alborz.ir"].id,
        finance_approved_at=now_utc - timedelta(days=2),
        prepayment_amount_irr=Decimal("900000000"),
        prepayment_reference="SEED-PAY-02",
        proof_approved=True,
        prepress_approved=True,
        prepress_approved_by_id=user_map["prepress@alborz.ir"].id,
        prepress_approved_at=now_utc - timedelta(days=1),
    )
    ord3 = SalesOrder(
        tenant_id=tenant.id,
        order_number="ORD-000003",
        proforma_id=pf3.id,
        customer_id=cust_shafa.id,
        assigned_sales_user_id=user_map["sales@alborz.ir"].id,
        job_type="NEW_JOB",
        product_title=pf3.product_title,
        product_type="CELLOPHANE_WRAP",
        quantity_labels=60_000,
        target_weight_kg=Decimal("280.000"),
        station_status=OrderStationStatus.CURING_ROOM.value,
        finance_gate_passed=True,
        finance_approved_by_id=user_map["finance@alborz.ir"].id,
        finance_approved_at=now_utc - timedelta(days=4),
        prepayment_amount_irr=Decimal("700000000"),
        prepayment_reference="SEED-PAY-03",
        proof_approved=True,
        prepress_approved=True,
        prepress_approved_by_id=user_map["prepress@alborz.ir"].id,
        prepress_approved_at=now_utc - timedelta(days=3),
    )
    db.add_all([ord2, ord3])
    await db.flush()

    jc2 = JobCard(
        tenant_id=tenant.id,
        job_card_number="JC-000002",
        order_id=ord2.id,
        machine_id=flexo.id,
        issued_by_user_id=user_map["planner@alborz.ir"].id,
        scheduled_start_at=now_utc - timedelta(hours=3),
        planned_net_meters=Decimal("1800.00"),
        planned_gross_meters=Decimal("1980.00"),
        status="IN_PROGRESS",
        notes="آماده چاپ با رول نیمه‌مصرف یا جامبو عرض ۸۰۰",
    )
    jc3 = JobCard(
        tenant_id=tenant.id,
        job_card_number="JC-000003",
        order_id=ord3.id,
        machine_id=lam.id,
        issued_by_user_id=user_map["planner@alborz.ir"].id,
        scheduled_start_at=now_utc - timedelta(hours=30),
        planned_net_meters=Decimal("1200.00"),
        planned_gross_meters=Decimal("1340.00"),
        status="IN_PROGRESS",
        notes="در اتاق پخت ۴۵ درجه از ۲۶ ساعت قبل",
    )
    db.add_all([jc2, jc3])
    await db.flush()

    jumbo1 = InventoryRoll(
        tenant_id=tenant.id,
        roll_barcode="JMB-000001",
        material_id=bopp.id,
        roll_kind="JUMBO",
        width_mm=800,
        thickness_um=Decimal("20"),
        initial_length_m=Decimal("4000.00"),
        remaining_length_m=Decimal("4000.00"),
        initial_net_weight_kg=Decimal("58.000"),
        remaining_weight_kg=Decimal("58.000"),
        supplier_batch_no="SUP-BOPP-9401",
        corona_expiry_date=date.today() + timedelta(days=120),
        status="IN_STOCK",
        warehouse_location="RACK-RM-A1",
    )
    jumbo2 = InventoryRoll(
        tenant_id=tenant.id,
        roll_barcode="JMB-000002",
        material_id=cpp.id,
        roll_kind="JUMBO",
        width_mm=1000,
        thickness_um=Decimal("25"),
        initial_length_m=Decimal("4000.00"),
        remaining_length_m=Decimal("4000.00"),
        initial_net_weight_kg=Decimal("90.000"),
        remaining_weight_kg=Decimal("90.000"),
        supplier_batch_no="SUP-CPP-9408",
        corona_expiry_date=date.today() + timedelta(days=140),
        status="IN_STOCK",
        warehouse_location="RACK-RM-B2",
    )
    rem1 = InventoryRoll(
        tenant_id=tenant.id,
        roll_barcode="REM-000001",
        material_id=bopp.id,
        roll_kind="REMNANT",
        width_mm=800,
        thickness_um=Decimal("20"),
        initial_length_m=Decimal("1150.00"),
        remaining_length_m=Decimal("1150.00"),
        initial_net_weight_kg=Decimal("16.650"),
        remaining_weight_kg=Decimal("16.650"),
        supplier_batch_no="SUP-BOPP-9380",
        corona_expiry_date=date.today() + timedelta(days=75),
        status="REMNANT",
        warehouse_location="REMNANT-RACK-01",
        notes="باقیمانده سفارش قبلی — اولویت پیشنهاد برای عرض ۸۰۰",
    )
    db.add_all([jumbo1, jumbo2, rem1])
    await db.flush()

    st_print = ProductionStationLog(
        tenant_id=tenant.id,
        job_card_id=jc2.id,
        machine_id=flexo.id,
        operator_user_id=user_map["operator@alborz.ir"].id,
        station_type="PRINTING",
        status="SETUP",
        started_at=now_utc - timedelta(hours=2),
        fai_approved=False,
        downtime_minutes=15,
        downtime_reason="SETUP_CHANGEOVER",
        downtime_notes="آماده‌سازی نورد و رجیستر رنگ پنتون",
    )
    st_curing = ProductionStationLog(
        tenant_id=tenant.id,
        job_card_id=jc3.id,
        machine_id=lam.id,
        operator_user_id=user_map["operator@alborz.ir"].id,
        station_type="CURING_ROOM",
        status="CURING_LOCKED",
        started_at=now_utc - timedelta(hours=26),
        fai_approved=True,
        produced_meters=Decimal("1240.00"),
        scrap_meters=Decimal("35.00"),
        scrap_weight_kg=Decimal("1.450"),
        curing_entry_at=now_utc - timedelta(hours=26),
        curing_min_hours=24,
        curing_temperature_c=Decimal("45.0"),
    )
    db.add_all([st_print, st_curing])

    db.add(
        InkDispenseLog(
            tenant_id=tenant.id,
            job_card_id=jc2.id,
            operator_user_id=user_map["operator@alborz.ir"].id,
            component_type="INK",
            color_or_grade_name="آبی لاجوردی ساختنی",
            pantone_code="Pantone 286 C",
            issued_weight_kg=Decimal("18.500"),
        )
    )
    ord4 = SalesOrder(
        tenant_id=tenant.id,
        order_number="ORD-000004",
        proforma_id=pf2.id,
        customer_id=cust_kalleh.id,
        assigned_sales_user_id=user_map["sales@alborz.ir"].id,
        job_type="REPEAT_JOB",
        product_title="لیبل پشت‌چسبدار شیر بطری (آماده تایید COA و ارسال)",
        product_type="SELF_ADHESIVE_LABEL",
        quantity_labels=100_000,
        target_weight_kg=Decimal("185.000"),
        tooling_id=cyl.id,
        station_status=OrderStationStatus.SLITTING.value,
        finance_gate_passed=True,
        finance_approved_by_id=user_map["finance@alborz.ir"].id,
        finance_approved_at=now_utc - timedelta(days=5),
        prepayment_amount_irr=Decimal("550000000"),
        prepayment_reference="SEED-PAY-04",
        proof_approved=True,
        prepress_approved=True,
        prepress_approved_by_id=user_map["prepress@alborz.ir"].id,
        prepress_approved_at=now_utc - timedelta(days=4),
    )
    db.add(ord4)
    await db.flush()

    jc4 = JobCard(
        tenant_id=tenant.id,
        job_card_number="JC-000004",
        order_id=ord4.id,
        machine_id=slitter.id,
        issued_by_user_id=user_map["planner@alborz.ir"].id,
        scheduled_start_at=now_utc - timedelta(hours=10),
        planned_net_meters=Decimal("1400.00"),
        planned_gross_meters=Decimal("1510.00"),
        status="IN_PROGRESS",
        notes="تولید و برش انجام شد؛ در انتظار COA و مجوز خروج مالی",
    )
    db.add(jc4)
    await db.flush()

    db.add(
        FinishedRollPackage(
            tenant_id=tenant.id,
            slit_roll_barcode="FIN-000001",
            job_card_id=jc4.id,
            order_id=ord4.id,
            weighed_by_user_id=user_map["warehouse@alborz.ir"].id,
            slit_width_mm=240,
            roll_length_m=Decimal("1400.00"),
            estimated_label_count=100000,
            unwind_direction=3,
            unwind_direction_verified=True,
            stroboscope_inspected=True,
            splice_count=0,
            gross_weight_kg=Decimal("186.450"),
            core_weight_kg=Decimal("0.450"),
            net_weight_kg=Decimal("186.000"),
            qc_status="PENDING_COA",
        )
    )
    await db.flush()

    # --- Phase 4 Demo Data: Dual-Ledger Invoices, Moadian, Sayadi Checks & Job Costing ---
    tax_sub = q2(Decimal("186.000") * quote.unit_price_per_kg_irr)
    tax_vat = q2(tax_sub * Decimal("0.10"))
    tax_total = q2(tax_sub + tax_vat)
    tax_id_22 = compute_moadian_tax_id_22("A1B2C3", 1, now_utc - timedelta(days=1))

    inv_official = FinancialInvoice(
        tenant_id=tenant.id,
        invoice_number="INV-TAX-000001",
        ledger_type="OFFICIAL_TAX",
        order_id=ord4.id,
        customer_id=cust_kalleh.id,
        created_by_user_id=user_map["finance@alborz.ir"].id,
        ordered_weight_kg=Decimal("185.000"),
        scale_net_weight_kg=Decimal("186.000"),
        weight_variance_pct=Decimal("0.54"),
        within_10pct_tolerance=True,
        unit_price_per_kg_irr=quote.unit_price_per_kg_irr,
        subtotal_irr=tax_sub,
        vat_irr=tax_vat,
        grand_total_irr=tax_total,
        prepayment_credited_irr=Decimal("550000000.00"),
        paid_amount_irr=Decimal("0.00"),
        remaining_balance_irr=Decimal("0.00"),
        commodity_code_13="2720000000001",
        buyer_national_id=cust_kalleh.national_id,
        buyer_economic_code=cust_kalleh.economic_code,
        moadian_status="ACCEPTED",
        moadian_tax_id_22=tax_id_22,
        moadian_ref_no=f"MOD-{tax_id_22[-8:]}-0001",
        issued_at=now_utc - timedelta(days=1),
        notes="فاکتور رسمی اصلاح‌شده بر اساس وزن خالص باسکول (۱۸۶ کیلوگرم)",
    )
    sync_invoice_balance(inv_official)

    mgt_sub = q2(Decimal("280.000") * quote.unit_price_per_kg_irr)
    inv_management = FinancialInvoice(
        tenant_id=tenant.id,
        invoice_number="INV-MGT-000001",
        ledger_type="MANAGEMENT_INTERNAL",
        order_id=ord3.id,
        customer_id=cust_shafa.id,
        created_by_user_id=user_map["finmanager@alborz.ir"].id,
        ordered_weight_kg=Decimal("280.000"),
        scale_net_weight_kg=Decimal("280.000"),
        weight_variance_pct=Decimal("0.00"),
        within_10pct_tolerance=True,
        unit_price_per_kg_irr=quote.unit_price_per_kg_irr,
        subtotal_irr=mgt_sub,
        vat_irr=Decimal("0.00"),
        grand_total_irr=mgt_sub,
        prepayment_credited_irr=Decimal("700000000.00"),
        paid_amount_irr=Decimal("200000000.00"),
        remaining_balance_irr=Decimal("0.00"),
        commodity_code_13="2720000000002",
        buyer_national_id=cust_shafa.national_id,
        buyer_economic_code=cust_shafa.economic_code,
        moadian_status="EXEMPT_MANAGEMENT_BOOK",
        issued_at=now_utc - timedelta(days=1),
        notes="سند مدیریتی داخلی (فقط قابل مشاهده توسط مدیر مالی و مدیرعامل)",
    )
    sync_invoice_balance(inv_management)
    db.add_all([inv_official, inv_management])
    await db.flush()

    moadian_payload = {
        "header": {"taxid": tax_id_22, "inty": 1, "ins": 1, "tinb": cust_kalleh.economic_code, "tbill": str(tax_total)},
        "body": [{"sstid": "2720000000001", "am": "186.000", "tsstam": str(tax_total)}],
    }
    db.add(
        MoadianSubmission(
            tenant_id=tenant.id,
            invoice_id=inv_official.id,
            submitted_by_user_id=user_map["finance@alborz.ir"].id,
            submission_type="ORIGINAL",
            memory_id_6="A1B2C3",
            tax_id_22=tax_id_22,
            commodity_code_13="2720000000001",
            buyer_national_id=cust_kalleh.national_id,
            buyer_economic_code=cust_kalleh.economic_code,
            signature_digest=build_moadian_payload_signature(moadian_payload),
            reference_number=inv_official.moadian_ref_no,
            status="ACCEPTED",
            payload_json=moadian_payload,
            submitted_at=now_utc - timedelta(days=1),
        )
    )

    db.add_all(
        [
            SayadiCheck(
                tenant_id=tenant.id,
                sayadi_id_16="1234567890123456",
                customer_id=cust_kalleh.id,
                order_id=ord4.id,
                invoice_id=inv_official.id,
                registered_by_user_id=user_map["b2b_user"].id if "b2b_user" in user_map else b2b_user.id,
                bank_name="بانک ملت",
                branch_name="شعبه شهید بهشتی",
                check_number="458821",
                amount_irr=Decimal("250000000.00"),
                due_date=date.today() + timedelta(days=20),
                receipt_image_filename="sayadi_kalleh_458821.jpg",
                status="REGISTERED",
                notes="چک صیادی تسویه بخشی از فاکتور رسمی کاله",
            ),
            SayadiCheck(
                tenant_id=tenant.id,
                sayadi_id_16="6543210987654321",
                customer_id=cust_shafa.id,
                order_id=ord3.id,
                invoice_id=inv_management.id,
                registered_by_user_id=user_map["finmanager@alborz.ir"].id,
                bank_name="بانک سامان",
                branch_name="شعبه مرکزی",
                check_number="992104",
                amount_irr=Decimal("200000000.00"),
                due_date=date.today() - timedelta(days=2),
                receipt_image_filename="sayadi_shafa_992104.jpg",
                status="CLEARED",
                cleared_or_bounced_at=now_utc - timedelta(days=1),
                notes="چک صیادی وصول‌شده داروسازی شفا",
            ),
        ]
    )

    db.add_all(
        [
            TreasuryTransaction(
                tenant_id=tenant.id,
                transaction_number="TRX-000001",
                book_type="OFFICIAL_TAX",
                direction="OUTFLOW_PURCHASE",
                category="RAW_MATERIAL_PURCHASE",
                recorded_by_user_id=user_map["finance@alborz.ir"].id,
                amount_irr=Decimal("180000000.00"),
                reference_no="PUR-BOPP-9401",
                description="فاکتور خرید رسمی فیلم BOPP و حلال اتیل استات",
                transaction_date=date.today() - timedelta(days=3),
            ),
            TreasuryTransaction(
                tenant_id=tenant.id,
                transaction_number="TRX-000002",
                book_type="MANAGEMENT_INTERNAL",
                direction="OVERHEAD_EXPENSE",
                category="PAYROLL_INSURANCE",
                recorded_by_user_id=user_map["finmanager@alborz.ir"].id,
                amount_irr=Decimal("95000000.00"),
                reference_no="MGT-EXP-1405",
                description="پاداش بهره‌وری شیفت شب و حمل داخلی غیررسمی",
                transaction_date=date.today() - timedelta(days=1),
            ),
        ]
    )

    await compute_actual_job_costing(
        db, tenant_id=tenant.id, job_card_id=jc2.id, actor_user_id=user_map["finmanager@alborz.ir"].id
    )
    await compute_actual_job_costing(
        db, tenant_id=tenant.id, job_card_id=jc3.id, actor_user_id=user_map["finmanager@alborz.ir"].id
    )
    await recompute_customer_credit_state(db, tenant_id=tenant.id, customer=cust_kalleh)
    await recompute_customer_credit_state(db, tenant_id=tenant.id, customer=cust_shafa)
    cust_kalleh.credit_blocked = False
    cust_shafa.credit_blocked = False

    await record_audit_log(
        db,
        tenant_id=tenant.id,
        actor_user_id=user_map["ceo@alborz.ir"].id,
        actor_role=RoleCode.CEO_ADMIN.value,
        action="DEMO_FACTORY_SEEDED",
        resource_type="sales_order",
        resource_id=order.id,
        after_state={"tenant": tenant.slug, "order_number": order.order_number},
    )
    await db.commit()

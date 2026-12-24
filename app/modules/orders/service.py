from __future__ import annotations

import uuid
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.crm.models import Customer
from app.modules.orders.models import SalesOrder
from app.modules.orders.schemas import (
    AzarTaimazOrderFormRequest,
    OrderStationStatus,
    SalesOrderResponse,
    STATION_LABELS_FA,
)
from app.modules.prepress.models import PrepressRecord
from app.modules.pricing.models import ProformaInvoice


def to_order_response(
    order: SalesOrder,
    *,
    customer_name: str | None = None,
    hide_customer_name: bool = False,
) -> SalesOrderResponse:
    status_enum = OrderStationStatus(order.station_status)
    return SalesOrderResponse(
        id=order.id,
        order_number=order.order_number,
        proforma_id=order.proforma_id,
        customer_id=order.customer_id,
        customer_name=None if hide_customer_name else customer_name,
        job_type=order.job_type,
        product_title=order.product_title,
        product_type=order.product_type,
        quantity_labels=order.quantity_labels,
        target_weight_kg=order.target_weight_kg,
        tooling_id=order.tooling_id,
        station_status=order.station_status,
        station_label_fa=STATION_LABELS_FA[status_enum],
        finance_gate_passed=order.finance_gate_passed,
        prepayment_amount_irr=order.prepayment_amount_irr,
        prepayment_reference=order.prepayment_reference,
        proof_approved=order.proof_approved,
        prepress_approved=order.prepress_approved,
        production_approved=order.production_approved,
        production_approved_by_id=order.production_approved_by_id,
        production_approved_at=order.production_approved_at,
        production_approval_notes=order.production_approval_notes,
        ceo_approved=order.ceo_approved,
        ceo_approved_by_id=order.ceo_approved_by_id,
        ceo_approved_at=order.ceo_approved_at,
        ceo_approval_notes=order.ceo_approval_notes,
        invoice_type=order.invoice_type,
        unit_price_per_label_irr=order.unit_price_per_label_irr,
        total_price_irr=order.total_price_irr,
        vat_amount_irr=order.vat_amount_irr,
        plate_and_tooling_cost_irr=order.plate_and_tooling_cost_irr,
        payment_terms_text=order.payment_terms_text,
        delivery_time_text=order.delivery_time_text,
        management_notes=order.management_notes,
        order_form_details=order.order_form_details,
        created_at=order.created_at,
    )


def calculate_azar_taimaz_pricing(form: AzarTaimazOrderFormRequest) -> dict[str, Any]:
    """Calculates label pricing based on Azar Taimaz order parameters:

    - Material, liner, and adhesive base costs
    - Finishing operations (lamination, hot/cold foil, UV spot/flood/embossed)
    - Order volume scale discounts
    - Invoice type: Official (+10% VAT) vs Unofficial (0% VAT)
    """
    # 1. Calculate required area
    single_label_area_m2 = (form.cylinder_length_mm * form.paper_width_mm) / Decimal("1000000")
    total_net_area_m2 = single_label_area_m2 * Decimal(form.quantity_labels)

    # 2. Material Cost per m2
    mat_lower = form.material_type.lower()
    if "صدفی" in mat_lower:
        base_mat_irr = Decimal("480000")
    elif "متالایز" in mat_lower:
        base_mat_irr = Decimal("620000")
    elif "ترنسپرنت" in mat_lower or "شفاف" in mat_lower:
        base_mat_irr = Decimal("520000")
    elif "پی‌وی‌سی" in mat_lower or "pvc" in mat_lower:
        base_mat_irr = Decimal("550000")
    elif "حرارتی" in mat_lower:
        base_mat_irr = Decimal("380000")
    else:  # گلاسه و کاغذ استاندارد
        base_mat_irr = Decimal("350000")

    # Liner extra
    liner_lower = form.liner_type.lower()
    if "پت" in liner_lower or "pet" in liner_lower:
        base_mat_irr += Decimal("80000")
    elif "سفید" in liner_lower:
        base_mat_irr += Decimal("20000")

    # Adhesive extra
    adh_lower = form.adhesive_type.lower()
    if "هات‌ملت" in adh_lower or "گرم" in adh_lower:
        base_mat_irr += Decimal("30000")
    elif "ریمووبل" in adh_lower or "جداشونده" in adh_lower:
        base_mat_irr += Decimal("40000")

    # Finishing extras per m2
    finishing_irr = Decimal("0")
    lam_lower = form.lamination_type.lower()
    if "براق" in lam_lower:
        finishing_irr += Decimal("45000")
    elif "مات" in lam_lower:
        finishing_irr += Decimal("55000")

    foil_lower = form.foil_type.lower()
    if "گرم" in foil_lower:
        finishing_irr += Decimal("95000")
    elif "سرد" in foil_lower:
        finishing_irr += Decimal("70000")

    uv_lower = form.uv_type.lower()
    if "برجسته" in uv_lower:
        finishing_irr += Decimal("65000")
    elif "موضعی" in uv_lower:
        finishing_irr += Decimal("45000")
    elif "تمپلات" in uv_lower or "براق" in uv_lower or "مات" in uv_lower:
        finishing_irr += Decimal("35000")

    # 3. Volume Scale Factor
    qty = form.quantity_labels
    if qty < 20000:
        volume_factor = Decimal("1.18")
    elif qty < 50000:
        volume_factor = Decimal("1.08")
    elif qty < 100000:
        volume_factor = Decimal("1.00")
    elif qty < 300000:
        volume_factor = Decimal("0.92")
    else:
        volume_factor = Decimal("0.85")

    # 4. Unit price calculation
    total_cost_per_m2 = (base_mat_irr + finishing_irr) * volume_factor
    calculated_unit_price = (total_cost_per_m2 * single_label_area_m2 * Decimal("1.25")).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )

    if form.manual_unit_price_irr and form.manual_unit_price_irr > 0:
        effective_unit_price = form.manual_unit_price_irr
    else:
        effective_unit_price = max(calculated_unit_price, Decimal("150"))

    subtotal_irr = effective_unit_price * Decimal(qty)

    # 5. Official vs Unofficial Invoice Tax
    is_official = form.invoice_type.upper() == "OFFICIAL"
    vat_rate = Decimal("0.10") if is_official else Decimal("0.00")
    vat_amount_irr = (subtotal_irr * vat_rate).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    grand_total_irr = subtotal_irr + vat_amount_irr + form.plate_and_tooling_cost_irr

    return {
        "required_square_meters": total_net_area_m2.quantize(Decimal("0.01")),
        "unit_price_per_label_irr": effective_unit_price,
        "subtotal_irr": subtotal_irr,
        "vat_rate_pct": Decimal("10") if is_official else Decimal("0"),
        "vat_amount_irr": vat_amount_irr,
        "plate_and_tooling_cost_irr": form.plate_and_tooling_cost_irr,
        "grand_total_irr": grand_total_irr,
        "is_official": is_official,
    }


async def create_azar_taimaz_order(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    creator_user_id: uuid.UUID,
    payload: AzarTaimazOrderFormRequest,
) -> SalesOrder:
    """Creates a comprehensive Azar Taimaz Order with automatic pricing and dual-approval gate initialization."""
    # 1. Resolve or create Customer
    customer: Customer | None = None
    if payload.customer_id is not None:
        customer = await db.scalar(
            select(Customer).where(Customer.id == payload.customer_id, Customer.tenant_id == tenant_id)
        )
    if customer is None:
        customer = await db.scalar(
            select(Customer).where(
                Customer.company_name == payload.customer_name.strip(), Customer.tenant_id == tenant_id
            )
        )
    if customer is None:
        customer = Customer(
            tenant_id=tenant_id,
            company_name=payload.customer_name.strip(),
            contact_name=payload.order_taker or "مسئول خرید",
            phone="09120000000",
            economic_code=None,
            assigned_sales_user_id=creator_user_id,
        )
        db.add(customer)
        await db.flush()

    # 2. Calculate Pricing
    calc = calculate_azar_taimaz_pricing(payload)

    # 3. Create Proforma record
    p_count = await db.scalar(
        select(func.count(ProformaInvoice.id)).where(ProformaInvoice.tenant_id == tenant_id)
    )
    p_seq = int(p_count or 0) + 1
    proforma = ProformaInvoice(
        tenant_id=tenant_id,
        proforma_number=f"PI-{p_seq:06d}",
        customer_id=customer.id,
        created_by_user_id=creator_user_id,
        assigned_sales_user_id=creator_user_id,
        product_title=payload.product_title.strip(),
        product_type="ROLL_LABEL",
        quantity_labels=payload.quantity_labels,
        is_official_vat=calc["is_official"],
        status="DRAFT",
        spec_json=payload.model_dump(mode="json"),
        imposition_json={
            "across": payload.imposition_across,
            "around": payload.imposition_around,
            "cylinder_length_mm": float(payload.cylinder_length_mm),
            "paper_width_mm": float(payload.paper_width_mm),
            "allocated_paper_width_mm": float(payload.allocated_paper_width_mm),
            "required_square_meters": float(calc["required_square_meters"]),
        },
        internal_cost_json={
            "material_type": payload.material_type,
            "liner_type": payload.liner_type,
            "adhesive_type": payload.adhesive_type,
            "lamination_type": payload.lamination_type,
            "foil_type": payload.foil_type,
            "uv_type": payload.uv_type,
        },
        finished_net_weight_kg=Decimal(str(calc["required_square_meters"])) * Decimal("0.08"),
        gross_consumed_weight_kg=Decimal(str(calc["required_square_meters"])) * Decimal("0.09"),
        net_linear_meters=Decimal(str(calc["required_square_meters"])) * Decimal("10"),
        gross_linear_meters=Decimal(str(calc["required_square_meters"])) * Decimal("11"),
        unit_price_per_kg_irr=Decimal("0"),
        unit_price_per_label_irr=calc["unit_price_per_label_irr"],
        unit_price_per_meter_irr=Decimal("0"),
        subtotal_irr=calc["subtotal_irr"],
        vat_irr=calc["vat_amount_irr"],
        grand_total_irr=calc["grand_total_irr"],
    )
    db.add(proforma)
    await db.flush()

    # 4. Create Sales Order
    o_count = await db.scalar(
        select(func.count(SalesOrder.id)).where(SalesOrder.tenant_id == tenant_id)
    )
    o_seq = int(o_count or 0) + 1

    # Compute deterministic 2-part customer order code:
    # Part 1: Customer code in system (C001, C002, ...)
    # Part 2: Order mode indicator (N=جدید, R=تکراری بدون تغییر, C=تکراری با تغییر) + sequence for this customer & mode
    cust_ids = (
        await db.scalars(
            select(Customer.id)
            .where(Customer.tenant_id == tenant_id)
            .order_by(Customer.created_at.asc(), Customer.id.asc())
        )
    ).all()
    try:
        cust_index = cust_ids.index(customer.id) + 1
    except ValueError:
        cust_index = len(cust_ids) + 1
    customer_code = f"C{cust_index:03d}"

    mode_str = (payload.order_mode or "جدید").strip()
    if "با تغییر" in mode_str:
        mode_tag = "C"
    elif "تکراری" in mode_str:
        mode_tag = "R"
    else:
        mode_tag = "N"

    prev_cust_orders = (
        await db.scalars(
            select(SalesOrder).where(
                SalesOrder.tenant_id == tenant_id,
                SalesOrder.customer_id == customer.id,
            )
        )
    ).all()
    same_mode_count = 0
    for prev_o in prev_cust_orders:
        prev_mode = str((prev_o.order_form_details or {}).get("order_mode") or "جدید")
        if "با تغییر" in prev_mode:
            pm = "C"
        elif "تکراری" in prev_mode:
            pm = "R"
        else:
            pm = "N"
        if pm == mode_tag:
            same_mode_count += 1
    custom_order_code = f"{customer_code}-{mode_tag}{same_mode_count + 1}"

    order_details = payload.model_dump(mode="json")
    order_details["customer_code"] = customer_code
    order_details["custom_order_code"] = custom_order_code
    order_details["pricing_breakdown"] = {
        "required_square_meters": str(calc["required_square_meters"]),
        "unit_price_per_label_irr": str(calc["unit_price_per_label_irr"]),
        "subtotal_irr": str(calc["subtotal_irr"]),
        "vat_amount_irr": str(calc["vat_amount_irr"]),
        "plate_and_tooling_cost_irr": str(calc["plate_and_tooling_cost_irr"]),
        "grand_total_irr": str(calc["grand_total_irr"]),
        "invoice_type": "رسمی (با ارزش افزوده)" if calc["is_official"] else "غیر رسمی (مدیریتی)",
    }

    order = SalesOrder(
        tenant_id=tenant_id,
        order_number=f"ORD-{o_seq:06d}",
        proforma_id=proforma.id,
        customer_id=customer.id,
        assigned_sales_user_id=creator_user_id,
        job_type="NEW_JOB",
        product_title=payload.product_title.strip(),
        product_type="ROLL_LABEL",
        quantity_labels=payload.quantity_labels,
        target_weight_kg=proforma.finished_net_weight_kg,
        tooling_id=None,
        station_status=OrderStationStatus.PENDING_CEO_APPROVAL.value,
        finance_gate_passed=False,
        production_approved=False,
        ceo_approved=False,
        invoice_type=payload.invoice_type,
        unit_price_per_label_irr=calc["unit_price_per_label_irr"],
        total_price_irr=calc["grand_total_irr"],
        vat_amount_irr=calc["vat_amount_irr"],
        plate_and_tooling_cost_irr=payload.plate_and_tooling_cost_irr,
        payment_terms_text=payload.payment_terms_text,
        delivery_time_text=payload.delivery_time_text,
        management_notes=payload.management_notes,
        order_form_details=order_details,
        notes=payload.management_notes,
    )
    db.add(order)
    await db.flush()

    # 5. Create Prepress Record
    db.add(
        PrepressRecord(
            tenant_id=tenant_id,
            order_id=order.id,
            tooling_mode="NEW_JOB",
        )
    )
    await db.flush()
    return order


async def create_order_with_prepress(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    proforma: ProformaInvoice,
    job_type: str,
    tooling_id: uuid.UUID | None,
    notes: str | None = None,
) -> SalesOrder:
    count = await db.scalar(
        select(func.count(SalesOrder.id)).where(SalesOrder.tenant_id == tenant_id)
    )
    seq = int(count or 0) + 1
    order = SalesOrder(
        tenant_id=tenant_id,
        order_number=f"ORD-{seq:06d}",
        proforma_id=proforma.id,
        customer_id=proforma.customer_id,
        assigned_sales_user_id=proforma.assigned_sales_user_id,
        job_type=job_type,
        product_title=proforma.product_title,
        product_type=proforma.product_type,
        quantity_labels=proforma.quantity_labels,
        target_weight_kg=proforma.finished_net_weight_kg,
        tooling_id=tooling_id,
        station_status=OrderStationStatus.PENDING_FINANCE_GATE.value,
        invoice_type="OFFICIAL" if proforma.is_official_vat else "UNOFFICIAL",
        unit_price_per_label_irr=proforma.unit_price_per_label_irr,
        total_price_irr=proforma.grand_total_irr,
        vat_amount_irr=proforma.vat_irr,
        production_approved=False,
        ceo_approved=False,
        notes=notes,
    )
    db.add(order)
    await db.flush()

    db.add(
        PrepressRecord(
            tenant_id=tenant_id,
            order_id=order.id,
            tooling_mode=job_type,
        )
    )
    await db.flush()
    return order


async def update_azar_taimaz_order(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    order: SalesOrder,
    payload: AzarTaimazOrderFormRequest,
) -> SalesOrder:
    """Updates an Azar Taimaz order after CEO rejection/revision and resubmits to CEO approval."""
    customer: Customer | None = None
    if payload.customer_id is not None:
        customer = await db.scalar(
            select(Customer).where(Customer.id == payload.customer_id, Customer.tenant_id == tenant_id)
        )
    if customer is None:
        customer = await db.scalar(
            select(Customer).where(
                Customer.company_name == payload.customer_name.strip(), Customer.tenant_id == tenant_id
            )
        )
    if customer is not None:
        order.customer_id = customer.id

    calc = calculate_azar_taimaz_pricing(payload)

    proforma = await db.scalar(
        select(ProformaInvoice).where(ProformaInvoice.id == order.proforma_id, ProformaInvoice.tenant_id == tenant_id)
    )
    if proforma is not None:
        proforma.customer_id = order.customer_id
        proforma.product_title = payload.product_title.strip()
        proforma.quantity_labels = payload.quantity_labels
        proforma.is_official_vat = calc["is_official"]
        proforma.spec_json = payload.model_dump(mode="json")
        proforma.unit_price_per_label_irr = calc["unit_price_per_label_irr"]
        proforma.subtotal_irr = calc["subtotal_irr"]
        proforma.vat_irr = calc["vat_amount_irr"]
        proforma.grand_total_irr = calc["grand_total_irr"]

    order_details = payload.model_dump(mode="json")
    order_details["pricing_breakdown"] = {
        "required_square_meters": str(calc["required_square_meters"]),
        "unit_price_per_label_irr": str(calc["unit_price_per_label_irr"]),
        "subtotal_irr": str(calc["subtotal_irr"]),
        "vat_amount_irr": str(calc["vat_amount_irr"]),
        "plate_and_tooling_cost_irr": str(calc["plate_and_tooling_cost_irr"]),
        "grand_total_irr": str(calc["grand_total_irr"]),
        "invoice_type": "رسمی (با ارزش افزوده)" if calc["is_official"] else "غیر رسمی (مدیریتی)",
    }
    # Clear rejection flags on resubmission
    order_details["is_rejected"] = False
    order_details["needs_revision"] = False

    order.product_title = payload.product_title.strip()
    order.quantity_labels = payload.quantity_labels
    order.invoice_type = payload.invoice_type
    order.unit_price_per_label_irr = calc["unit_price_per_label_irr"]
    order.total_price_irr = calc["grand_total_irr"]
    order.vat_amount_irr = calc["vat_amount_irr"]
    order.plate_and_tooling_cost_irr = payload.plate_and_tooling_cost_irr
    order.payment_terms_text = payload.payment_terms_text
    order.delivery_time_text = payload.delivery_time_text
    order.management_notes = payload.management_notes
    order.order_form_details = order_details
    order.notes = payload.management_notes
    order.ceo_approved = False
    order.finance_gate_passed = False
    order.station_status = OrderStationStatus.PENDING_CEO_APPROVAL.value
    await db.flush()
    return order


def build_tracking_timeline(order: SalesOrder) -> list[dict[str, object]]:
    stations = [
        OrderStationStatus.PENDING_CEO_APPROVAL,
        OrderStationStatus.IN_PREPRESS,
        OrderStationStatus.PENDING_PROOF_APPROVAL,
        OrderStationStatus.WAITING_TOOLING,
        OrderStationStatus.READY_FOR_PLANNING,
        OrderStationStatus.SCHEDULED,
        OrderStationStatus.PRINTING,
        OrderStationStatus.CURING_ROOM,
        OrderStationStatus.SLITTING,
        OrderStationStatus.READY_TO_DISPATCH,
        OrderStationStatus.DISPATCHED,
    ]
    st = OrderStationStatus(order.station_status)
    current_idx = stations.index(st) if st in stations else 0
    return [
        {
            "status": s.value,
            "label_fa": STATION_LABELS_FA[s],
            "passed": i <= current_idx,
            "is_current": i == current_idx,
        }
        for i, s in enumerate(stations)
    ]

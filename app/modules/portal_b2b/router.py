from __future__ import annotations

import hashlib
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.storage import get_storage
from app.modules.crm.models import Customer
from app.modules.finance.models import FinancialInvoice, SayadiCheck, TreasuryTransaction
from app.modules.finance.schemas import CheckStatus, TxCategory, TxDirection
from app.modules.finance.service import q2, recompute_customer_credit_state, sync_invoice_balance
from app.modules.master_data.models import ToolingAsset
from app.modules.orders.models import SalesOrder
from app.modules.orders.schemas import STATION_LABELS_FA, OrderStationStatus
from app.modules.orders.service import build_tracking_timeline, create_order_with_prepress
from app.modules.portal_b2b.schemas import (
    PortalCheckCreateRequest,
    PortalCoaRollItem,
    PortalCustomerProfileResponse,
    PortalDispatchSummary,
    PortalFinancialInvoiceItem,
    PortalOneClickReorderRequest,
    PortalOnlinePaymentRequest,
    PortalOrderResponse,
    PortalOrderTrackingResponse,
    PortalProformaResponse,
    PortalProofSignRequest,
    PortalProofViewResponse,
    PortalSayadiCheckItem,
    PortalToolingResponse,
    PortalWalletResponse,
)
from app.modules.prepress.models import PrepressRecord
from app.modules.prepress.preflight import analyze_artwork_bytes
from app.modules.warehouse.models import DispatchNote, FinishedRollPackage
from app.modules.pricing.calculator import (
    MachinePricingProfile,
    ResolvedLayer,
    calculate_proforma_pricing,
)
from app.modules.pricing.models import ProformaInvoice
from app.modules.pricing.schemas import FinishingOp
from app.modules.tenants.models import Tenant
from app.security.audit import record_audit_log
from app.security.dependencies import require_b2b_portal_actor
from app.security.rbac import ActorContext

router = APIRouter(tags=["B2B Customer Portal (Isolated)"])


def _to_portal_proforma(p: ProformaInvoice) -> PortalProformaResponse:
    return PortalProformaResponse(
        id=p.id,
        proforma_number=p.proforma_number,
        product_title=p.product_title,
        product_type=p.product_type,
        quantity_labels=p.quantity_labels,
        is_official_vat=p.is_official_vat,
        status=p.status,
        finished_net_weight_kg=p.finished_net_weight_kg,
        net_linear_meters=p.net_linear_meters,
        unit_price_per_kg_irr=p.unit_price_per_kg_irr,
        unit_price_per_label_irr=p.unit_price_per_label_irr,
        unit_price_per_meter_irr=p.unit_price_per_meter_irr,
        subtotal_irr=p.subtotal_irr,
        vat_irr=p.vat_irr,
        grand_total_irr=p.grand_total_irr,
        created_at=p.created_at,
    )


def _to_portal_order(o: SalesOrder) -> PortalOrderResponse:
    st = OrderStationStatus(o.station_status)
    return PortalOrderResponse(
        id=o.id,
        order_number=o.order_number,
        proforma_id=o.proforma_id,
        job_type=o.job_type,
        product_title=o.product_title,
        product_type=o.product_type,
        quantity_labels=o.quantity_labels,
        target_weight_kg=o.target_weight_kg,
        tooling_id=o.tooling_id,
        station_status=o.station_status,
        station_label_fa=STATION_LABELS_FA[st],
        finance_gate_passed=o.finance_gate_passed,
        proof_approved=o.proof_approved,
        prepress_approved=o.prepress_approved,
        created_at=o.created_at,
    )


def _to_portal_proof(order: SalesOrder, rec: PrepressRecord) -> PortalProofViewResponse:
    return PortalProofViewResponse(
        order_id=order.id,
        order_number=order.order_number,
        artwork_filename=rec.artwork_filename,
        preflight_status=rec.preflight_status,
        preflight_summary=rec.preflight_report_json or {},
        proof_sheet_filename=rec.proof_sheet_filename,
        proof_sheet_sha256=rec.proof_sheet_sha256,
        proof_notes=rec.proof_notes,
        proof_sent_at=rec.proof_sent_at,
        proof_approved=order.proof_approved,
        customer_signer_name=rec.customer_signer_name,
        customer_signed_at=rec.customer_signed_at,
        customer_signature_hash=rec.customer_signature_hash,
    )


@router.get("/profile", response_model=PortalCustomerProfileResponse)
async def get_portal_profile(
    actor: ActorContext = Depends(require_b2b_portal_actor),
    db: AsyncSession = Depends(get_db),
) -> PortalCustomerProfileResponse:
    cust = await db.scalar(
        select(Customer).where(
            Customer.id == actor.customer_id,
            Customer.tenant_id == actor.tenant_id,
        )
    )
    if cust is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    return PortalCustomerProfileResponse(
        id=cust.id,
        company_name=cust.company_name,
        contact_name=cust.contact_name,
        phone=cust.phone,
        email=cust.email,
        industry=cust.industry,
        packaging_machine_type=cust.packaging_machine_type,
        unwind_direction_standard=cust.unwind_direction_standard,
        credit_blocked=cust.credit_blocked,
    )


@router.get("/proformas", response_model=list[PortalProformaResponse])
async def list_own_proformas(
    actor: ActorContext = Depends(require_b2b_portal_actor),
    db: AsyncSession = Depends(get_db),
) -> list[PortalProformaResponse]:
    rows = (
        await db.scalars(
            select(ProformaInvoice)
            .where(
                ProformaInvoice.tenant_id == actor.tenant_id,
                ProformaInvoice.customer_id == actor.customer_id,
            )
            .order_by(ProformaInvoice.created_at.desc())
        )
    ).all()
    return [_to_portal_proforma(r) for r in rows]


@router.post("/proformas/{proforma_id}/approve", response_model=PortalProformaResponse)
async def approve_proforma_online(
    proforma_id: uuid.UUID,
    actor: ActorContext = Depends(require_b2b_portal_actor),
    db: AsyncSession = Depends(get_db),
) -> PortalProformaResponse:
    proforma = await db.scalar(
        select(ProformaInvoice).where(
            ProformaInvoice.id == proforma_id,
            ProformaInvoice.tenant_id == actor.tenant_id,
            ProformaInvoice.customer_id == actor.customer_id,
        )
    )
    if proforma is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proforma not found.")

    before_status = proforma.status
    proforma.status = "CUSTOMER_APPROVED"
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="B2B_PROFORMA_APPROVED",
        resource_type="proforma_invoice",
        resource_id=proforma.id,
        before_state={"status": before_status},
        after_state={"status": proforma.status},
    )
    await db.commit()
    await db.refresh(proforma)
    return _to_portal_proforma(proforma)


@router.get("/tooling", response_model=list[PortalToolingResponse])
async def list_own_active_tooling(
    actor: ActorContext = Depends(require_b2b_portal_actor),
    db: AsyncSession = Depends(get_db),
) -> list[PortalToolingResponse]:
    rows = (
        await db.scalars(
            select(ToolingAsset)
            .where(
                ToolingAsset.tenant_id == actor.tenant_id,
                ToolingAsset.customer_id == actor.customer_id,
                ToolingAsset.health_status == "ACTIVE",
            )
            .order_by(ToolingAsset.code.asc())
        )
    ).all()
    return [
        PortalToolingResponse(
            id=r.id,
            code=r.code,
            tool_type=r.tool_type,
            name=r.name,
            health_status=r.health_status,
        )
        for r in rows
    ]


@router.post(
    "/reorder",
    response_model=PortalOrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="1-Click Reorder using an existing active customer plate/cylinder",
)
async def one_click_reorder(
    payload: PortalOneClickReorderRequest,
    actor: ActorContext = Depends(require_b2b_portal_actor),
    db: AsyncSession = Depends(get_db),
) -> PortalOrderResponse:
    tooling = await db.scalar(
        select(ToolingAsset).where(
            ToolingAsset.id == payload.tooling_id,
            ToolingAsset.tenant_id == actor.tenant_id,
            ToolingAsset.customer_id == actor.customer_id,
            ToolingAsset.health_status == "ACTIVE",
        )
    )
    if tooling is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active tooling not found for your account.",
        )

    customer = await db.scalar(
        select(Customer).where(
            Customer.id == actor.customer_id, Customer.tenant_id == actor.tenant_id
        )
    )
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    # Reuse latest customer proforma spec when available, else sensible default spec for active tooling
    prev_pf = await db.scalar(
        select(ProformaInvoice)
        .where(
            ProformaInvoice.tenant_id == actor.tenant_id,
            ProformaInvoice.customer_id == actor.customer_id,
        )
        .order_by(ProformaInvoice.created_at.desc())
    )

    tenant = await db.scalar(select(Tenant).where(Tenant.id == actor.tenant_id))
    t_cfg = tenant.settings_json if tenant else {}

    if prev_pf and prev_pf.spec_json.get("layers"):
        raw_spec = prev_pf.spec_json
        layers = [
            ResolvedLayer(
                name=str(l.get("name", "BOPP 20")),
                thickness_um=Decimal(str(l.get("thickness_um", "20"))),
                density_g_cm3=Decimal(str(l.get("density_g_cm3", "0.905"))),
                cost_per_kg_irr=Decimal(str(l.get("cost_per_kg_irr") or "1900000")),
            )
            for l in raw_spec["layers"]
        ]
        label_w = Decimal(str(raw_spec.get("label_width_mm", "95")))
        label_l = Decimal(str(raw_spec.get("label_length_mm", "120")))
        color_count = int(raw_spec.get("color_count", 4))
        product_type = str(raw_spec.get("product_type", "CELLOPHANE_WRAP"))
        finishing_ops = [FinishingOp(op) for op in raw_spec.get("finishing_ops", [])]
    else:
        layers = [
            ResolvedLayer("BOPP 20 mic", Decimal("20"), Decimal("0.905"), Decimal("1900000"))
        ]
        label_w = Decimal("95")
        label_l = Decimal("120")
        color_count = 4
        product_type = "CELLOPHANE_WRAP"
        finishing_ops = []

    quote = calculate_proforma_pricing(
        layers=layers,
        label_width_mm=label_w,
        label_length_mm=label_l,
        gap_across_mm=Decimal("3"),
        gap_around_mm=Decimal("3"),
        side_trim_total_mm=Decimal("20"),
        quantity_labels=payload.quantity_labels,
        color_count=color_count,
        candidate_roll_widths_mm=[600, 800, 1000],
        machine=MachinePricingProfile(
            max_web_width_mm=1200,
            setup_waste_base_meters=Decimal(str(t_cfg.get("default_setup_waste_meters_base", "80"))),
            setup_waste_per_color_meters=Decimal(
                str(t_cfg.get("default_setup_waste_meters_per_color", "35"))
            ),
            running_waste_pct=Decimal(str(t_cfg.get("default_running_waste_pct", "3.5"))),
            hourly_overhead_cost_irr=Decimal("2500000"),
        ),
        cylinder_circumference_mm=tooling.cylinder_circumference_mm,
        finishing_ops=finishing_ops,
        lamination_waste_pct=Decimal(str(t_cfg.get("default_lamination_waste_pct", "2.0"))),
        tooling_amortization_irr=Decimal("0"),
        profit_margin_pct=Decimal(str(t_cfg.get("default_profit_margin_pct", "18.0"))),
        vat_rate_pct=Decimal(str(t_cfg.get("vat_rate_pct", "10.0"))),
        is_official_vat=payload.is_official_vat,
        include_internal_cost=True,
    )

    pf_count = await db.scalar(
        select(func.count(ProformaInvoice.id)).where(
            ProformaInvoice.tenant_id == actor.tenant_id
        )
    )
    proforma = ProformaInvoice(
        tenant_id=actor.tenant_id,
        proforma_number=f"PF-{int(pf_count or 0) + 1:06d}",
        customer_id=customer.id,
        created_by_user_id=actor.user_id,
        assigned_sales_user_id=customer.assigned_sales_user_id,
        product_title=f"تکرار سفارش - {tooling.name}",
        product_type=product_type,
        quantity_labels=payload.quantity_labels,
        is_official_vat=payload.is_official_vat,
        status="CUSTOMER_APPROVED",
        spec_json={"source": "1_CLICK_REORDER", "tooling_code": tooling.code},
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
    db.add(proforma)
    await db.flush()

    order = await create_order_with_prepress(
        db,
        tenant_id=actor.tenant_id,
        proforma=proforma,
        job_type="REPEAT_JOB",
        tooling_id=tooling.id,
        notes=payload.notes,
    )
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="B2B_ONE_CLICK_REORDER",
        resource_type="sales_order",
        resource_id=order.id,
        after_state={
            "order_number": order.order_number,
            "tooling_code": tooling.code,
            "quantity_labels": payload.quantity_labels,
        },
    )
    await db.commit()
    await db.refresh(order)
    return _to_portal_order(order)


@router.get("/orders", response_model=list[PortalOrderResponse])
async def list_own_orders(
    actor: ActorContext = Depends(require_b2b_portal_actor),
    db: AsyncSession = Depends(get_db),
) -> list[PortalOrderResponse]:
    rows = (
        await db.scalars(
            select(SalesOrder)
            .where(
                SalesOrder.tenant_id == actor.tenant_id,
                SalesOrder.customer_id == actor.customer_id,
            )
            .order_by(SalesOrder.created_at.desc())
        )
    ).all()
    return [_to_portal_order(r) for r in rows]


@router.get("/orders/{order_id}/tracking", response_model=PortalOrderTrackingResponse)
async def get_live_order_tracking(
    order_id: uuid.UUID,
    actor: ActorContext = Depends(require_b2b_portal_actor),
    db: AsyncSession = Depends(get_db),
) -> PortalOrderTrackingResponse:
    order = await db.scalar(
        select(SalesOrder).where(
            SalesOrder.id == order_id,
            SalesOrder.tenant_id == actor.tenant_id,
            SalesOrder.customer_id == actor.customer_id,
        )
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    st = OrderStationStatus(order.station_status)
    return PortalOrderTrackingResponse(
        order_id=order.id,
        order_number=order.order_number,
        current_station=order.station_status,
        current_station_label_fa=STATION_LABELS_FA[st],
        timeline=build_tracking_timeline(order),
    )


@router.post("/orders/{order_id}/artwork", response_model=PortalProofViewResponse)
async def upload_customer_artwork(
    order_id: uuid.UUID,
    file: UploadFile = File(...),
    actor: ActorContext = Depends(require_b2b_portal_actor),
    db: AsyncSession = Depends(get_db),
) -> PortalProofViewResponse:
    order = await db.scalar(
        select(SalesOrder).where(
            SalesOrder.id == order_id,
            SalesOrder.tenant_id == actor.tenant_id,
            SalesOrder.customer_id == actor.customer_id,
        )
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    data = await file.read()
    if not data:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Empty file.")

    rec = await db.scalar(
        select(PrepressRecord).where(
            PrepressRecord.order_id == order.id,
            PrepressRecord.tenant_id == actor.tenant_id,
        )
    )
    if rec is None:
        rec = PrepressRecord(
            tenant_id=actor.tenant_id, order_id=order.id, tooling_mode=order.job_type
        )
        db.add(rec)
        await db.flush()

    key, sha256 = get_storage().save_bytes(
        tenant_id=actor.tenant_id,
        folder="customer_artwork",
        filename=file.filename or "design.pdf",
        data=data,
    )
    auto_report = analyze_artwork_bytes(file.filename or "design.pdf", data)

    rec.artwork_filename = file.filename or "design.pdf"
    rec.artwork_storage_key = key
    rec.artwork_sha256 = sha256
    rec.artwork_uploaded_at = datetime.now(timezone.utc)
    rec.preflight_report_json = {"automated": auto_report}

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="B2B_ARTWORK_UPLOADED",
        resource_type="prepress_record",
        resource_id=rec.id,
        after_state={"filename": rec.artwork_filename, "sha256": sha256},
    )
    await db.commit()
    await db.refresh(rec)

    return _to_portal_proof(order, rec)


@router.get("/orders/{order_id}/proof", response_model=PortalProofViewResponse)
async def get_proof_for_customer(
    order_id: uuid.UUID,
    actor: ActorContext = Depends(require_b2b_portal_actor),
    db: AsyncSession = Depends(get_db),
) -> PortalProofViewResponse:
    order = await db.scalar(
        select(SalesOrder).where(
            SalesOrder.id == order_id,
            SalesOrder.tenant_id == actor.tenant_id,
            SalesOrder.customer_id == actor.customer_id,
        )
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    rec = await db.scalar(
        select(PrepressRecord).where(
            PrepressRecord.order_id == order.id, PrepressRecord.tenant_id == actor.tenant_id
        )
    )
    if rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prepress record not found.")

    return _to_portal_proof(order, rec)


@router.post("/orders/{order_id}/proof/sign", response_model=PortalProofViewResponse)
async def sign_proof_digitally(
    order_id: uuid.UUID,
    payload: PortalProofSignRequest,
    request: Request,
    actor: ActorContext = Depends(require_b2b_portal_actor),
    db: AsyncSession = Depends(get_db),
) -> PortalProofViewResponse:
    if not payload.legal_acknowledgment_accepted:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Legal acknowledgment must be accepted before signing print proof.",
        )

    order = await db.scalar(
        select(SalesOrder).where(
            SalesOrder.id == order_id,
            SalesOrder.tenant_id == actor.tenant_id,
            SalesOrder.customer_id == actor.customer_id,
        )
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    rec = await db.scalar(
        select(PrepressRecord).where(
            PrepressRecord.order_id == order.id, PrepressRecord.tenant_id == actor.tenant_id
        )
    )
    if rec is None or rec.proof_sent_at is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Prepress proof sheet has not been published yet.",
        )

    signed_at = datetime.now(timezone.utc)
    raw_sig = (
        f"{order.id}|{rec.proof_sheet_sha256 or rec.artwork_sha256 or 'PROOF'}|"
        f"{payload.signer_full_name.strip()}|{signed_at.isoformat()}"
    )
    sig_hash = hashlib.sha256(raw_sig.encode("utf-8")).hexdigest()

    rec.customer_signed_by_user_id = actor.user_id
    rec.customer_signer_name = payload.signer_full_name.strip()
    rec.customer_signed_at = signed_at
    rec.customer_signature_hash = sig_hash
    rec.customer_signature_ip = request.client.host if request.client else None
    rec.legal_acknowledgment_accepted = True

    order.proof_approved = True
    order.station_status = OrderStationStatus.WAITING_TOOLING.value

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="B2B_PROOF_DIGITALLY_SIGNED",
        resource_type="prepress_record",
        resource_id=rec.id,
        after_state={
            "order_id": order.id,
            "signer": rec.customer_signer_name,
            "signature_hash": sig_hash,
        },
        ip_address=rec.customer_signature_ip,
    )
    await db.commit()
    await db.refresh(rec)

    return _to_portal_proof(order, rec)


@router.get("/orders/{order_id}/coa", response_model=list[PortalCoaRollItem])
async def list_order_coa_certificates(
    order_id: uuid.UUID,
    actor: ActorContext = Depends(require_b2b_portal_actor),
    db: AsyncSession = Depends(get_db),
) -> list[PortalCoaRollItem]:
    order = await db.scalar(
        select(SalesOrder).where(
            SalesOrder.id == order_id,
            SalesOrder.tenant_id == actor.tenant_id,
            SalesOrder.customer_id == actor.customer_id,
        )
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    rows = (
        await db.scalars(
            select(FinishedRollPackage)
            .where(
                FinishedRollPackage.tenant_id == actor.tenant_id,
                FinishedRollPackage.order_id == order.id,
                FinishedRollPackage.qc_status == "COA_APPROVED",
            )
            .order_by(FinishedRollPackage.slit_roll_barcode.asc())
        )
    ).all()
    return [
        PortalCoaRollItem(
            slit_roll_barcode=r.slit_roll_barcode,
            slit_width_mm=r.slit_width_mm,
            roll_length_m=r.roll_length_m,
            estimated_label_count=r.estimated_label_count,
            unwind_direction=r.unwind_direction,
            net_weight_kg=r.net_weight_kg,
            gross_weight_kg=r.gross_weight_kg,
            qc_status=r.qc_status,
            coa_certificate_no=r.coa_certificate_no,
            coa_issued_at=r.coa_issued_at,
            coa_notes=r.coa_notes,
        )
        for r in rows
    ]


@router.get("/orders/{order_id}/dispatch", response_model=list[PortalDispatchSummary])
async def list_order_dispatch_notes(
    order_id: uuid.UUID,
    actor: ActorContext = Depends(require_b2b_portal_actor),
    db: AsyncSession = Depends(get_db),
) -> list[PortalDispatchSummary]:
    order = await db.scalar(
        select(SalesOrder).where(
            SalesOrder.id == order_id,
            SalesOrder.tenant_id == actor.tenant_id,
            SalesOrder.customer_id == actor.customer_id,
        )
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    notes = (
        await db.scalars(
            select(DispatchNote)
            .where(
                DispatchNote.tenant_id == actor.tenant_id,
                DispatchNote.order_id == order.id,
            )
            .order_by(DispatchNote.created_at.desc())
        )
    ).all()
    return [
        PortalDispatchSummary(
            dispatch_number=n.dispatch_number,
            total_net_weight_kg=n.total_net_weight_kg,
            total_gross_weight_kg=n.total_gross_weight_kg,
            roll_count=n.roll_count,
            status=n.status,
            vehicle_plate=n.vehicle_plate,
            driver_name=n.driver_name,
            waybill_number=n.waybill_number,
            dispatched_at=n.dispatched_at,
        )
        for n in notes
    ]


@router.get("/wallet", response_model=PortalWalletResponse)
async def get_customer_wallet_and_statements(
    actor: ActorContext = Depends(require_b2b_portal_actor),
    db: AsyncSession = Depends(get_db),
) -> PortalWalletResponse:
    customer = await db.scalar(
        select(Customer).where(Customer.id == actor.customer_id, Customer.tenant_id == actor.tenant_id)
    )
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    invs = (
        await db.scalars(
            select(FinancialInvoice)
            .where(
                FinancialInvoice.tenant_id == actor.tenant_id,
                FinancialInvoice.customer_id == customer.id,
            )
            .order_by(FinancialInvoice.created_at.desc())
        )
    ).all()
    checks = (
        await db.scalars(
            select(SayadiCheck)
            .where(
                SayadiCheck.tenant_id == actor.tenant_id,
                SayadiCheck.customer_id == customer.id,
            )
            .order_by(SayadiCheck.due_date.asc(), SayadiCheck.created_at.desc())
        )
    ).all()

    total_inv = q2(
        sum((Decimal(i.grand_total_irr) for i in invs if i.status != "CANCELLED"), Decimal("0.00"))
    )
    total_paid = q2(
        sum(
            (
                Decimal(i.paid_amount_irr) + Decimal(i.prepayment_credited_irr)
                for i in invs
                if i.status != "CANCELLED"
            ),
            Decimal("0.00"),
        )
    )

    return PortalWalletResponse(
        company_name=customer.company_name,
        credit_limit_irr=customer.credit_limit_irr,
        current_debt_irr=customer.current_debt_irr,
        credit_blocked=customer.credit_blocked,
        total_invoiced_irr=total_inv,
        total_paid_irr=total_paid,
        invoices=[
            PortalFinancialInvoiceItem(
                id=i.id,
                invoice_number=i.invoice_number,
                ledger_type=i.ledger_type,
                order_id=i.order_id,
                status=i.status,
                scale_net_weight_kg=i.scale_net_weight_kg,
                subtotal_irr=i.subtotal_irr,
                vat_irr=i.vat_irr,
                grand_total_irr=i.grand_total_irr,
                paid_amount_irr=i.paid_amount_irr,
                prepayment_credited_irr=i.prepayment_credited_irr,
                remaining_balance_irr=i.remaining_balance_irr,
                moadian_status=i.moadian_status,
                moadian_tax_id_22=i.moadian_tax_id_22,
                issued_at=i.issued_at,
            )
            for i in invs
        ],
        checks=[
            PortalSayadiCheckItem(
                id=c.id,
                sayadi_id_16=c.sayadi_id_16,
                bank_name=c.bank_name,
                check_number=c.check_number,
                amount_irr=c.amount_irr,
                due_date=c.due_date,
                receipt_image_filename=c.receipt_image_filename,
                status=c.status,
                bounced_reason=c.bounced_reason,
                created_at=c.created_at,
            )
            for c in checks
        ],
    )


@router.post("/checks", response_model=PortalSayadiCheckItem, status_code=status.HTTP_201_CREATED)
async def submit_portal_sayadi_check(
    payload: PortalCheckCreateRequest,
    actor: ActorContext = Depends(require_b2b_portal_actor),
    db: AsyncSession = Depends(get_db),
) -> PortalSayadiCheckItem:
    dup = await db.scalar(
        select(SayadiCheck).where(
            SayadiCheck.tenant_id == actor.tenant_id,
            SayadiCheck.sayadi_id_16 == payload.sayadi_id_16,
        )
    )
    if dup is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A Sayadi check with this 16-digit identifier is already registered.",
        )

    if payload.invoice_id:
        inv = await db.scalar(
            select(FinancialInvoice).where(
                FinancialInvoice.id == payload.invoice_id,
                FinancialInvoice.tenant_id == actor.tenant_id,
                FinancialInvoice.customer_id == actor.customer_id,
            )
        )
        if inv is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")

    chk = SayadiCheck(
        tenant_id=actor.tenant_id,
        sayadi_id_16=payload.sayadi_id_16,
        customer_id=actor.customer_id,
        order_id=payload.order_id,
        invoice_id=payload.invoice_id,
        registered_by_user_id=actor.user_id,
        bank_name=payload.bank_name,
        check_number=payload.check_number,
        amount_irr=q2(payload.amount_irr),
        due_date=payload.due_date,
        receipt_image_filename=payload.receipt_image_filename or f"sayadi_{payload.sayadi_id_16}.jpg",
        status=CheckStatus.REGISTERED.value,
    )
    db.add(chk)
    await db.flush()
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="B2B_SAYADI_CHECK_SUBMITTED",
        resource_type="sayadi_check",
        resource_id=chk.id,
        after_state={"sayadi_id_16": chk.sayadi_id_16, "amount_irr": chk.amount_irr},
    )
    await db.commit()
    await db.refresh(chk)
    return PortalSayadiCheckItem(
        id=chk.id,
        sayadi_id_16=chk.sayadi_id_16,
        bank_name=chk.bank_name,
        check_number=chk.check_number,
        amount_irr=chk.amount_irr,
        due_date=chk.due_date,
        receipt_image_filename=chk.receipt_image_filename,
        status=chk.status,
        bounced_reason=chk.bounced_reason,
        created_at=chk.created_at,
    )


@router.post("/payments/online", response_model=PortalFinancialInvoiceItem)
async def execute_portal_online_payment(
    payload: PortalOnlinePaymentRequest,
    actor: ActorContext = Depends(require_b2b_portal_actor),
    db: AsyncSession = Depends(get_db),
) -> PortalFinancialInvoiceItem:
    inv = await db.scalar(
        select(FinancialInvoice).where(
            FinancialInvoice.id == payload.invoice_id,
            FinancialInvoice.tenant_id == actor.tenant_id,
            FinancialInvoice.customer_id == actor.customer_id,
        )
    )
    if inv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")
    if inv.status == "CANCELLED":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Invoice is cancelled.")

    inv.paid_amount_irr = q2(Decimal(inv.paid_amount_irr) + Decimal(payload.amount_irr))
    sync_invoice_balance(inv)

    tx_cnt = await db.scalar(
        select(func.count(TreasuryTransaction.id)).where(
            TreasuryTransaction.tenant_id == actor.tenant_id
        )
    )
    ref_code = f"PAY-ONL-{int(tx_cnt or 0) + 1:06d}"
    db.add(
        TreasuryTransaction(
            tenant_id=actor.tenant_id,
            transaction_number=f"TRX-{int(tx_cnt or 0) + 1:06d}",
            book_type=inv.ledger_type,
            direction=TxDirection.INFLOW_CUSTOMER.value,
            category=TxCategory.ONLINE_PORTAL.value,
            customer_id=inv.customer_id,
            invoice_id=inv.id,
            recorded_by_user_id=actor.user_id,
            amount_irr=q2(payload.amount_irr),
            reference_no=ref_code,
            description=f"پرداخت آنلاین پرتال B2B ({payload.gateway_name}) بابت فاکتور {inv.invoice_number}",
            transaction_date=date.today(),
        )
    )
    customer = await db.scalar(select(Customer).where(Customer.id == actor.customer_id))
    if customer:
        await recompute_customer_credit_state(db, tenant_id=actor.tenant_id, customer=customer)

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="B2B_ONLINE_PAYMENT_COMPLETED",
        resource_type="financial_invoice",
        resource_id=inv.id,
        after_state={"reference": ref_code, "amount_irr": payload.amount_irr, "status": inv.status},
    )
    await db.commit()
    await db.refresh(inv)
    return PortalFinancialInvoiceItem(
        id=inv.id,
        invoice_number=inv.invoice_number,
        ledger_type=inv.ledger_type,
        order_id=inv.order_id,
        status=inv.status,
        scale_net_weight_kg=inv.scale_net_weight_kg,
        subtotal_irr=inv.subtotal_irr,
        vat_irr=inv.vat_irr,
        grand_total_irr=inv.grand_total_irr,
        paid_amount_irr=inv.paid_amount_irr,
        prepayment_credited_irr=inv.prepayment_credited_irr,
        remaining_balance_irr=inv.remaining_balance_irr,
        moadian_status=inv.moadian_status,
        moadian_tax_id_22=inv.moadian_tax_id_22,
        issued_at=inv.issued_at,
    )

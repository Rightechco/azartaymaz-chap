from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.crm.models import Customer
from app.modules.finance.models import (
    FinancialInvoice,
    JobCostingSnapshot,
    MoadianSubmission,
    SayadiCheck,
    TreasuryTransaction,
)
from app.modules.finance.schemas import (
    CheckStatus,
    CreditUnblockRequest,
    CustomerCreditStatusResponse,
    CustomerProfitabilityItem,
    DualLedgerSummaryResponse,
    FinancialInvoiceResponse,
    InvoiceFromOrderRequest,
    InvoiceSettleRequest,
    JobCostingResponse,
    LedgerType,
    MoadianSubmissionResponse,
    MoadianSubmissionType,
    MoadianSubmitRequest,
    SayadiCheckCreateRequest,
    SayadiCheckResponse,
    SayadiCheckStatusRequest,
    TreasuryTransactionCreateRequest,
    TreasuryTransactionResponse,
    TxCategory,
    TxDirection,
)
from app.modules.finance.service import (
    build_moadian_payload_signature,
    compute_actual_job_costing,
    compute_moadian_tax_id_22,
    get_tenant_fiscal_settings,
    q2,
    recompute_customer_credit_state,
    resolve_order_scale_weight,
    sync_invoice_balance,
)
from app.modules.orders.models import JobCard, SalesOrder
from app.modules.pricing.models import ProformaInvoice
from app.security.audit import record_audit_log
from app.security.dependencies import require_any_permission, require_permissions
from app.security.rbac import ActorContext

router = APIRouter(prefix="/finance", tags=["Phase 4: Dual-Ledger Finance, Costing & Moadian"])


def _ensure_book_access(actor: ActorContext, book: LedgerType | str, *, write: bool = False) -> None:
    book_val = book.value if isinstance(book, LedgerType) else book
    if book_val == LedgerType.MANAGEMENT_INTERNAL.value:
        perm = "finance:management_book:write" if write else "finance:management_book:read"
        if not actor.has_permission(perm):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Management Book (non-official ledger) is restricted to Finance Manager and CEO.",
            )
    else:
        perm = "finance:tax_book:write" if write else "finance:tax_book:read"
        if not actor.has_permission(perm):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission '{perm}' for Official Tax Book.",
            )


def _to_invoice_response(
    inv: FinancialInvoice,
    *,
    order: SalesOrder | None = None,
    customer: Customer | None = None,
) -> FinancialInvoiceResponse:
    return FinancialInvoiceResponse(
        id=inv.id,
        invoice_number=inv.invoice_number,
        ledger_type=inv.ledger_type,
        order_id=inv.order_id,
        order_number=order.order_number if order else None,
        customer_id=inv.customer_id,
        customer_name=customer.company_name if customer else None,
        dispatch_note_id=inv.dispatch_note_id,
        status=inv.status,
        ordered_weight_kg=inv.ordered_weight_kg,
        scale_net_weight_kg=inv.scale_net_weight_kg,
        weight_variance_pct=inv.weight_variance_pct,
        within_10pct_tolerance=inv.within_10pct_tolerance,
        unit_price_per_kg_irr=inv.unit_price_per_kg_irr,
        subtotal_irr=inv.subtotal_irr,
        vat_irr=inv.vat_irr,
        grand_total_irr=inv.grand_total_irr,
        prepayment_credited_irr=inv.prepayment_credited_irr,
        paid_amount_irr=inv.paid_amount_irr,
        remaining_balance_irr=inv.remaining_balance_irr,
        commodity_code_13=inv.commodity_code_13,
        buyer_national_id=inv.buyer_national_id,
        buyer_economic_code=inv.buyer_economic_code,
        moadian_status=inv.moadian_status,
        moadian_tax_id_22=inv.moadian_tax_id_22,
        moadian_ref_no=inv.moadian_ref_no,
        issued_at=inv.issued_at,
        notes=inv.notes,
        created_at=inv.created_at,
    )


def _to_check_response(chk: SayadiCheck, customer: Customer | None = None) -> SayadiCheckResponse:
    return SayadiCheckResponse(
        id=chk.id,
        sayadi_id_16=chk.sayadi_id_16,
        customer_id=chk.customer_id,
        customer_name=customer.company_name if customer else None,
        order_id=chk.order_id,
        invoice_id=chk.invoice_id,
        bank_name=chk.bank_name,
        branch_name=chk.branch_name,
        account_number=chk.account_number,
        check_number=chk.check_number,
        amount_irr=chk.amount_irr,
        due_date=chk.due_date,
        receipt_image_filename=chk.receipt_image_filename,
        status=chk.status,
        cleared_or_bounced_at=chk.cleared_or_bounced_at,
        bounced_reason=chk.bounced_reason,
        notes=chk.notes,
        created_at=chk.created_at,
    )


def _to_tx_response(
    tx: TreasuryTransaction, customer: Customer | None = None
) -> TreasuryTransactionResponse:
    return TreasuryTransactionResponse(
        id=tx.id,
        transaction_number=tx.transaction_number,
        book_type=tx.book_type,
        direction=tx.direction,
        category=tx.category,
        customer_id=tx.customer_id,
        customer_name=customer.company_name if customer else None,
        invoice_id=tx.invoice_id,
        amount_irr=tx.amount_irr,
        reference_no=tx.reference_no,
        description=tx.description,
        transaction_date=tx.transaction_date,
        created_at=tx.created_at,
    )


def _to_costing_response(
    snap: JobCostingSnapshot,
    *,
    jc: JobCard | None = None,
    order: SalesOrder | None = None,
    customer: Customer | None = None,
) -> JobCostingResponse:
    return JobCostingResponse(
        id=snap.id,
        job_card_id=snap.job_card_id,
        job_card_number=jc.job_card_number if jc else None,
        order_id=snap.order_id,
        order_number=order.order_number if order else None,
        customer_id=snap.customer_id,
        customer_name=customer.company_name if customer else None,
        product_title=order.product_title if order else None,
        estimated_cost_irr=snap.estimated_cost_irr,
        actual_film_kg=snap.actual_film_kg,
        actual_film_cost_irr=snap.actual_film_cost_irr,
        actual_scrap_meters=snap.actual_scrap_meters,
        actual_scrap_kg=snap.actual_scrap_kg,
        actual_scrap_cost_irr=snap.actual_scrap_cost_irr,
        actual_ink_solvent_kg=snap.actual_ink_solvent_kg,
        actual_ink_solvent_cost_irr=snap.actual_ink_solvent_cost_irr,
        actual_machine_hours=snap.actual_machine_hours,
        actual_machine_overhead_irr=snap.actual_machine_overhead_irr,
        tooling_amortization_irr=snap.tooling_amortization_irr,
        actual_total_cost_irr=snap.actual_total_cost_irr,
        cost_variance_irr=snap.cost_variance_irr,
        recognized_revenue_irr=snap.recognized_revenue_irr,
        actual_profit_irr=snap.actual_profit_irr,
        actual_margin_pct=snap.actual_margin_pct,
        computed_at=snap.computed_at,
        breakdown_json=snap.breakdown_json or {},
    )


# ---------------------------------------------------------------------------
# 1. Dual-Ledger Invoices (with +/-10% Over/Under-Run Scale Adjustment)
# ---------------------------------------------------------------------------


@router.post(
    "/invoices/from-order",
    response_model=FinancialInvoiceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Issue Official or Management Invoice auto-adjusted to final warehouse scale weight",
)
async def create_invoice_from_order(
    payload: InvoiceFromOrderRequest,
    actor: ActorContext = Depends(
        require_any_permission("finance:tax_book:write", "finance:management_book:write")
    ),
    db: AsyncSession = Depends(get_db),
) -> FinancialInvoiceResponse:
    _ensure_book_permission_or_403 = _ensure_book_access(actor, payload.ledger_type, write=True)
    order = await db.scalar(
        select(SalesOrder).where(
            SalesOrder.id == payload.order_id, SalesOrder.tenant_id == actor.tenant_id
        )
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sales order not found.")
    customer = await db.scalar(select(Customer).where(Customer.id == order.customer_id))
    proforma = await db.scalar(select(ProformaInvoice).where(ProformaInvoice.id == order.proforma_id))

    settings_map = await get_tenant_fiscal_settings(db, actor.tenant_id)
    tolerance_pct = Decimal(str(settings_map.get("delivery_tolerance_pct", "10.0")))
    vat_rate_pct = Decimal(str(settings_map.get("vat_rate_pct", "10.0")))

    scale_net_kg, dispatch_note_id = await resolve_order_scale_weight(
        db, tenant_id=actor.tenant_id, order=order
    )
    ordered_kg = (
        Decimal(order.target_weight_kg)
        if order.target_weight_kg and Decimal(order.target_weight_kg) > 0
        else (
            Decimal(proforma.finished_net_weight_kg)
            if proforma and Decimal(proforma.finished_net_weight_kg) > 0
            else Decimal("0.000")
        )
    )
    if ordered_kg > 0:
        variance_pct = q2(((scale_net_kg - ordered_kg) / ordered_kg) * Decimal("100"))
    else:
        variance_pct = Decimal("0.00")

    within_tol = abs(variance_pct) <= tolerance_pct

    # Unit price per kg from proforma, scaled by actual digital scale net weight
    unit_price_kg = (
        q2(Decimal(proforma.unit_price_per_kg_irr))
        if proforma and Decimal(proforma.unit_price_per_kg_irr) > 0
        else Decimal("3200000.00")
    )
    subtotal_irr = q2(scale_net_kg * unit_price_kg)
    vat_irr = (
        q2(subtotal_irr * (vat_rate_pct / Decimal("100")))
        if payload.ledger_type == LedgerType.OFFICIAL_TAX
        else Decimal("0.00")
    )
    grand_total_irr = q2(subtotal_irr + vat_irr)

    # Credit prepayment only once per order across active non-cancelled invoices
    existing_prepay_credited = Decimal(
        await db.scalar(
            select(func.coalesce(func.sum(FinancialInvoice.prepayment_credited_irr), 0)).where(
                FinancialInvoice.tenant_id == actor.tenant_id,
                FinancialInvoice.order_id == order.id,
                FinancialInvoice.status != "CANCELLED",
            )
        )
        or 0
    )
    available_prepay = max(
        Decimal("0.00"), Decimal(order.prepayment_amount_irr) - existing_prepay_credited
    )
    prepay_credit = q2(min(grand_total_irr, available_prepay))

    default_commodity = (
        str(settings_map.get("commodity_code_cellophane", "2720000000002"))
        if order.product_type == "CELLOPHANE_WRAP"
        else str(settings_map.get("commodity_code_label", "2720000000001"))
    )
    commodity_code = payload.commodity_code_13 or default_commodity

    prefix = "INV-TAX" if payload.ledger_type == LedgerType.OFFICIAL_TAX else "INV-MGT"
    cnt = await db.scalar(
        select(func.count(FinancialInvoice.id)).where(
            FinancialInvoice.tenant_id == actor.tenant_id,
            FinancialInvoice.ledger_type == payload.ledger_type.value,
        )
    )
    inv_number = f"{prefix}-{int(cnt or 0) + 1:06d}"

    now_utc = datetime.now(timezone.utc)
    inv = FinancialInvoice(
        tenant_id=actor.tenant_id,
        invoice_number=inv_number,
        ledger_type=payload.ledger_type.value,
        order_id=order.id,
        customer_id=order.customer_id,
        dispatch_note_id=dispatch_note_id,
        created_by_user_id=actor.user_id,
        ordered_weight_kg=ordered_kg,
        scale_net_weight_kg=scale_net_kg,
        weight_variance_pct=variance_pct,
        within_10pct_tolerance=within_tol,
        unit_price_per_kg_irr=unit_price_kg,
        subtotal_irr=subtotal_irr,
        vat_irr=vat_irr,
        grand_total_irr=grand_total_irr,
        prepayment_credited_irr=prepay_credit,
        paid_amount_irr=Decimal("0.00"),
        remaining_balance_irr=Decimal("0.00"),
        commodity_code_13=commodity_code,
        buyer_national_id=customer.national_id if customer else None,
        buyer_economic_code=customer.economic_code if customer else None,
        moadian_status="NOT_SUBMITTED"
        if payload.ledger_type == LedgerType.OFFICIAL_TAX
        else "EXEMPT_MANAGEMENT_BOOK",
        issued_at=now_utc,
        notes=payload.notes,
    )
    sync_invoice_balance(inv)
    db.add(inv)
    await db.flush()

    if customer:
        await recompute_customer_credit_state(db, tenant_id=actor.tenant_id, customer=customer)

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="FINANCIAL_INVOICE_ISSUED",
        resource_type="financial_invoice",
        resource_id=inv.id,
        after_state={
            "invoice_number": inv.invoice_number,
            "ledger_type": inv.ledger_type,
            "scale_net_weight_kg": scale_net_kg,
            "grand_total_irr": grand_total_irr,
        },
    )
    await db.commit()
    await db.refresh(inv)
    return _to_invoice_response(inv, order=order, customer=customer)


@router.get("/invoices", response_model=list[FinancialInvoiceResponse])
async def list_financial_invoices(
    ledger_type: LedgerType | None = Query(default=None),
    actor: ActorContext = Depends(
        require_any_permission("finance:tax_book:read", "finance:management_book:read")
    ),
    db: AsyncSession = Depends(get_db),
) -> list[FinancialInvoiceResponse]:
    if ledger_type == LedgerType.MANAGEMENT_INTERNAL:
        _ensure_book_access(actor, LedgerType.MANAGEMENT_INTERNAL, write=False)

    stmt = (
        select(FinancialInvoice, SalesOrder, Customer)
        .join(SalesOrder, SalesOrder.id == FinancialInvoice.order_id)
        .join(Customer, Customer.id == FinancialInvoice.customer_id)
        .where(FinancialInvoice.tenant_id == actor.tenant_id)
    )
    if not actor.has_permission("finance:management_book:read"):
        stmt = stmt.where(FinancialInvoice.ledger_type == LedgerType.OFFICIAL_TAX.value)
    elif ledger_type is not None:
        stmt = stmt.where(FinancialInvoice.ledger_type == ledger_type.value)

    rows = (await db.execute(stmt.order_by(FinancialInvoice.created_at.desc()))).all()
    return [_to_invoice_response(inv, order=ord_, customer=cust) for inv, ord_, cust in rows]


@router.post("/invoices/{invoice_id}/settle", response_model=FinancialInvoiceResponse)
async def settle_financial_invoice(
    invoice_id: uuid.UUID,
    payload: InvoiceSettleRequest,
    actor: ActorContext = Depends(
        require_any_permission("finance:tax_book:write", "finance:management_book:write")
    ),
    db: AsyncSession = Depends(get_db),
) -> FinancialInvoiceResponse:
    inv = await db.scalar(
        select(FinancialInvoice).where(
            FinancialInvoice.id == invoice_id, FinancialInvoice.tenant_id == actor.tenant_id
        )
    )
    if inv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")
    _ensure_book_access(actor, inv.ledger_type, write=True)

    inv.paid_amount_irr = q2(Decimal(inv.paid_amount_irr) + Decimal(payload.amount_irr))
    sync_invoice_balance(inv)

    tx_cnt = await db.scalar(
        select(func.count(TreasuryTransaction.id)).where(
            TreasuryTransaction.tenant_id == actor.tenant_id
        )
    )
    tx = TreasuryTransaction(
        tenant_id=actor.tenant_id,
        transaction_number=f"TRX-{int(tx_cnt or 0) + 1:06d}",
        book_type=inv.ledger_type,
        direction=TxDirection.INFLOW_CUSTOMER.value,
        category=payload.category.value,
        customer_id=inv.customer_id,
        invoice_id=inv.id,
        recorded_by_user_id=actor.user_id,
        amount_irr=q2(payload.amount_irr),
        reference_no=payload.reference_no,
        description=payload.description,
        transaction_date=date.today(),
    )
    db.add(tx)

    customer = await db.scalar(select(Customer).where(Customer.id == inv.customer_id))
    order = await db.scalar(select(SalesOrder).where(SalesOrder.id == inv.order_id))
    if customer:
        await recompute_customer_credit_state(db, tenant_id=actor.tenant_id, customer=customer)

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="FINANCIAL_INVOICE_SETTLED",
        resource_type="financial_invoice",
        resource_id=inv.id,
        after_state={
            "paid_amount_irr": inv.paid_amount_irr,
            "remaining_balance_irr": inv.remaining_balance_irr,
            "status": inv.status,
        },
    )
    await db.commit()
    await db.refresh(inv)
    return _to_invoice_response(inv, order=order, customer=customer)


# ---------------------------------------------------------------------------
# 2. Iran Taxpayer System (Moadian) Type-1 Electronic Invoice Integration
# ---------------------------------------------------------------------------


@router.post(
    "/moadian/submit",
    response_model=MoadianSubmissionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate 22-char Tax ID, sign payload, and transmit Type-1 invoice to Moadian",
)
async def submit_invoice_to_moadian(
    payload: MoadianSubmitRequest,
    actor: ActorContext = Depends(require_permissions("finance:moadian:send")),
    db: AsyncSession = Depends(get_db),
) -> MoadianSubmissionResponse:
    inv = await db.scalar(
        select(FinancialInvoice).where(
            FinancialInvoice.id == payload.invoice_id,
            FinancialInvoice.tenant_id == actor.tenant_id,
        )
    )
    if inv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")
    if inv.ledger_type != LedgerType.OFFICIAL_TAX.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only OFFICIAL_TAX invoices can be transmitted to the Moadian Taxpayer System.",
        )

    customer = await db.scalar(select(Customer).where(Customer.id == inv.customer_id))
    buyer_nid = inv.buyer_national_id or (customer.national_id if customer else None)
    buyer_eco = inv.buyer_economic_code or (customer.economic_code if customer else None)
    if not buyer_nid and not buyer_eco:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Moadian Type-1 B2B submission requires buyer National ID or Economic Code.",
        )

    settings_map = await get_tenant_fiscal_settings(db, actor.tenant_id)
    memory_id = str(settings_map.get("moadian_memory_id", "A1B2C3"))
    commodity_code = payload.commodity_code_13 or inv.commodity_code_13
    if len(commodity_code) != 13 or not commodity_code.isdigit():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Moadian requires a valid 13-digit commodity/service ID.",
        )

    if (
        payload.submission_type in {MoadianSubmissionType.CORRECTION, MoadianSubmissionType.CANCELLATION}
        and not inv.moadian_tax_id_22
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Correction/Cancellation submission requires an already submitted parent Tax ID.",
        )

    now_utc = datetime.now(timezone.utc)
    sub_count = await db.scalar(
        select(func.count(MoadianSubmission.id)).where(
            MoadianSubmission.tenant_id == actor.tenant_id
        )
    )
    serial_num = int(sub_count or 0) + 1
    tax_id_22 = compute_moadian_tax_id_22(memory_id, serial_num, now_utc)
    parent_tax_id = inv.moadian_tax_id_22 if payload.submission_type != MoadianSubmissionType.ORIGINAL else None

    moadian_payload = {
        "header": {
            "taxid": tax_id_22,
            "irtaxid": parent_tax_id,
            "indatim": int(now_utc.timestamp() * 1000),
            "inty": 1,  # Type 1 B2B Invoice
            "ins": 1 if payload.submission_type == MoadianSubmissionType.ORIGINAL else (2 if payload.submission_type == MoadianSubmissionType.CORRECTION else 3),
            "inp": 1,
            "tinb": buyer_eco or buyer_nid,
            "bid": buyer_nid,
            "tins": str(settings_map.get("seller_economic_code", "411111111111")),
            "tbill": str(inv.grand_total_irr),
            "tprdis": str(inv.subtotal_irr),
            "tvam": str(inv.vat_irr),
            "setm": 1,
        },
        "body": [
            {
                "sstid": commodity_code,
                "sstt": f"بسته‌بندی / لیبل سفارش {inv.invoice_number}",
                "am": str(inv.scale_net_weight_kg),
                "mu": "164",  # Kilogram
                "fee": str(inv.unit_price_per_kg_irr),
                "prdis": str(inv.subtotal_irr),
                "vra": str(settings_map.get("vat_rate_pct", "10.0")),
                "vam": str(inv.vat_irr),
                "tsstam": str(inv.grand_total_irr),
            }
        ],
    }
    signature_digest = build_moadian_payload_signature(moadian_payload)
    ref_no = f"MOD-{tax_id_22[-8:]}-{serial_num:04d}"

    sub = MoadianSubmission(
        tenant_id=actor.tenant_id,
        invoice_id=inv.id,
        submitted_by_user_id=actor.user_id,
        submission_type=payload.submission_type.value,
        memory_id_6=memory_id,
        tax_id_22=tax_id_22,
        parent_tax_id_22=parent_tax_id,
        commodity_code_13=commodity_code,
        buyer_national_id=buyer_nid,
        buyer_economic_code=buyer_eco,
        signature_digest=signature_digest,
        reference_number=ref_no,
        status="ACCEPTED",
        payload_json=moadian_payload,
        submitted_at=now_utc,
    )
    db.add(sub)

    inv.commodity_code_13 = commodity_code
    inv.moadian_tax_id_22 = tax_id_22
    inv.moadian_ref_no = ref_no
    if payload.submission_type == MoadianSubmissionType.CANCELLATION:
        inv.moadian_status = "CANCELLED_ACCEPTED"
        inv.status = "CANCELLED"
        if customer:
            await recompute_customer_credit_state(db, tenant_id=actor.tenant_id, customer=customer)
    elif payload.submission_type == MoadianSubmissionType.CORRECTION:
        inv.moadian_status = "CORRECTED_ACCEPTED"
    else:
        inv.moadian_status = "ACCEPTED"

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action=f"MOADIAN_{payload.submission_type.value}_ACCEPTED",
        resource_type="moadian_submission",
        resource_id=sub.id,
        after_state={"tax_id_22": tax_id_22, "reference_number": ref_no},
    )
    await db.commit()
    await db.refresh(sub)

    return MoadianSubmissionResponse(
        id=sub.id,
        invoice_id=sub.invoice_id,
        invoice_number=inv.invoice_number,
        submission_type=sub.submission_type,
        memory_id_6=sub.memory_id_6,
        tax_id_22=sub.tax_id_22,
        parent_tax_id_22=sub.parent_tax_id_22,
        commodity_code_13=sub.commodity_code_13,
        buyer_national_id=sub.buyer_national_id,
        buyer_economic_code=sub.buyer_economic_code,
        signature_digest=sub.signature_digest,
        reference_number=sub.reference_number,
        status=sub.status,
        error_message=sub.error_message,
        payload_json=sub.payload_json,
        submitted_at=sub.submitted_at,
    )


@router.get("/moadian/submissions", response_model=list[MoadianSubmissionResponse])
async def list_moadian_submissions(
    actor: ActorContext = Depends(
        require_any_permission("finance:tax_book:read", "finance:moadian:send")
    ),
    db: AsyncSession = Depends(get_db),
) -> list[MoadianSubmissionResponse]:
    rows = (
        await db.execute(
            select(MoadianSubmission, FinancialInvoice)
            .join(FinancialInvoice, FinancialInvoice.id == MoadianSubmission.invoice_id)
            .where(MoadianSubmission.tenant_id == actor.tenant_id)
            .order_by(MoadianSubmission.submitted_at.desc())
        )
    ).all()
    return [
        MoadianSubmissionResponse(
            id=sub.id,
            invoice_id=sub.invoice_id,
            invoice_number=inv.invoice_number,
            submission_type=sub.submission_type,
            memory_id_6=sub.memory_id_6,
            tax_id_22=sub.tax_id_22,
            parent_tax_id_22=sub.parent_tax_id_22,
            commodity_code_13=sub.commodity_code_13,
            buyer_national_id=sub.buyer_national_id,
            buyer_economic_code=sub.buyer_economic_code,
            signature_digest=sub.signature_digest,
            reference_number=sub.reference_number,
            status=sub.status,
            error_message=sub.error_message,
            payload_json=sub.payload_json,
            submitted_at=sub.submitted_at,
        )
        for sub, inv in rows
    ]


# ---------------------------------------------------------------------------
# 3. Treasury, Sayadi Checks & Automatic Credit Lock / CEO Override
# ---------------------------------------------------------------------------


@router.post("/checks", response_model=SayadiCheckResponse, status_code=status.HTTP_201_CREATED)
async def register_sayadi_check(
    payload: SayadiCheckCreateRequest,
    actor: ActorContext = Depends(
        require_any_permission(
            "finance:tax_book:write", "finance:management_book:write", "finance:approve_prepayment"
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> SayadiCheckResponse:
    customer = await db.scalar(
        select(Customer).where(
            Customer.id == payload.customer_id, Customer.tenant_id == actor.tenant_id
        )
    )
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    dup = await db.scalar(
        select(SayadiCheck).where(
            SayadiCheck.tenant_id == actor.tenant_id,
            SayadiCheck.sayadi_id_16 == payload.sayadi_id_16,
        )
    )
    if dup is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A Sayadi check with this 16-digit identifier already exists.",
        )

    chk = SayadiCheck(
        tenant_id=actor.tenant_id,
        sayadi_id_16=payload.sayadi_id_16,
        customer_id=customer.id,
        order_id=payload.order_id,
        invoice_id=payload.invoice_id,
        registered_by_user_id=actor.user_id,
        bank_name=payload.bank_name,
        branch_name=payload.branch_name,
        account_number=payload.account_number,
        check_number=payload.check_number,
        amount_irr=q2(payload.amount_irr),
        due_date=payload.due_date,
        receipt_image_filename=payload.receipt_image_filename,
        status=CheckStatus.REGISTERED.value,
        notes=payload.notes,
    )
    db.add(chk)
    await db.flush()
    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="SAYADI_CHECK_REGISTERED",
        resource_type="sayadi_check",
        resource_id=chk.id,
        after_state={"sayadi_id_16": chk.sayadi_id_16, "amount_irr": chk.amount_irr},
    )
    await db.commit()
    await db.refresh(chk)
    return _to_check_response(chk, customer)


@router.get("/checks", response_model=list[SayadiCheckResponse])
async def list_sayadi_checks(
    actor: ActorContext = Depends(
        require_any_permission(
            "finance:tax_book:read", "finance:management_book:read", "finance:approve_prepayment"
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> list[SayadiCheckResponse]:
    rows = (
        await db.execute(
            select(SayadiCheck, Customer)
            .join(Customer, Customer.id == SayadiCheck.customer_id)
            .where(SayadiCheck.tenant_id == actor.tenant_id)
            .order_by(SayadiCheck.due_date.asc(), SayadiCheck.created_at.desc())
        )
    ).all()
    return [_to_check_response(chk, cust) for chk, cust in rows]


@router.post("/checks/{check_id}/status", response_model=SayadiCheckResponse)
async def update_sayadi_check_status(
    check_id: uuid.UUID,
    payload: SayadiCheckStatusRequest,
    actor: ActorContext = Depends(
        require_any_permission("finance:tax_book:write", "finance:management_book:write")
    ),
    db: AsyncSession = Depends(get_db),
) -> SayadiCheckResponse:
    """Update Sayadi check clearance; BOUNCED automatically triggers Customer.credit_blocked=True."""
    chk = await db.scalar(
        select(SayadiCheck).where(
            SayadiCheck.id == check_id, SayadiCheck.tenant_id == actor.tenant_id
        )
    )
    if chk is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sayadi check not found.")

    customer = await db.scalar(select(Customer).where(Customer.id == chk.customer_id))
    now_utc = datetime.now(timezone.utc)
    prev_status = chk.status
    chk.status = payload.status.value

    if payload.status == CheckStatus.BOUNCED:
        chk.cleared_or_bounced_at = now_utc
        chk.bounced_reason = payload.bounced_reason or "چک صیادی برگشت خورده در سامانه بانک"
        if customer:
            customer.credit_blocked = True
        action = "SAYADI_CHECK_BOUNCED_CREDIT_LOCKED"
    elif payload.status == CheckStatus.CLEARED:
        chk.cleared_or_bounced_at = now_utc
        if chk.invoice_id and prev_status != CheckStatus.CLEARED.value:
            inv = await db.scalar(select(FinancialInvoice).where(FinancialInvoice.id == chk.invoice_id))
            if inv:
                inv.paid_amount_irr = q2(Decimal(inv.paid_amount_irr) + Decimal(chk.amount_irr))
                sync_invoice_balance(inv)
        tx_cnt = await db.scalar(
            select(func.count(TreasuryTransaction.id)).where(
                TreasuryTransaction.tenant_id == actor.tenant_id
            )
        )
        db.add(
            TreasuryTransaction(
                tenant_id=actor.tenant_id,
                transaction_number=f"TRX-{int(tx_cnt or 0) + 1:06d}",
                book_type=LedgerType.OFFICIAL_TAX.value,
                direction=TxDirection.INFLOW_CUSTOMER.value,
                category=TxCategory.CHECK_CLEARANCE.value,
                customer_id=chk.customer_id,
                invoice_id=chk.invoice_id,
                recorded_by_user_id=actor.user_id,
                amount_irr=chk.amount_irr,
                reference_no=chk.sayadi_id_16,
                description=f"وصول چک صیادی شماره {chk.check_number} ({chk.bank_name})",
                transaction_date=date.today(),
            )
        )
        if customer:
            await recompute_customer_credit_state(db, tenant_id=actor.tenant_id, customer=customer)
        action = "SAYADI_CHECK_CLEARED"
    else:
        action = "SAYADI_CHECK_STATUS_UPDATED"

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action=action,
        resource_type="sayadi_check",
        resource_id=chk.id,
        before_state={"status": prev_status},
        after_state={
            "status": chk.status,
            "customer_credit_blocked": customer.credit_blocked if customer else None,
        },
    )
    await db.commit()
    await db.refresh(chk)
    return _to_check_response(chk, customer)


@router.post(
    "/transactions",
    response_model=TreasuryTransactionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def record_treasury_transaction(
    payload: TreasuryTransactionCreateRequest,
    actor: ActorContext = Depends(
        require_any_permission("finance:tax_book:write", "finance:management_book:write")
    ),
    db: AsyncSession = Depends(get_db),
) -> TreasuryTransactionResponse:
    _ensure_book_access(actor, payload.book_type, write=True)

    customer: Customer | None = None
    if payload.customer_id:
        customer = await db.scalar(
            select(Customer).where(
                Customer.id == payload.customer_id, Customer.tenant_id == actor.tenant_id
            )
        )
        if customer is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    tx_cnt = await db.scalar(
        select(func.count(TreasuryTransaction.id)).where(
            TreasuryTransaction.tenant_id == actor.tenant_id
        )
    )
    tx = TreasuryTransaction(
        tenant_id=actor.tenant_id,
        transaction_number=f"TRX-{int(tx_cnt or 0) + 1:06d}",
        book_type=payload.book_type.value,
        direction=payload.direction.value,
        category=payload.category.value,
        customer_id=payload.customer_id,
        invoice_id=payload.invoice_id,
        recorded_by_user_id=actor.user_id,
        amount_irr=q2(payload.amount_irr),
        reference_no=payload.reference_no,
        description=payload.description,
        transaction_date=payload.transaction_date or date.today(),
    )
    db.add(tx)
    await db.flush()

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="TREASURY_TRANSACTION_RECORDED",
        resource_type="treasury_transaction",
        resource_id=tx.id,
        after_state={
            "transaction_number": tx.transaction_number,
            "book_type": tx.book_type,
            "direction": tx.direction,
            "amount_irr": tx.amount_irr,
        },
    )
    await db.commit()
    await db.refresh(tx)
    return _to_tx_response(tx, customer)


@router.get("/transactions", response_model=list[TreasuryTransactionResponse])
async def list_treasury_transactions(
    book_type: LedgerType | None = Query(default=None),
    actor: ActorContext = Depends(
        require_any_permission("finance:tax_book:read", "finance:management_book:read")
    ),
    db: AsyncSession = Depends(get_db),
) -> list[TreasuryTransactionResponse]:
    if book_type == LedgerType.MANAGEMENT_INTERNAL:
        _ensure_book_access(actor, LedgerType.MANAGEMENT_INTERNAL, write=False)

    stmt = (
        select(TreasuryTransaction, Customer)
        .outerjoin(Customer, Customer.id == TreasuryTransaction.customer_id)
        .where(TreasuryTransaction.tenant_id == actor.tenant_id)
    )
    if not actor.has_permission("finance:management_book:read"):
        stmt = stmt.where(TreasuryTransaction.book_type == LedgerType.OFFICIAL_TAX.value)
    elif book_type is not None:
        stmt = stmt.where(TreasuryTransaction.book_type == book_type.value)

    rows = (
        await db.execute(
            stmt.order_by(
                TreasuryTransaction.transaction_date.desc(), TreasuryTransaction.created_at.desc()
            )
        )
    ).all()
    return [_to_tx_response(tx, cust) for tx, cust in rows]


@router.get("/customers/credit-status", response_model=list[CustomerCreditStatusResponse])
async def list_customer_credit_status(
    actor: ActorContext = Depends(
        require_any_permission(
            "finance:tax_book:read", "finance:management_book:read", "finance:approve_prepayment"
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> list[CustomerCreditStatusResponse]:
    customers = (
        await db.scalars(
            select(Customer)
            .where(Customer.tenant_id == actor.tenant_id)
            .order_by(Customer.credit_blocked.desc(), Customer.company_name.asc())
        )
    ).all()
    checks = (
        await db.scalars(select(SayadiCheck).where(SayadiCheck.tenant_id == actor.tenant_id))
    ).all()

    results: list[CustomerCreditStatusResponse] = []
    for cust in customers:
        cust_checks = [c for c in checks if c.customer_id == cust.id]
        bounced = sum(1 for c in cust_checks if c.status == CheckStatus.BOUNCED.value)
        pending_irr = q2(
            sum(
                (
                    Decimal(c.amount_irr)
                    for c in cust_checks
                    if c.status in {CheckStatus.REGISTERED.value, CheckStatus.IN_CLEARING.value}
                ),
                Decimal("0.00"),
            )
        )
        if bounced > 0:
            reason = f"{bounced} فقره چک برگشتی"
        elif cust.credit_blocked:
            reason = "عبور از سقف اعتبار یا مسدودی سیستمی"
        elif Decimal(cust.credit_limit_irr) > 0 and Decimal(cust.current_debt_irr) > Decimal(
            cust.credit_limit_irr
        ):
            reason = "بدهی بیشتر از سقف اعتبار مصوب"
        else:
            reason = "عادی و مجاز"
        results.append(
            CustomerCreditStatusResponse(
                customer_id=cust.id,
                company_name=cust.company_name,
                credit_limit_irr=cust.credit_limit_irr,
                current_debt_irr=cust.current_debt_irr,
                bounced_checks_count=bounced,
                pending_checks_irr=pending_irr,
                credit_blocked=cust.credit_blocked,
                status_reason=reason,
            )
        )
    return results


@router.post("/customers/{customer_id}/credit-unblock", response_model=CustomerCreditStatusResponse)
async def ceo_unblock_customer_credit(
    customer_id: uuid.UUID,
    payload: CreditUnblockRequest,
    actor: ActorContext = Depends(require_permissions("finance:credit:unblock")),
    db: AsyncSession = Depends(get_db),
) -> CustomerCreditStatusResponse:
    """Strictly restricted to CEO_ADMIN (Step 9: باز کردن قفل اعتبار مشتریان بدهکار)."""
    customer = await db.scalar(
        select(Customer).where(Customer.id == customer_id, Customer.tenant_id == actor.tenant_id)
    )
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    before = {
        "credit_blocked": customer.credit_blocked,
        "credit_limit_irr": customer.credit_limit_irr,
    }
    customer.credit_blocked = False
    if payload.new_credit_limit_irr is not None:
        customer.credit_limit_irr = q2(payload.new_credit_limit_irr)

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="CEO_CUSTOMER_CREDIT_UNBLOCKED",
        resource_type="customer",
        resource_id=customer.id,
        before_state=before,
        after_state={
            "credit_blocked": False,
            "credit_limit_irr": customer.credit_limit_irr,
            "reason": payload.reason,
        },
    )
    await db.commit()
    await db.refresh(customer)
    return CustomerCreditStatusResponse(
        customer_id=customer.id,
        company_name=customer.company_name,
        credit_limit_irr=customer.credit_limit_irr,
        current_debt_irr=customer.current_debt_irr,
        bounced_checks_count=0,
        pending_checks_irr=Decimal("0.00"),
        credit_blocked=customer.credit_blocked,
        status_reason=f"رفع مسدودی با مجوز مدیرعامل: {payload.reason}",
    )


# ---------------------------------------------------------------------------
# 4. Management Book: Actual Job Costing & Consolidated P&L
# ---------------------------------------------------------------------------


@router.post("/job-costing/{job_card_id}/compute", response_model=JobCostingResponse)
async def compute_and_store_job_costing(
    job_card_id: uuid.UUID,
    actor: ActorContext = Depends(require_permissions("finance:management_book:write")),
    db: AsyncSession = Depends(get_db),
) -> JobCostingResponse:
    try:
        snap = await compute_actual_job_costing(
            db,
            tenant_id=actor.tenant_id,
            job_card_id=job_card_id,
            actor_user_id=actor.user_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    jc = await db.scalar(select(JobCard).where(JobCard.id == snap.job_card_id))
    order = await db.scalar(select(SalesOrder).where(SalesOrder.id == snap.order_id))
    customer = await db.scalar(select(Customer).where(Customer.id == snap.customer_id))

    await record_audit_log(
        db,
        tenant_id=actor.tenant_id,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        action="JOB_COSTING_COMPUTED",
        resource_type="job_costing_snapshot",
        resource_id=snap.id,
        after_state={
            "job_card_id": snap.job_card_id,
            "actual_total_cost_irr": snap.actual_total_cost_irr,
            "actual_profit_irr": snap.actual_profit_irr,
        },
    )
    await db.commit()
    await db.refresh(snap)
    return _to_costing_response(snap, jc=jc, order=order, customer=customer)


@router.get("/job-costing", response_model=list[JobCostingResponse])
async def list_job_costing_snapshots(
    actor: ActorContext = Depends(require_permissions("finance:management_book:read")),
    db: AsyncSession = Depends(get_db),
) -> list[JobCostingResponse]:
    rows = (
        await db.execute(
            select(JobCostingSnapshot, JobCard, SalesOrder, Customer)
            .join(JobCard, JobCard.id == JobCostingSnapshot.job_card_id)
            .join(SalesOrder, SalesOrder.id == JobCostingSnapshot.order_id)
            .join(Customer, Customer.id == JobCostingSnapshot.customer_id)
            .where(JobCostingSnapshot.tenant_id == actor.tenant_id)
            .order_by(JobCostingSnapshot.computed_at.desc())
        )
    ).all()
    return [
        _to_costing_response(snap, jc=jc, order=ord_, customer=cust)
        for snap, jc, ord_, cust in rows
    ]


@router.get("/ledger/summary", response_model=DualLedgerSummaryResponse)
async def get_consolidated_dual_ledger_summary(
    actor: ActorContext = Depends(require_permissions("finance:management_book:read")),
    db: AsyncSession = Depends(get_db),
) -> DualLedgerSummaryResponse:
    """Consolidated Official + Management P&L strictly restricted to Finance Manager & CEO."""
    invoices = (
        await db.scalars(
            select(FinancialInvoice).where(
                FinancialInvoice.tenant_id == actor.tenant_id,
                FinancialInvoice.status != "CANCELLED",
            )
        )
    ).all()
    txs = (
        await db.scalars(
            select(TreasuryTransaction).where(TreasuryTransaction.tenant_id == actor.tenant_id)
        )
    ).all()
    checks = (
        await db.scalars(select(SayadiCheck).where(SayadiCheck.tenant_id == actor.tenant_id))
    ).all()
    costings = (
        await db.scalars(
            select(JobCostingSnapshot).where(JobCostingSnapshot.tenant_id == actor.tenant_id)
        )
    ).all()
    customers = (
        await db.scalars(select(Customer).where(Customer.tenant_id == actor.tenant_id))
    ).all()

    off_invs = [i for i in invoices if i.ledger_type == LedgerType.OFFICIAL_TAX.value]
    mgt_invs = [i for i in invoices if i.ledger_type == LedgerType.MANAGEMENT_INTERNAL.value]

    off_sub = q2(sum((Decimal(i.subtotal_irr) for i in off_invs), Decimal("0.00")))
    off_vat = q2(sum((Decimal(i.vat_irr) for i in off_invs), Decimal("0.00")))
    off_total = q2(sum((Decimal(i.grand_total_irr) for i in off_invs), Decimal("0.00")))
    mgt_total = q2(sum((Decimal(i.subtotal_irr) for i in mgt_invs), Decimal("0.00")))

    off_expenses = q2(
        sum(
            (
                Decimal(t.amount_irr)
                for t in txs
                if t.book_type == LedgerType.OFFICIAL_TAX.value
                and t.direction != TxDirection.INFLOW_CUSTOMER.value
            ),
            Decimal("0.00"),
        )
    )
    mgt_expenses = q2(
        sum(
            (
                Decimal(t.amount_irr)
                for t in txs
                if t.book_type == LedgerType.MANAGEMENT_INTERNAL.value
                and t.direction != TxDirection.INFLOW_CUSTOMER.value
            ),
            Decimal("0.00"),
        )
    )

    moadian_ok = sum(
        1 for i in off_invs if i.moadian_status in {"ACCEPTED", "CORRECTED_ACCEPTED"}
    )
    consolidated_rev = q2(off_sub + mgt_total)
    consolidated_prod_cost = q2(
        sum((Decimal(c.actual_total_cost_irr) for c in costings), Decimal("0.00"))
    )
    consolidated_exp = q2(off_expenses + mgt_expenses)
    consolidated_profit = q2(consolidated_rev - consolidated_prod_cost - consolidated_exp)

    total_receivables = q2(
        sum((Decimal(i.remaining_balance_irr) for i in invoices), Decimal("0.00"))
    )
    pending_checks_irr = q2(
        sum(
            (
                Decimal(c.amount_irr)
                for c in checks
                if c.status in {CheckStatus.REGISTERED.value, CheckStatus.IN_CLEARING.value}
            ),
            Decimal("0.00"),
        )
    )
    bounced_count = sum(1 for c in checks if c.status == CheckStatus.BOUNCED.value)
    blocked_customers = sum(1 for cust in customers if cust.credit_blocked)

    cust_prof: list[CustomerProfitabilityItem] = []
    for cust in customers:
        c_off = q2(sum((Decimal(i.subtotal_irr) for i in off_invs if i.customer_id == cust.id), Decimal("0.00")))
        c_mgt = q2(sum((Decimal(i.subtotal_irr) for i in mgt_invs if i.customer_id == cust.id), Decimal("0.00")))
        c_rev = q2(c_off + c_mgt)
        c_cost = q2(
            sum(
                (Decimal(s.actual_total_cost_irr) for s in costings if s.customer_id == cust.id),
                Decimal("0.00"),
            )
        )
        c_profit = q2(c_rev - c_cost)
        margin = q2((c_profit / c_rev) * Decimal("100")) if c_rev > 0 else Decimal("0.00")
        if c_rev > 0 or c_cost > 0:
            cust_prof.append(
                CustomerProfitabilityItem(
                    customer_id=cust.id,
                    company_name=cust.company_name,
                    official_sales_irr=c_off,
                    management_sales_irr=c_mgt,
                    total_revenue_irr=c_rev,
                    actual_production_cost_irr=c_cost,
                    real_profit_irr=c_profit,
                    margin_pct=margin,
                )
            )

    return DualLedgerSummaryResponse(
        official_sales_subtotal_irr=off_sub,
        official_vat_irr=off_vat,
        official_sales_total_irr=off_total,
        official_purchases_and_expenses_irr=off_expenses,
        official_moadian_accepted_count=moadian_ok,
        management_sales_total_irr=mgt_total,
        management_expenses_irr=mgt_expenses,
        consolidated_revenue_irr=consolidated_rev,
        consolidated_actual_production_cost_irr=consolidated_prod_cost,
        consolidated_expenses_irr=consolidated_exp,
        consolidated_net_profit_irr=consolidated_profit,
        total_receivables_irr=total_receivables,
        checks_pending_clearing_irr=pending_checks_irr,
        checks_bounced_count=bounced_count,
        blocked_customers_count=blocked_customers,
        customer_profitability=cust_prof,
    )

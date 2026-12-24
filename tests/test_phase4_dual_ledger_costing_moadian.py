from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.demo_seed import DEMO_PASSWORD, seed_demo_factory
from app.modules.orders.models import JobCard, SalesOrder
from app.modules.warehouse.models import FinishedRollPackage
from tests.test_saas_rbac_and_flow import _login


async def test_phase4_dual_ledger_job_costing_moadian_credit_lock_and_portal(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await seed_demo_factory(db_session)

    ceo = await _login(client, "alborz-pack", "ceo@alborz.ir", DEMO_PASSWORD)
    acc = await _login(client, "alborz-pack", "finance@alborz.ir", DEMO_PASSWORD)
    fm = await _login(client, "alborz-pack", "finmanager@alborz.ir", DEMO_PASSWORD)
    qc = await _login(client, "alborz-pack", "qc@alborz.ir", DEMO_PASSWORD)
    wh = await _login(client, "alborz-pack", "warehouse@alborz.ir", DEMO_PASSWORD)
    buyer = await _login(client, "alborz-pack", "buyer@kalleh.ir", DEMO_PASSWORD)

    hdr_ceo = {"Authorization": f"Bearer {ceo['access_token']}"}
    hdr_acc = {"Authorization": f"Bearer {acc['access_token']}"}
    hdr_fm = {"Authorization": f"Bearer {fm['access_token']}"}
    hdr_qc = {"Authorization": f"Bearer {qc['access_token']}"}
    hdr_wh = {"Authorization": f"Bearer {wh['access_token']}"}
    hdr_buyer = {"Authorization": f"Bearer {buyer['access_token']}"}

    # 1. Dual-Book Isolation: Official Accountant CANNOT read/write Management Book or Job Costing
    r_acc_invs = await client.get("/api/v1/internal/finance/invoices", headers=hdr_acc)
    assert r_acc_invs.status_code == 200
    acc_ledgers = {row["ledger_type"] for row in r_acc_invs.json()}
    assert acc_ledgers == {"OFFICIAL_TAX"}

    assert (
        await client.get(
            "/api/v1/internal/finance/invoices?ledger_type=MANAGEMENT_INTERNAL",
            headers=hdr_acc,
        )
    ).status_code == 403
    assert (
        await client.get("/api/v1/internal/finance/job-costing", headers=hdr_acc)
    ).status_code == 403
    assert (
        await client.get("/api/v1/internal/finance/ledger/summary", headers=hdr_acc)
    ).status_code == 403
    assert (
        await client.get(
            "/api/v1/internal/finance/transactions?book_type=MANAGEMENT_INTERNAL",
            headers=hdr_acc,
        )
    ).status_code == 403

    # Finance Manager sees BOTH books + Consolidated P&L + Job Costing
    r_fm_invs = await client.get("/api/v1/internal/finance/invoices", headers=hdr_fm)
    assert r_fm_invs.status_code == 200
    assert {"OFFICIAL_TAX", "MANAGEMENT_INTERNAL"}.issubset(
        {row["ledger_type"] for row in r_fm_invs.json()}
    )

    r_summary = await client.get("/api/v1/internal/finance/ledger/summary", headers=hdr_fm)
    assert r_summary.status_code == 200, r_summary.text
    summary = r_summary.json()
    assert Decimal(summary["official_sales_subtotal_irr"]) > 0
    assert Decimal(summary["management_sales_total_irr"]) > 0
    assert Decimal(summary["consolidated_revenue_irr"]) == (
        Decimal(summary["official_sales_subtotal_irr"])
        + Decimal(summary["management_sales_total_irr"])
    )
    assert summary["official_moadian_accepted_count"] >= 1
    assert len(summary["customer_profitability"]) >= 2

    # 2. Live Actual Job Costing recomputation from Phase 3 MES/Ink Kitchen telemetry
    jc2 = await db_session.scalar(
        select(JobCard).where(JobCard.job_card_number == "JC-000002")
    )
    assert jc2 is not None
    r_cost = await client.post(
        f"/api/v1/internal/finance/job-costing/{jc2.id}/compute", headers=hdr_fm
    )
    assert r_cost.status_code == 200, r_cost.text
    cost_data = r_cost.json()
    assert Decimal(cost_data["actual_ink_solvent_kg"]) == Decimal("18.500")
    assert Decimal(cost_data["actual_total_cost_irr"]) > 0

    # 3. Auto Scale-Adjusted Official Invoice (+/-10% Over/Under-Run) + Moadian Correction
    ord4 = await db_session.scalar(
        select(SalesOrder).where(SalesOrder.order_number == "ORD-000004")
    )
    assert ord4 is not None
    r_new_inv = await client.post(
        "/api/v1/internal/finance/invoices/from-order",
        headers=hdr_acc,
        json={
            "order_id": str(ord4.id),
            "ledger_type": "OFFICIAL_TAX",
            "notes": "صدور فاکتور رسمی اصلاحی باسکول",
        },
    )
    assert r_new_inv.status_code == 201, r_new_inv.text
    new_inv = r_new_inv.json()
    assert Decimal(new_inv["scale_net_weight_kg"]) == Decimal("186.000")
    assert new_inv["within_10pct_tolerance"] is True
    assert Decimal(new_inv["vat_irr"]) > 0

    # Accountant cannot issue MANAGEMENT_INTERNAL invoice (403)
    r_acc_mgt_attempt = await client.post(
        "/api/v1/internal/finance/invoices/from-order",
        headers=hdr_acc,
        json={"order_id": str(ord4.id), "ledger_type": "MANAGEMENT_INTERNAL"},
    )
    assert r_acc_mgt_attempt.status_code == 403

    # Moadian Type-1 Original + Correction on OFFICIAL_TAX invoice
    r_mod1 = await client.post(
        "/api/v1/internal/finance/moadian/submit",
        headers=hdr_acc,
        json={"invoice_id": new_inv["id"], "submission_type": "ORIGINAL"},
    )
    assert r_mod1.status_code == 201, r_mod1.text
    mod1 = r_mod1.json()
    assert len(mod1["tax_id_22"]) == 22
    assert mod1["status"] == "ACCEPTED"

    r_mod2 = await client.post(
        "/api/v1/internal/finance/moadian/submit",
        headers=hdr_acc,
        json={"invoice_id": new_inv["id"], "submission_type": "CORRECTION"},
    )
    assert r_mod2.status_code == 201, r_mod2.text
    assert r_mod2.json()["parent_tax_id_22"] == mod1["tax_id_22"]

    # Management invoice MUST be blocked from Moadian (409)
    mgt_inv = next(r for r in r_fm_invs.json() if r["ledger_type"] == "MANAGEMENT_INTERNAL")
    assert (
        await client.post(
            "/api/v1/internal/finance/moadian/submit",
            headers=hdr_fm,
            json={"invoice_id": mgt_inv["id"], "submission_type": "ORIGINAL"},
        )
    ).status_code == 409

    # 4. Approve COA on FIN-000001 -> Create Dispatch Note -> Test Bounced Sayadi Check Credit Lock -> CEO Unblock
    fin1 = await db_session.scalar(
        select(FinishedRollPackage).where(FinishedRollPackage.slit_roll_barcode == "FIN-000001")
    )
    assert fin1 is not None
    assert (
        await client.post(
            f"/api/v1/internal/warehouse/finished-rolls/{fin1.id}/coa/approve",
            headers=hdr_qc,
            json={"approved": True, "coa_notes": "تایید COA نهایی"},
        )
    ).status_code == 200

    r_dsp = await client.post(
        "/api/v1/internal/warehouse/dispatch-notes",
        headers=hdr_wh,
        json={"order_id": str(ord4.id), "vehicle_plate": "12ع345-66", "driver_name": "موسوی"},
    )
    assert r_dsp.status_code == 201, r_dsp.text
    dsp_id = r_dsp.json()["id"]

    # B2B Customer submits a Sayadi check & makes an online payment
    r_wallet = await client.get("/api/v1/portal/wallet", headers=hdr_buyer)
    assert r_wallet.status_code == 200, r_wallet.text
    assert len(r_wallet.json()["invoices"]) >= 1

    # Customer cannot hit internal finance APIs (403)
    assert (
        await client.get("/api/v1/internal/finance/invoices", headers=hdr_buyer)
    ).status_code == 403

    r_b2b_chk = await client.post(
        "/api/v1/portal/checks",
        headers=hdr_buyer,
        json={
            "sayadi_id_16": "7777888899990000",
            "bank_name": "بانک تجارت",
            "check_number": "301928",
            "amount_irr": "120000000",
            "due_date": str(date.today() + timedelta(days=15)),
            "invoice_id": new_inv["id"],
        },
    )
    assert r_b2b_chk.status_code == 201, r_b2b_chk.text
    b2b_chk_id = r_b2b_chk.json()["id"]

    r_onl_pay = await client.post(
        "/api/v1/portal/payments/online",
        headers=hdr_buyer,
        json={"invoice_id": new_inv["id"], "amount_irr": "50000000"},
    )
    assert r_onl_pay.status_code == 200, r_onl_pay.text
    assert Decimal(r_onl_pay.json()["paid_amount_irr"]) == Decimal("50000000.00")

    # Mark Sayadi check BOUNCED -> customer is automatically credit-locked!
    r_bounce = await client.post(
        f"/api/v1/internal/finance/checks/{b2b_chk_id}/status",
        headers=hdr_fm,
        json={"status": "BOUNCED", "bounced_reason": "عدم کفایت موجودی"},
    )
    assert r_bounce.status_code == 200, r_bounce.text

    # While credit_blocked, Finance Manager dispatch release MUST fail (409)
    r_rel_blocked = await client.post(
        f"/api/v1/internal/warehouse/dispatch-notes/{dsp_id}/finance-release",
        headers=hdr_fm,
    )
    assert r_rel_blocked.status_code == 409

    # Finance Manager CANNOT unblock credit (only CEO_ADMIN can — 403!)
    assert (
        await client.post(
            f"/api/v1/internal/finance/customers/{ord4.customer_id}/credit-unblock",
            headers=hdr_fm,
            json={"reason": "تلاش مدیر مالی برای رفع مسدودی"},
        )
    ).status_code == 403

    # CEO unblocks customer credit -> Dispatch release succeeds!
    r_unblock = await client.post(
        f"/api/v1/internal/finance/customers/{ord4.customer_id}/credit-unblock",
        headers=hdr_ceo,
        json={"reason": "جایگزینی چک معتبر توسط مشتری", "new_credit_limit_irr": "8000000000"},
    )
    assert r_unblock.status_code == 200, r_unblock.text
    assert r_unblock.json()["credit_blocked"] is False

    r_rel_ok = await client.post(
        f"/api/v1/internal/warehouse/dispatch-notes/{dsp_id}/finance-release",
        headers=hdr_fm,
    )
    assert r_rel_ok.status_code == 200, r_rel_ok.text

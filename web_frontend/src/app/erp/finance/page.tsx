"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertOctagon,
  Banknote,
  CheckCircle2,
  CreditCard,
  FileSpreadsheet,
  FileText,
  Landmark,
  Lock,
  PlusCircle,
  Receipt,
  Search,
  ShieldAlert,
  Unlock,
  Wallet,
} from "lucide-react";
import Link from "next/link";
import { ErpShell } from "@/components/ErpShell";
import { apiFetch, formatIrr, formatJalaliDate, formatNumberFa, hasPerm } from "@/lib/api";
import type {
  CustomerCreditStatusItem,
  DualLedgerSummary,
  FinancialInvoiceItem,
  SalesOrder,
  SayadiCheckItem,
  TreasuryTransactionItem,
  UserSummary,
} from "@/lib/types";

type FinanceTab = "OVERVIEW" | "INVOICES" | "CHECKS" | "JOURNAL" | "VAT_GATE";

function downloadCsv(filename: string, headers: string[], rows: (string | number)[][]) {
  const csv = [headers, ...rows]
    .map((r) => r.map((cell) => `"${String(cell ?? "").replace(/"/g, '""')}"`).join(","))
    .join("\n");
  const blob = new Blob(["\uFEFF" + csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function DualBookFinanceBoard({ user }: { user: UserSummary }) {
  const canReadMgmt = hasPerm(user.permissions, "finance:management_book:read");
  const canWriteTax = hasPerm(user.permissions, "finance:tax_book:write");
  const canWriteMgmt = hasPerm(user.permissions, "finance:management_book:write");
  const canApproveGate = hasPerm(user.permissions, "finance:approve_prepayment");
  const canUnblockCredit = user.role_code === "CEO_ADMIN";

  const [activeTab, setActiveTab] = useState<FinanceTab>("OVERVIEW");
  const [credits, setCredits] = useState<CustomerCreditStatusItem[]>([]);
  const [checks, setChecks] = useState<SayadiCheckItem[]>([]);
  const [txs, setTxs] = useState<TreasuryTransactionItem[]>([]);
  const [invoices, setInvoices] = useState<FinancialInvoiceItem[]>([]);
  const [orders, setOrders] = useState<SalesOrder[]>([]);
  const [summary, setSummary] = useState<DualLedgerSummary | null>(null);
  const [notice, setNotice] = useState<{ text: string; err?: boolean } | null>(null);

  // فیلتر چک‌ها و دفتر روزنامه
  const [checkFilter, setCheckFilter] = useState<"ALL" | "PENDING_CLEARING" | "CLEARED" | "BOUNCED">("ALL");
  const [txSearch, setTxSearch] = useState("");

  // فرم ثبت چک صیادی
  const [chkCustId, setChkCustId] = useState("");
  const [sayadiId, setSayadiId] = useState("4444555566667777");
  const [bankName, setBankName] = useState("بانک ملت");
  const [checkNo, setCheckNo] = useState("782190");
  const [chkAmount, setChkAmount] = useState("150000000");
  const [chkDueDate, setChkDueDate] = useState(
    () => new Date(Date.now() + 25 * 86400_000).toISOString().slice(0, 10)
  );

  // فرم ثبت سند خزانه‌داری / دفتر روزنامه
  const [txBook, setTxBook] = useState<"OFFICIAL_TAX" | "MANAGEMENT_INTERNAL">("OFFICIAL_TAX");
  const [txDirection, setTxDirection] = useState("OUTFLOW_PURCHASE");
  const [txCategory, setTxCategory] = useState("RAW_MATERIAL_PURCHASE");
  const [txAmount, setTxAmount] = useState("85000000");
  const [txRef, setTxRef] = useState("PUR-1405-09");
  const [txDesc, setTxDesc] = useState("خرید فیلم BOPP و حلال استات");

  // فرم صدور فاکتور از سفارش
  const [invOrderId, setInvOrderId] = useState("");
  const [invLedgerType, setInvLedgerType] = useState<"OFFICIAL_TAX" | "MANAGEMENT_INTERNAL">("OFFICIAL_TAX");
  const [invNotes, setInvNotes] = useState("");

  // تسویه فاکتور
  const [settleInvoiceId, setSettleInvoiceId] = useState<string | null>(null);
  const [settleAmount, setSettleAmount] = useState("");
  const [settleNote, setSettleNote] = useState("واریز حواله بانکی / تسویه");

  // تایید گیت مالی / پیش‌پرداخت
  const [prepayAmounts, setPrepayAmounts] = useState<Record<string, string>>({});
  const [prepayRefs, setPrepayRefs] = useState<Record<string, string>>({});

  const loadAll = useCallback(async () => {
    try {
      const [cList, chList, txList, invList, ordList, sum] = await Promise.all([
        apiFetch<CustomerCreditStatusItem[]>("/api/v1/internal/finance/customers/credit-status"),
        apiFetch<SayadiCheckItem[]>("/api/v1/internal/finance/checks"),
        apiFetch<TreasuryTransactionItem[]>("/api/v1/internal/finance/transactions").catch(() => []),
        apiFetch<FinancialInvoiceItem[]>("/api/v1/internal/finance/invoices").catch(() => []),
        apiFetch<SalesOrder[]>("/api/v1/internal/orders").catch(() => []),
        apiFetch<DualLedgerSummary>("/api/v1/internal/finance/ledger/summary").catch(() => null),
      ]);
      setCredits(cList);
      setChecks(chList);
      setTxs(txList);
      setInvoices(invList);
      setOrders(ordList);
      setSummary(sum);
      if (cList.length > 0 && !chkCustId) setChkCustId(cList[0].customer_id);
      if (ordList.length > 0 && !invOrderId) setInvOrderId(ordList[0].id);
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در بارگذاری اطلاعات حسابداری", err: true });
    }
  }, [chkCustId, invOrderId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleCreateCheck(e: FormEvent) {
    e.preventDefault();
    setNotice(null);
    try {
      const created = await apiFetch<SayadiCheckItem>("/api/v1/internal/finance/checks", {
        method: "POST",
        json: {
          customer_id: chkCustId,
          sayadi_id_16: sayadiId.trim(),
          bank_name: bankName,
          check_number: checkNo,
          amount_irr: chkAmount,
          due_date: chkDueDate,
        },
      });
      setNotice({ text: `چک صیادی ${created.sayadi_id_16} به مبلغ ${formatIrr(created.amount_irr)} ثبت شد.` });
      await loadAll();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در ثبت چک صیادی", err: true });
    }
  }

  async function handleCheckStatus(id: string, status: "CLEARED" | "BOUNCED") {
    setNotice(null);
    try {
      const res = await apiFetch<SayadiCheckItem>(`/api/v1/internal/finance/checks/${id}/status`, {
        method: "POST",
        json: {
          status,
          bounced_reason: status === "BOUNCED" ? "برگشت چک در سامانه صیاد (قفل خودکار اعتبار)" : undefined,
        },
      });
      setNotice({
        text:
          res.status === "BOUNCED"
            ? `چک ${res.sayadi_id_16} برگشت خورد و اعتبار مشتری بلافاصله قفل شد.`
            : `چک ${res.sayadi_id_16} وصول و با بدهی مشتری تسویه شد.`,
        err: res.status === "BOUNCED",
      });
      await loadAll();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در تغییر وضعیت چک", err: true });
    }
  }

  async function handleUnblockCustomer(customerId: string) {
    setNotice(null);
    try {
      const res = await apiFetch<CustomerCreditStatusItem>(
        `/api/v1/internal/finance/customers/${customerId}/credit-unblock`,
        {
          method: "POST",
          json: { reason: "تایید مدیرعامل پس از اخذ تضمین جدید و جایگزینی چک" },
        }
      );
      setNotice({ text: `قفل اعتبار ${res.company_name} توسط مدیرعامل باز شد.` });
      await loadAll();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "عدم دسترسی رفع مسدودی اعتبار", err: true });
    }
  }

  async function handleRecordTx(e: FormEvent) {
    e.preventDefault();
    setNotice(null);
    try {
      const created = await apiFetch<TreasuryTransactionItem>("/api/v1/internal/finance/transactions", {
        method: "POST",
        json: {
          book_type: txBook,
          direction: txDirection,
          category: txCategory,
          amount_irr: txAmount,
          reference_no: txRef,
          description: txDesc,
        },
      });
      setNotice({
        text: `سند ${created.transaction_number} در دفتر ${
          created.book_type === "OFFICIAL_TAX" ? "رسمی و مالیاتی" : "مدیریتی و داخلی"
        } ثبت شد.`,
      });
      await loadAll();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در ثبت سند خزانه", err: true });
    }
  }

  async function handleIssueInvoice(e: FormEvent) {
    e.preventDefault();
    if (!invOrderId) return;
    setNotice(null);
    try {
      const created = await apiFetch<FinancialInvoiceItem>("/api/v1/internal/finance/invoices", {
        method: "POST",
        json: {
          order_id: invOrderId,
          ledger_type: invLedgerType,
          notes: invNotes.trim() || undefined,
        },
      });
      setNotice({
        text: `فاکتور ${created.invoice_number} به مبلغ کل ${formatIrr(created.grand_total_irr)} ریال صادر شد.`,
      });
      setInvNotes("");
      await loadAll();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در صدور فاکتور", err: true });
    }
  }

  async function handleSettleInvoice(invoiceId: string) {
    if (!settleAmount || Number(settleAmount) <= 0) return;
    setNotice(null);
    try {
      const updated = await apiFetch<FinancialInvoiceItem>(
        `/api/v1/internal/finance/invoices/${invoiceId}/settle`,
        {
          method: "POST",
          json: {
            amount_irr: settleAmount,
            notes: settleNote.trim() || undefined,
          },
        }
      );
      setSettleInvoiceId(null);
      setSettleAmount("");
      setNotice({
        text: `پرداخت روی فاکتور ${updated.invoice_number} ثبت شد. مانده فعلی: ${formatIrr(updated.remaining_balance_irr)} ریال`,
      });
      await loadAll();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در ثبت تسویه فاکتور", err: true });
    }
  }

  async function handleApproveFinanceGate(orderId: string) {
    setNotice(null);
    try {
      const amount = prepayAmounts[orderId] || "0";
      const ref = prepayRefs[orderId] || "PREPAY-OK";
      await apiFetch(`/api/v1/internal/orders/${orderId}/finance-gate/approve`, {
        method: "POST",
        json: { prepayment_amount_irr: amount, prepayment_reference: ref },
      });
      setNotice({ text: "گیت مالی و پیش‌پرداخت سفارش با موفقیت تایید شد." });
      await loadAll();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در تایید گیت مالی", err: true });
    }
  }

  const filteredChecks = useMemo(
    () => (checkFilter === "ALL" ? checks : checks.filter((c) => c.status === checkFilter)),
    [checks, checkFilter]
  );

  const filteredTxs = useMemo(() => {
    const q = txSearch.trim().toLowerCase();
    if (!q) return txs;
    return txs.filter(
      (t) =>
        t.transaction_number.toLowerCase().includes(q) ||
        t.description.toLowerCase().includes(q) ||
        (t.reference_no || "").toLowerCase().includes(q)
    );
  }, [txs, txSearch]);

  const pendingGateOrders = useMemo(
    () => orders.filter((o) => !o.finance_gate_passed),
    [orders]
  );

  const blockedCount = credits.filter((c) => c.credit_blocked).length;
  const bouncedCount = checks.filter((c) => c.status === "BOUNCED").length;
  const officialTxCount = txs.filter((t) => t.book_type === "OFFICIAL_TAX").length;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {/* نوار دسترسی سریع گزارشات مالی */}
      <div
        className="card"
        style={{
          padding: 14,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 10,
        }}
      >
        <div style={{ fontWeight: 800, fontSize: 13.5, color: "var(--ink)" }}>
          میز کار جامع حسابداری، خزانه‌داری، چک‌ها، فاکتورها و مالیات:
        </div>
        <div className="row" style={{ gap: 8 }}>
          <Link href="/erp/costing" className="btn outline sm" style={{ textDecoration: "none" }}>
            بهای تمام‌شده سفارش‌ها
          </Link>
          <Link href="/erp/moadian" className="btn outline sm" style={{ textDecoration: "none" }}>
            سامانه مودیان
          </Link>
          <Link href="/erp/warehouse" className="btn outline sm" style={{ textDecoration: "none" }}>
            انبار و خرید مواد
          </Link>
        </div>
      </div>

      <div className="alert-banner">
        <Landmark size={16} color="var(--lapis)" />
        {canReadMgmt ? (
          <span>
            <b>دسترسی دوگانه (Dual-Ledger):</b> دسترسی به هر دو دفتر <b>رسمی/قانونی</b> و{" "}
            <b>مدیریتی/غیررسمی</b> فعال است.
          </span>
        ) : (
          <span>
            <b>تفکیک حسابداری رسمی:</b> شما صرفاً اسناد و فاکتورهای <b>دفتر رسمی (Tax Book)</b> و چک‌های صیادی را مشاهده می‌کنید.
          </span>
        )}
      </div>

      {notice && <div className={`alert-banner ${notice.err ? "err" : "ok"}`}>{notice.text}</div>}

      {/* شاخص‌های حسابداری */}
      <div className="kpi-grid">
        <div className="kpi-card">
          <div>
            <div className="kpi-label">کل مطالبات باز (بدهکاران)</div>
            <div className="kpi-value" style={{ fontSize: 17 }}>
              {summary ? `${formatIrr(summary.total_receivables_irr)} ریال` : "-"}
            </div>
            <div className="topbar-sub">{blockedCount} مشتری مسدود اعتبار</div>
          </div>
          <div className="kpi-icon warn">
            <Wallet size={20} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">فروش رسمی و مالیات ارزش افزوده</div>
            <div className="kpi-value" style={{ fontSize: 17 }}>
              {summary ? `${formatIrr(summary.official_sales_total_irr)} ریال` : "-"}
            </div>
            <div className="topbar-sub">
              مالیات VAT: {summary ? `${formatIrr(summary.official_vat_irr)} ریال` : "۰"}
            </div>
          </div>
          <div className="kpi-icon turquoise">
            <Receipt size={20} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">چک‌های صیادی در جریان</div>
            <div className="kpi-value" style={{ fontSize: 17 }}>
              {summary ? `${formatIrr(summary.checks_pending_clearing_irr)} ریال` : `${checks.length} فقره`}
            </div>
            <div className="topbar-sub">{bouncedCount} فقره چک برگشتی</div>
          </div>
          <div className="kpi-icon">
            <Banknote size={20} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">{canReadMgmt ? "سود خالص تجمیعی" : "اسناد دفتر رسمی"}</div>
            <div className="kpi-value" style={{ fontSize: 17 }}>
              {canReadMgmt && summary
                ? `${formatIrr(summary.consolidated_net_profit_irr)} ریال`
                : `${formatNumberFa(officialTxCount)} سند`}
            </div>
            <div className="topbar-sub">
              {canReadMgmt ? "تلفیق رسمی + مدیریتی" : "ثبت‌شده در دفتر رسمی"}
            </div>
          </div>
          <div className="kpi-icon success">
            <ShieldAlert size={20} />
          </div>
        </div>
      </div>

      {/* تب‌های میز کار حسابدار */}
      <div className="card" style={{ padding: 14 }}>
        <div className="tab-strip" style={{ marginBottom: 0 }}>
          {[
            { id: "OVERVIEW" as FinanceTab, label: "تراز کل و بدهکاران/بستانکاران" },
            { id: "INVOICES" as FinanceTab, label: `فاکتورها و تسویه (${formatNumberFa(invoices.length)})` },
            { id: "CHECKS" as FinanceTab, label: `چک‌های صیادی (${formatNumberFa(checks.length)})` },
            { id: "JOURNAL" as FinanceTab, label: `دفتر روزنامه و اسناد (${formatNumberFa(txs.length)})` },
            { id: "VAT_GATE" as FinanceTab, label: `ارزش افزوده و گیت مالی (${formatNumberFa(pendingGateOrders.length)})` },
          ].map((t) => (
            <button
              key={t.id}
              type="button"
              className={`tab-btn ${activeTab === t.id ? "active" : ""}`}
              onClick={() => setActiveTab(t.id)}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {/* تب ۱: تراز کل، بدهکاران و بستانکاران */}
      {activeTab === "OVERVIEW" && (
        <>
          <div className="card">
            <div className="card-header">
              <div>
                <h2>
                  <CreditCard size={18} color="var(--lapis)" /> گزارش بدهکاران، اعتبار مشتریان و چک‌های در جریان
                </h2>
                <div className="topbar-sub">
                  مانده بدهی باز، سقف اعتبار و وضعیت مسدودی مشتریان. برگشت چک اعتبار را قفل می‌کند.
                </div>
              </div>
              <button
                type="button"
                className="btn outline sm"
                onClick={() =>
                  downloadCsv(
                    "debtors_report.csv",
                    ["مشتری", "سقف اعتبار", "بدهی باز", "چک در جریان", "وضعیت"],
                    credits.map((c) => [
                      c.company_name,
                      c.credit_limit_irr,
                      c.current_debt_irr,
                      c.pending_checks_irr,
                      c.credit_blocked ? "مسدود" : "عادی",
                    ])
                  )
                }
              >
                <FileSpreadsheet size={14} /> خروجی اکسل بدهکاران
              </button>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>مشتری</th>
                    <th>سقف اعتبار (ریال)</th>
                    <th>بدهی باز فعلی</th>
                    <th>چک‌های در جریان</th>
                    <th>وضعیت اعتبار</th>
                    <th>عملیات</th>
                  </tr>
                </thead>
                <tbody>
                  {credits.map((c) => (
                    <tr key={c.customer_id}>
                      <td>
                        <strong>{c.company_name}</strong>
                      </td>
                      <td className="num">{formatIrr(c.credit_limit_irr)}</td>
                      <td className="num" style={{ fontWeight: 700 }}>{formatIrr(c.current_debt_irr)}</td>
                      <td className="num">{formatIrr(c.pending_checks_irr)}</td>
                      <td>
                        <span className={`badge ${c.credit_blocked ? "err" : "ok"}`}>
                          {c.credit_blocked ? "مسدود" : "آزاد"}
                        </span>
                      </td>
                      <td>
                        {c.credit_blocked && canUnblockCredit ? (
                          <button
                            type="button"
                            className="btn sm outline"
                            onClick={() => void handleUnblockCustomer(c.customer_id)}
                          >
                            <Unlock size={13} /> رفع مسدودی (مدیرعامل)
                          </button>
                        ) : (
                          <span style={{ fontSize: 12, color: "var(--muted)" }}>—</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {summary && summary.customer_profitability.length > 0 && (
            <div className="card">
              <div className="card-header">
                <h3>تحلیل فروش و سودآوری به تفکیک مشتری</h3>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>مشتری</th>
                      <th>فروش رسمی (ریال)</th>
                      <th>جمع فروش (ریال)</th>
                      <th>بهای تمام‌شده</th>
                      <th>سود واقعی</th>
                      <th>حاشیه سود</th>
                    </tr>
                  </thead>
                  <tbody>
                    {summary.customer_profitability.map((cp) => (
                      <tr key={cp.customer_id}>
                        <td><strong>{cp.company_name}</strong></td>
                        <td className="num">{formatIrr(cp.official_sales_irr)}</td>
                        <td className="num">{formatIrr(cp.total_revenue_irr)}</td>
                        <td className="num">{formatIrr(cp.actual_production_cost_irr)}</td>
                        <td className="num">{formatIrr(cp.real_profit_irr)}</td>
                        <td className="num">{cp.margin_pct}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}

      {/* تب ۲: فاکتورها، صدور و تسویه */}
      {activeTab === "INVOICES" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <form className="card" onSubmit={handleIssueInvoice}>
            <div className="card-header">
              <h3>
                <FileText size={17} color="var(--lapis)" /> صدور فاکتور حسابداری از روی سفارش
              </h3>
            </div>
            <div className="form-grid-3">
              <div>
                <label>انتخاب سفارش:</label>
                <select value={invOrderId} onChange={(e) => setInvOrderId(e.target.value)}>
                  {orders.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.order_number} — {o.product_title} ({o.customer_name || "-"})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label>دفتر حسابداری (رسمی / غیررسمی):</label>
                <select
                  value={invLedgerType}
                  onChange={(e) => setInvLedgerType(e.target.value as "OFFICIAL_TAX" | "MANAGEMENT_INTERNAL")}
                >
                  <option value="OFFICIAL_TAX">دفتر رسمی (+۱۰٪ ارزش افزوده)</option>
                  {canWriteMgmt && <option value="MANAGEMENT_INTERNAL">دفتر مدیریتی (غیررسمی)</option>}
                </select>
              </div>
              <div>
                <label>توضیحات فاکتور:</label>
                <input value={invNotes} onChange={(e) => setInvNotes(e.target.value)} placeholder="اختیاری..." />
              </div>
            </div>
            <div style={{ marginTop: 12 }}>
              <button type="submit" className="btn success sm" disabled={!canWriteTax && !canWriteMgmt}>
                <PlusCircle size={14} /> صدور فاکتور
              </button>
            </div>
          </form>

          <div className="card">
            <div className="card-header">
              <h3>لیست فاکتورهای صادره و تسویه حساب</h3>
              <button
                type="button"
                className="btn outline sm"
                onClick={() =>
                  downloadCsv(
                    "invoices_report.csv",
                    ["شماره فاکتور", "سفارش", "مشتری", "دفتر", "مبلغ کل", "پرداختی", "مانده", "وضعیت"],
                    invoices.map((i) => [
                      i.invoice_number,
                      i.order_number || "",
                      i.customer_name || "",
                      i.ledger_type === "OFFICIAL_TAX" ? "رسمی" : "مدیریتی",
                      i.grand_total_irr,
                      i.paid_amount_irr,
                      i.remaining_balance_irr,
                      i.status,
                    ])
                  )
                }
              >
                <FileSpreadsheet size={14} /> خروجی اکسل فاکتورها
              </button>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>شماره فاکتور</th>
                    <th>مشتری / سفارش</th>
                    <th>نوع دفتر</th>
                    <th>مبلغ پایه + VAT</th>
                    <th>مبلغ کل (ریال)</th>
                    <th>مانده باز</th>
                    <th>مودیان</th>
                    <th>عملیات</th>
                  </tr>
                </thead>
                <tbody>
                  {invoices.map((inv) => (
                    <tr key={inv.id}>
                      <td><code>{inv.invoice_number}</code></td>
                      <td>
                        <strong>{inv.customer_name || "-"}</strong>
                        <div style={{ fontSize: 11, color: "var(--muted)" }}>{inv.order_number || ""}</div>
                      </td>
                      <td>
                        <span className={`badge ${inv.ledger_type === "OFFICIAL_TAX" ? "info" : "warn"}`}>
                          {inv.ledger_type === "OFFICIAL_TAX" ? "رسمی" : "مدیریتی"}
                        </span>
                      </td>
                      <td className="num" style={{ fontSize: 11.5 }}>
                        {formatIrr(inv.subtotal_irr)} + {formatIrr(inv.vat_irr)}
                      </td>
                      <td className="num" style={{ fontWeight: 700 }}>{formatIrr(inv.grand_total_irr)}</td>
                      <td className="num" style={{ color: Number(inv.remaining_balance_irr) > 0 ? "var(--danger)" : "var(--success)", fontWeight: 700 }}>
                        {formatIrr(inv.remaining_balance_irr)}
                      </td>
                      <td>
                        <span className={`badge ${inv.moadian_status === "ACCEPTED" ? "ok" : "neutral"}`}>
                          {inv.moadian_status}
                        </span>
                      </td>
                      <td>
                        {Number(inv.remaining_balance_irr) > 0 ? (
                          settleInvoiceId === inv.id ? (
                            <div className="row" style={{ gap: 4 }}>
                              <input
                                type="number"
                                value={settleAmount}
                                onChange={(e) => setSettleAmount(e.target.value)}
                                placeholder="مبلغ..."
                                style={{ width: 110, minHeight: 30, fontSize: 11.5 }}
                              />
                              <button
                                type="button"
                                className="btn success sm"
                                onClick={() => void handleSettleInvoice(inv.id)}
                              >
                                ثبت
                              </button>
                              <button
                                type="button"
                                className="btn ghost sm"
                                onClick={() => setSettleInvoiceId(null)}
                              >
                                لغو
                              </button>
                            </div>
                          ) : (
                            <button
                              type="button"
                              className="btn outline sm"
                              onClick={() => {
                                setSettleInvoiceId(inv.id);
                                setSettleAmount(inv.remaining_balance_irr);
                              }}
                            >
                              ثبت دریافت / تسویه
                            </button>
                          )
                        ) : (
                          <span className="badge ok">تسویه کامل</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* تب ۳: چک‌های صیادی */}
      {activeTab === "CHECKS" && (
        <div className="grid-2">
          <form className="card" onSubmit={handleCreateCheck}>
            <div className="card-header">
              <h2>
                <PlusCircle size={18} color="var(--lapis)" /> ثبت چک صیادی جدید
              </h2>
            </div>
            <div className="form-grid-2">
              <div className="field">
                <label>مشتری صادرکننده چک</label>
                <select value={chkCustId} onChange={(e) => setChkCustId(e.target.value)} required>
                  {credits.map((c) => (
                    <option key={c.customer_id} value={c.customer_id}>
                      {c.company_name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label>شناسه ۱۶ رقمی صیادی</label>
                <input
                  value={sayadiId}
                  onChange={(e) => setSayadiId(e.target.value)}
                  minLength={16}
                  maxLength={16}
                  dir="ltr"
                  required
                />
              </div>
              <div className="field">
                <label>نام بانک</label>
                <input value={bankName} onChange={(e) => setBankName(e.target.value)} required />
              </div>
              <div className="field">
                <label>شماره چک</label>
                <input value={checkNo} onChange={(e) => setCheckNo(e.target.value)} dir="ltr" required />
              </div>
              <div className="field">
                <label>مبلغ (ریال)</label>
                <input value={chkAmount} onChange={(e) => setChkAmount(e.target.value)} dir="ltr" required />
              </div>
              <div className="field">
                <label>تاریخ سررسید</label>
                <input type="date" value={chkDueDate} onChange={(e) => setChkDueDate(e.target.value)} dir="ltr" required />
              </div>
            </div>
            <button type="submit" className="btn btn-primary" style={{ marginTop: 12 }}>
              <Banknote size={15} /> ثبت چک در دفتر دریافتنی‌ها
            </button>
          </form>

          <div className="card">
            <div className="card-header">
              <h2>وضعیت چک‌های صیادی</h2>
              <select
                value={checkFilter}
                onChange={(e) => setCheckFilter(e.target.value as typeof checkFilter)}
                style={{ width: "auto", minWidth: 140 }}
              >
                <option value="ALL">همه چک‌ها</option>
                <option value="PENDING_CLEARING">در جریان</option>
                <option value="CLEARED">وصول شده</option>
                <option value="BOUNCED">برگشتی</option>
              </select>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>صیادی / مشتری</th>
                    <th>مبلغ (ریال)</th>
                    <th>سررسید</th>
                    <th>وضعیت</th>
                    <th>عملیات</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredChecks.map((ch) => (
                    <tr key={ch.id}>
                      <td>
                        <code dir="ltr">{ch.sayadi_id_16}</code>
                        <div style={{ fontSize: 11, color: "var(--muted)" }}>
                          {ch.customer_name || ch.bank_name}
                        </div>
                      </td>
                      <td className="num">{formatIrr(ch.amount_irr)}</td>
                      <td style={{ fontSize: 12 }}>{formatJalaliDate(ch.due_date)}</td>
                      <td>
                        <span
                          className={`badge ${
                            ch.status === "CLEARED" ? "ok" : ch.status === "BOUNCED" ? "err" : "warn"
                          }`}
                        >
                          {ch.status === "CLEARED" ? "وصول شد" : ch.status === "BOUNCED" ? "برگشت خورد" : "در جریان"}
                        </span>
                      </td>
                      <td>
                        {ch.status === "PENDING_CLEARING" ? (
                          <div className="row" style={{ gap: 4 }}>
                            <button type="button" className="btn sm outline" onClick={() => void handleCheckStatus(ch.id, "CLEARED")}>
                              <CheckCircle2 size={12} /> وصول
                            </button>
                            <button
                              type="button"
                              className="btn sm danger"
                              onClick={() => void handleCheckStatus(ch.id, "BOUNCED")}
                            >
                              <AlertOctagon size={12} /> برگشت
                            </button>
                          </div>
                        ) : (
                          "—"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* تب ۴: دفتر روزنامه و اسناد خزانه‌داری */}
      {activeTab === "JOURNAL" && (
        <div className="grid-2">
          <form className="card" onSubmit={handleRecordTx}>
            <div className="card-header">
              <h2>
                <Landmark size={18} color="var(--lapis)" /> ثبت سند در دفتر روزنامه / خزانه
              </h2>
            </div>
            <div className="form-grid-2">
              <div className="field">
                <label>دفتر حسابداری</label>
                <select value={txBook} onChange={(e) => setTxBook(e.target.value as "OFFICIAL_TAX" | "MANAGEMENT_INTERNAL")}>
                  <option value="OFFICIAL_TAX">دفتر رسمی و قانونی (Tax Book)</option>
                  {canWriteMgmt && <option value="MANAGEMENT_INTERNAL">دفتر مدیریتی (غیررسمی)</option>}
                </select>
              </div>
              <div className="field">
                <label>نوع عملیات</label>
                <select value={txDirection} onChange={(e) => setTxDirection(e.target.value)}>
                  <option value="OUTFLOW_PURCHASE">پرداخت خرید مواد اولیه</option>
                  <option value="OUTFLOW_EXPENSE">پرداخت هزینه جاری و سربار</option>
                  <option value="INFLOW_RECEIPT">دریافت وجه از مشتری</option>
                </select>
              </div>
              <div className="field">
                <label>سرفصل حساب</label>
                <select value={txCategory} onChange={(e) => setTxCategory(e.target.value)}>
                  <option value="RAW_MATERIAL_PURCHASE">خرید فیلم و مرکب و حلال</option>
                  <option value="PAYROLL_AND_OVERHEAD">حقوق و دستمزد و سربار کارخانه</option>
                  <option value="CUSTOMER_PAYMENT">دریافت بابت فاکتور فروش</option>
                  <option value="TOOLING_EXPENSE">هزینه سیلندر و کلیشه و قالب</option>
                </select>
              </div>
              <div className="field">
                <label>مبلغ (ریال)</label>
                <input value={txAmount} onChange={(e) => setTxAmount(e.target.value)} dir="ltr" required />
              </div>
              <div className="field">
                <label>شماره سند / فاکتور</label>
                <input value={txRef} onChange={(e) => setTxRef(e.target.value)} dir="ltr" />
              </div>
              <div className="field">
                <label>شرح سند</label>
                <input value={txDesc} onChange={(e) => setTxDesc(e.target.value)} required />
              </div>
            </div>
            <button type="submit" className="btn btn-primary" style={{ marginTop: 12 }} disabled={!canWriteTax && !canWriteMgmt}>
              ثبت سند حسابداری
            </button>
          </form>

          <div className="card">
            <div className="card-header">
              <h2>دفتر روزنامه و اسناد ثبت‌شده</h2>
              <div className="row" style={{ gap: 6 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
                  <Search size={14} color="var(--muted)" />
                  <input
                    value={txSearch}
                    onChange={(e) => setTxSearch(e.target.value)}
                    placeholder="جستجو در شرح یا شماره سند..."
                    style={{ width: 170, minHeight: 32, fontSize: 12 }}
                  />
                </div>
                <button
                  type="button"
                  className="btn outline sm"
                  onClick={() =>
                    downloadCsv(
                      "journal_ledger.csv",
                      ["شماره سند", "دفتر", "سرفصل", "مبلغ", "شرح"],
                      filteredTxs.map((t) => [t.transaction_number, t.book_type, t.category, t.amount_irr, t.description])
                    )
                  }
                >
                  <FileSpreadsheet size={13} /> اکسل
                </button>
              </div>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>شماره سند</th>
                    <th>دفتر</th>
                    <th>شرح</th>
                    <th>مبلغ (ریال)</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredTxs.map((t) => (
                    <tr key={t.id}>
                      <td><code dir="ltr">{t.transaction_number}</code></td>
                      <td>
                        <span className={`badge ${t.book_type === "OFFICIAL_TAX" ? "info" : "warn"}`}>
                          {t.book_type === "OFFICIAL_TAX" ? "رسمی" : "مدیریتی"}
                        </span>
                      </td>
                      <td style={{ fontSize: 12 }}>{t.description}</td>
                      <td className="num">{formatIrr(t.amount_irr)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* تب ۵: ارزش افزوده و گیت مالی سفارش‌ها */}
      {activeTab === "VAT_GATE" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div className="card">
            <div className="card-header">
              <h3>خلاصه مالیات بر ارزش افزوده (VAT) و سامانه مودیان</h3>
              <Link href="/erp/moadian" className="btn sm" style={{ textDecoration: "none" }}>
                ورود به پنل ارسال مودیان
              </Link>
            </div>
            <div className="grid-3">
              <div className="sub-panel">
                <div style={{ fontSize: 12, color: "var(--muted)" }}>فروش رسمی مشمول مالیات</div>
                <strong className="num" style={{ fontSize: 16 }}>
                  {summary ? `${formatIrr(summary.official_sales_subtotal_irr)} ریال` : "-"}
                </strong>
              </div>
              <div className="sub-panel">
                <div style={{ fontSize: 12, color: "var(--muted)" }}>مالیات ارزش افزوده (۱۰٪)</div>
                <strong className="num" style={{ fontSize: 16, color: "var(--lapis)" }}>
                  {summary ? `${formatIrr(summary.official_vat_irr)} ریال` : "-"}
                </strong>
              </div>
              <div className="sub-panel">
                <div style={{ fontSize: 12, color: "var(--muted)" }}>اسناد تاییدشده در مودیان</div>
                <strong className="num" style={{ fontSize: 16, color: "var(--success)" }}>
                  {summary ? formatNumberFa(summary.official_moadian_accepted_count) : "۰"} فاکتور
                </strong>
              </div>
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <h3>سفارش‌های در انتظار تایید پیش‌پرداخت و گیت مالی</h3>
            </div>
            {pendingGateOrders.length === 0 ? (
              <p style={{ color: "var(--muted)", margin: 0 }}>همه سفارش‌ها از گیت مالی عبور کرده‌اند.</p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>شماره سفارش</th>
                      <th>مشتری / محصول</th>
                      <th>مبلغ کل (ریال)</th>
                      <th>مبلغ پیش‌پرداخت</th>
                      <th>شماره فیش / مرجع</th>
                      <th>تایید گیت</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pendingGateOrders.map((o) => (
                      <tr key={o.id}>
                        <td><code>{o.order_number}</code></td>
                        <td>
                          <strong>{o.customer_name || "-"}</strong>
                          <div style={{ fontSize: 11, color: "var(--muted)" }}>{o.product_title}</div>
                        </td>
                        <td className="num">{o.total_price_irr ? formatIrr(o.total_price_irr) : "-"}</td>
                        <td>
                          <input
                            type="number"
                            value={prepayAmounts[o.id] ?? "0"}
                            onChange={(e) => setPrepayAmounts((p) => ({ ...p, [o.id]: e.target.value }))}
                            style={{ width: 130, minHeight: 32, fontSize: 12 }}
                          />
                        </td>
                        <td>
                          <input
                            value={prepayRefs[o.id] ?? ""}
                            onChange={(e) => setPrepayRefs((p) => ({ ...p, [o.id]: e.target.value }))}
                            placeholder="شماره فیش..."
                            style={{ width: 130, minHeight: 32, fontSize: 12 }}
                          />
                        </td>
                        <td>
                          <button
                            type="button"
                            className="btn success sm"
                            disabled={!canApproveGate}
                            onClick={() => void handleApproveFinanceGate(o.id)}
                          >
                            <CheckCircle2 size={13} /> تایید گیت مالی
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default function FinancePage() {
  return (
    <ErpShell
      title="مالی، حسابداری جامع و خزانه‌داری دوگانه"
      subtitle="مدیریت بدهکاران و بستانکاران، فاکتورها و تسویه، چک‌های صیادی، دفتر روزنامه، مالیات ارزش افزوده و گیت مالی"
    >
      {(user) => <DualBookFinanceBoard user={user} />}
    </ErpShell>
  );
}

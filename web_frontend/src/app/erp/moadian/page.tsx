"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { CheckCircle2, FileCheck2, ReceiptText, Send, ShieldCheck, XCircle } from "lucide-react";
import { ErpShell } from "@/components/ErpShell";
import { apiFetch, formatIrr, formatJalaliDateTime, formatNumberFa, hasAnyPerm, hasPerm } from "@/lib/api";
import type {
  FinancialInvoiceItem,
  MoadianSubmissionItem,
  SalesOrder,
  UserSummary,
} from "@/lib/types";

function MoadianAndInvoicesBoard({ user }: { user: UserSummary }) {
  const canWriteMgmt = hasPerm(user.permissions, "finance:management_book:write");
  const canSendMoadian = hasPerm(user.permissions, "finance:moadian:send");

  const [orders, setOrders] = useState<SalesOrder[]>([]);
  const [invoices, setInvoices] = useState<FinancialInvoiceItem[]>([]);
  const [submissions, setSubmissions] = useState<MoadianSubmissionItem[]>([]);
  const [selectedOrderId, setSelectedOrderId] = useState("");
  const [ledgerType, setLedgerType] = useState<"OFFICIAL_TAX" | "MANAGEMENT_INTERNAL">("OFFICIAL_TAX");
  const [commodityCode, setCommodityCode] = useState("2720000000001");
  const [selectedPayload, setSelectedPayload] = useState<Record<string, unknown> | null>(null);
  const [notice, setNotice] = useState<{ text: string; err?: boolean } | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [ords, invs, subs] = await Promise.all([
        apiFetch<SalesOrder[]>("/api/v1/internal/orders").catch(() => []),
        apiFetch<FinancialInvoiceItem[]>("/api/v1/internal/finance/invoices"),
        apiFetch<MoadianSubmissionItem[]>("/api/v1/internal/finance/moadian/submissions"),
      ]);
      setOrders(ords);
      setInvoices(invs);
      setSubmissions(subs);
      if (ords.length > 0 && !selectedOrderId) setSelectedOrderId(ords[0].id);
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در بارگذاری سامانه مودیان", err: true });
    }
  }, [selectedOrderId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleIssueInvoice(e: FormEvent) {
    e.preventDefault();
    if (!selectedOrderId) return;
    setNotice(null);
    try {
      const created = await apiFetch<FinancialInvoiceItem>("/api/v1/internal/finance/invoices/from-order", {
        method: "POST",
        json: {
          order_id: selectedOrderId,
          ledger_type: ledgerType,
          commodity_code_13: commodityCode.trim() || undefined,
          notes: "صدور خودکار فاکتور نهایی مطابق وزن باسکول",
        },
      });
      setNotice({
        text: `فاکتور ${created.invoice_number} با وزن باسکول ${created.scale_net_weight_kg} kg (انحراف ${created.weight_variance_pct}٪) صادر شد.`,
      });
      await loadAll();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در صدور فاکتور", err: true });
    }
  }

  async function handleMoadianSubmit(
    invoiceId: string,
    submissionType: "ORIGINAL" | "CORRECTION" | "CANCELLATION"
  ) {
    setNotice(null);
    try {
      const res = await apiFetch<MoadianSubmissionItem>("/api/v1/internal/finance/moadian/submit", {
        method: "POST",
        json: { invoice_id: invoiceId, submission_type: submissionType },
      });
      setSelectedPayload(res.payload_json);
      setNotice({
        text: `صورتحساب الکترونیکی نوع ۱ (${submissionType}) با شماره مالیاتی ۲۲ رقمی ${res.tax_id_22} در سامانه مودیان تایید شد.`,
      });
      await loadAll();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در ارسال به سامانه مودیان", err: true });
    }
  }

  async function handleSettleInvoice(inv: FinancialInvoiceItem) {
    setNotice(null);
    try {
      const payAmt = Number(inv.remaining_balance_irr);
      if (payAmt <= 0) return;
      const updated = await apiFetch<FinancialInvoiceItem>(
        `/api/v1/internal/finance/invoices/${inv.id}/settle`,
        {
          method: "POST",
          json: {
            amount_irr: payAmt.toFixed(2),
            category: "FINAL_SETTLEMENT",
            reference_no: `SETTLE-${inv.invoice_number}`,
            description: `تسویه کامل مانده فاکتور ${inv.invoice_number}`,
          },
        }
      );
      setNotice({ text: `فاکتور ${updated.invoice_number} به‌طور کامل تسویه شد.` });
      await loadAll();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در ثبت تسویه", err: true });
    }
  }

  return (
    <>
      {notice && <div className={`alert-banner ${notice.err ? "err" : "ok"}`}>{notice.text}</div>}

      <div className="card featured" style={{ marginBottom: 18 }}>
        <div className="card-header">
          <div>
            <h2>
              <ReceiptText size={18} color="var(--lapis)" /> صدور فاکتور نهایی مطابق باسکول انبار
              (تلورانس ۱۰٪±)
            </h2>
            <div className="topbar-sub">
              وزن خالص توزین‌شده روی باسکول انبار جایگزین وزن سفارش می‌شود و در محدوده ±۱۰٪ قرارداد،
              فاکتور رسمی (با ۱۰٪ VAT) یا مدیریتی صادر می‌گردد.
            </div>
          </div>
        </div>
        <form onSubmit={handleIssueInvoice}>
          <div className="grid-3" style={{ gap: 12 }}>
            <div>
              <label>سفارش تولید</label>
              <select
                value={selectedOrderId}
                onChange={(e) => setSelectedOrderId(e.target.value)}
                required
              >
                {orders.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.order_number} — {o.product_title} ({o.target_weight_kg} kg)
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label>نوع دفتر فاکتور</label>
              <select
                value={ledgerType}
                onChange={(e) =>
                  setLedgerType(e.target.value as "OFFICIAL_TAX" | "MANAGEMENT_INTERNAL")
                }
              >
                <option value="OFFICIAL_TAX">فاکتور رسمی (ارسال به مودیان + VAT)</option>
                {canWriteMgmt && (
                  <option value="MANAGEMENT_INTERNAL">صورتحساب مدیریتی (بدون VAT)</option>
                )}
              </select>
            </div>
            <div>
              <label>شناسه ۱۳ رقمی کالا/خدمت مودیان</label>
              <input
                dir="ltr"
                value={commodityCode}
                onChange={(e) => setCommodityCode(e.target.value)}
                maxLength={13}
                minLength={13}
              />
            </div>
          </div>
          <button type="submit" className="btn" style={{ marginTop: 12 }}>
            صدور فاکتور تعدیل‌شده با باسکول
          </button>
        </form>
      </div>

      <div className="card" style={{ marginBottom: 18 }}>
        <h2>لیست فاکتورهای مالی و وضعیت ارسال به سامانه مودیان</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>شماره فاکتور / سفارش</th>
                <th>دفتر</th>
                <th>توزین باسکول vs سفارش</th>
                <th>مبلغ کل / مانده (ریال)</th>
                <th>وضعیت مودیان (۲۲ رقمی)</th>
                <th>عملیات</th>
              </tr>
            </thead>
            <tbody>
              {invoices.map((inv) => (
                <tr key={inv.id}>
                  <td>
                    <code>{inv.invoice_number}</code>
                    <div className="topbar-sub">
                      {inv.order_number} • {inv.customer_name}
                    </div>
                  </td>
                  <td>
                    <span
                      className={`badge ${
                        inv.ledger_type === "OFFICIAL_TAX" ? "info" : "neutral"
                      }`}
                    >
                      {inv.ledger_type === "OFFICIAL_TAX" ? "رسمی" : "مدیریتی"}
                    </span>
                  </td>
                  <td>
                    <b>{inv.scale_net_weight_kg} kg</b> / {inv.ordered_weight_kg} kg
                    <div>
                      <span className={`badge ${inv.within_10pct_tolerance ? "ok" : "err"}`}>
                        انحراف {formatNumberFa(inv.weight_variance_pct)}٪
                      </span>
                    </div>
                  </td>
                  <td>
                    <b>{formatIrr(inv.grand_total_irr)}</b>
                    <div className="topbar-sub">
                      مانده: {formatIrr(inv.remaining_balance_irr)} ({inv.status})
                    </div>
                  </td>
                  <td>
                    {inv.moadian_tax_id_22 ? (
                      <div>
                        <span className="badge ok">
                          <CheckCircle2 size={12} /> {inv.moadian_status}
                        </span>
                        <div style={{ marginTop: 3 }}>
                          <code dir="ltr">{inv.moadian_tax_id_22}</code>
                        </div>
                      </div>
                    ) : (
                      <span className="badge warn">{inv.moadian_status}</span>
                    )}
                  </td>
                  <td>
                    <div className="row" style={{ gap: 6 }}>
                      {canSendMoadian &&
                        inv.ledger_type === "OFFICIAL_TAX" &&
                        inv.status !== "CANCELLED" && (
                          <>
                            {!inv.moadian_tax_id_22 ? (
                              <button
                                type="button"
                                className="btn sm"
                                onClick={() => void handleMoadianSubmit(inv.id, "ORIGINAL")}
                              >
                                <Send size={12} /> ارسال به مودیان
                              </button>
                            ) : (
                              <>
                                <button
                                  type="button"
                                  className="btn outline sm"
                                  onClick={() => void handleMoadianSubmit(inv.id, "CORRECTION")}
                                >
                                  اصلاحی
                                </button>
                                <button
                                  type="button"
                                  className="btn danger sm"
                                  onClick={() => void handleMoadianSubmit(inv.id, "CANCELLATION")}
                                >
                                  <XCircle size={12} /> ابطالی
                                </button>
                              </>
                            )}
                          </>
                        )}
                      {Number(inv.remaining_balance_irr) > 0 && inv.status !== "CANCELLED" && (
                        <button
                          type="button"
                          className="btn success sm"
                          onClick={() => void handleSettleInvoice(inv)}
                        >
                          تسویه مانده
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <h2>
          <ShieldCheck size={18} color="var(--turquoise)" /> لاگ ارسال‌های سامانه مودیان (نوع اول B2B)
        </h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>شماره منحصربه‌فرد مالیاتی (۲۲ رقمی)</th>
                <th>نوع</th>
                <th>حافظه / کالا</th>
                <th>کد رهگیری و امضا</th>
                <th>زمان ارسال</th>
                <th>ساختار JSON</th>
              </tr>
            </thead>
            <tbody>
              {submissions.map((s) => (
                <tr key={s.id}>
                  <td>
                    <code dir="ltr">{s.tax_id_22}</code>
                    {s.parent_tax_id_22 && (
                      <div className="topbar-sub">
                        مرجع: <code dir="ltr">{s.parent_tax_id_22}</code>
                      </div>
                    )}
                  </td>
                  <td>
                    <span className="badge info">{s.submission_type}</span>
                  </td>
                  <td>
                    حافظه <code>{s.memory_id_6}</code> • کالا <code>{s.commodity_code_13}</code>
                  </td>
                  <td>
                    <div>
                      <code>{s.reference_number}</code>
                    </div>
                    <div className="topbar-sub">SHA256: {s.signature_digest.slice(0, 16)}...</div>
                  </td>
                  <td>{formatJalaliDateTime(s.submitted_at)}</td>
                  <td>
                    <button
                      type="button"
                      className="btn outline sm"
                      onClick={() => setSelectedPayload(s.payload_json)}
                    >
                      <FileCheck2 size={12} /> مشاهده Payload
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {selectedPayload && (
          <pre
            dir="ltr"
            style={{
              marginTop: 14,
              background: "#0f172a",
              color: "#e2e8f0",
              padding: 14,
              borderRadius: 12,
              fontSize: 12,
              overflowX: "auto",
            }}
          >
            {JSON.stringify(selectedPayload, null, 2)}
          </pre>
        )}
      </div>
    </>
  );
}

export default function MoadianPage() {
  return (
    <ErpShell
      title="سامانه مودیان و صدور فاکتور باسکول (فاز ۴)"
      subtitle="تولید شماره مالیاتی ۲۲ رقمی، امضای الکترونیکی، ارسال صورتحساب نوع ۱ (اصلی / اصلاحی / ابطالی) و تعدیل وزن خالص"
    >
      {(user) =>
        hasAnyPerm(user.permissions, ["finance:moadian:send", "finance:tax_book:read"]) ? (
          <MoadianAndInvoicesBoard user={user} />
        ) : (
          <div className="alert-banner err">شما دسترسی به ماژول سامانه مودیان را ندارید.</div>
        )
      }
    </ErpShell>
  );
}

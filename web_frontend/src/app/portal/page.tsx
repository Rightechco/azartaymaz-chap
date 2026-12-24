"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Award,
  Banknote,
  CheckCircle2,
  CreditCard,
  FileCheck2,
  FileUp,
  LogOut,
  Package,
  RefreshCw,
  Truck,
  Wallet,
  Wrench,
} from "lucide-react";
import { PersianBrandEmblem } from "@/components/PersianMotif";
import { apiFetch, formatIrr, formatJalaliDate, formatNumberFa } from "@/lib/api";
import type {
  PortalCoaItem,
  PortalDispatchItem,
  PortalWalletResponse,
  SalesOrder,
  UserSummary,
} from "@/lib/types";

interface PortalTooling {
  id: string;
  code: string;
  tool_type: string;
  name: string;
}

interface PortalProforma {
  id: string;
  proforma_number: string;
  product_title: string;
  quantity_labels: number;
  finished_net_weight_kg: string;
  unit_price_per_kg_irr: string;
  grand_total_irr: string;
  status: string;
}

interface PortalTracking {
  order_id: string;
  order_number: string;
  current_station_label_fa: string;
  timeline: { code: string; label_fa: string; state: string }[];
}

interface PortalProof {
  order_id: string;
  order_number: string;
  artwork_filename: string | null;
  proof_notes: string | null;
  proof_sent_at: string | null;
  proof_approved: boolean;
  customer_signer_name: string | null;
  customer_signature_hash: string | null;
}

export default function B2BPortalPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserSummary | null>(null);
  const [tooling, setTooling] = useState<PortalTooling[]>([]);
  const [proformas, setProformas] = useState<PortalProforma[]>([]);
  const [orders, setOrders] = useState<SalesOrder[]>([]);
  const [trackingMap, setTrackingMap] = useState<Record<string, PortalTracking>>({});
  const [proofMap, setProofMap] = useState<Record<string, PortalProof>>({});
  const [coaMap, setCoaMap] = useState<Record<string, PortalCoaItem[]>>({});
  const [dispatchMap, setDispatchMap] = useState<Record<string, PortalDispatchItem[]>>({});
  const [wallet, setWallet] = useState<PortalWalletResponse | null>(null);
  const [reorderQty, setReorderQty] = useState(100000);
  const [chkSayadi, setChkSayadi] = useState("9988776655443322");
  const [chkBank, setChkBank] = useState("بانک ملت");
  const [chkNo, setChkNo] = useState("654912");
  const [chkAmt, setChkAmt] = useState("100000000");
  const [chkDue, setChkDue] = useState(
    () => new Date(Date.now() + 20 * 86400_000).toISOString().slice(0, 10)
  );
  const [notice, setNotice] = useState<{ text: string; err?: boolean } | null>(null);

  const loadPortal = useCallback(async () => {
    try {
      const me = await apiFetch<UserSummary>("/api/v1/auth/me");
      if (me.role_code !== "CUSTOMER_B2B") {
        router.replace("/erp");
        return;
      }
      setUser(me);
      const [t, pfs, ords, wal] = await Promise.all([
        apiFetch<PortalTooling[]>("/api/v1/portal/tooling"),
        apiFetch<PortalProforma[]>("/api/v1/portal/proformas"),
        apiFetch<SalesOrder[]>("/api/v1/portal/orders"),
        apiFetch<PortalWalletResponse>("/api/v1/portal/wallet").catch(() => null),
      ]);
      setTooling(t);
      setProformas(pfs);
      setOrders(ords);
      setWallet(wal);

      const trNext: Record<string, PortalTracking> = {};
      const prNext: Record<string, PortalProof> = {};
      const coaNext: Record<string, PortalCoaItem[]> = {};
      const dspNext: Record<string, PortalDispatchItem[]> = {};

      await Promise.all(
        ords.map(async (o) => {
          const [tr, coas, dsps] = await Promise.all([
            apiFetch<PortalTracking>(`/api/v1/portal/orders/${o.id}/tracking`),
            apiFetch<PortalCoaItem[]>(`/api/v1/portal/orders/${o.id}/coa`).catch(() => []),
            apiFetch<PortalDispatchItem[]>(`/api/v1/portal/orders/${o.id}/dispatch`).catch(() => []),
          ]);
          trNext[o.id] = tr;
          coaNext[o.id] = coas;
          dspNext[o.id] = dsps;
          try {
            prNext[o.id] = await apiFetch<PortalProof>(`/api/v1/portal/orders/${o.id}/proof`);
          } catch {
            // ignored
          }
        })
      );
      setTrackingMap(trNext);
      setProofMap(prNext);
      setCoaMap(coaNext);
      setDispatchMap(dspNext);
    } catch {
      router.replace("/login");
    }
  }, [router]);

  useEffect(() => {
    void loadPortal();
  }, [loadPortal]);

  async function handleReorder(toolingId: string) {
    setNotice(null);
    try {
      const ord = await apiFetch<SalesOrder>("/api/v1/portal/reorder", {
        method: "POST",
        json: { tooling_id: toolingId, quantity_labels: reorderQty, is_official_vat: true },
      });
      setNotice({ text: `سفارش تکراری ${ord.order_number} با موفقیت ثبت و به جریان افتاد.` });
      await loadPortal();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا", err: true });
    }
  }

  async function handleArtworkUpload(orderId: string, file: File | undefined) {
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      await apiFetch(`/api/v1/portal/orders/${orderId}/artwork`, { method: "POST", body: fd });
      setNotice({ text: "فایل طراحی با موفقیت برای لیتوگرافی کارخانه ارسال و بررسی اولیه شد." });
      await loadPortal();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا", err: true });
    }
  }

  async function handleSignProof(orderId: string) {
    if (!user) return;
    try {
      await apiFetch(`/api/v1/portal/orders/${orderId}/proof/sign`, {
        method: "POST",
        json: { signer_full_name: user.full_name, legal_acknowledgment_accepted: true },
      });
      setNotice({ text: "امضای دیجیتال تایید شیت چاپی با موفقیت ثبت قانونی شد." });
      await loadPortal();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا", err: true });
    }
  }

  async function handleLogout() {
    await apiFetch("/api/v1/auth/logout", { method: "POST" }).catch(() => undefined);
    router.replace("/login");
  }

  async function handlePortalOnlinePay(invoiceId: string, amountIrr: string) {
    setNotice(null);
    try {
      const res = await apiFetch<{ invoice_number: string }>("/api/v1/portal/payments/online", {
        method: "POST",
        json: { invoice_id: invoiceId, amount_irr: amountIrr, gateway_name: "SHAPARAK_PORTAL" },
      });
      setNotice({ text: `پرداخت آنلاین بابت فاکتور ${res.invoice_number} با موفقیت ثبت و تسویه شد.` });
      await loadPortal();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در پرداخت آنلاین", err: true });
    }
  }

  async function handleSubmitPortalCheck(e: React.FormEvent) {
    e.preventDefault();
    setNotice(null);
    try {
      const res = await apiFetch<{ sayadi_id_16: string }>("/api/v1/portal/checks", {
        method: "POST",
        json: {
          sayadi_id_16: chkSayadi.trim(),
          bank_name: chkBank,
          check_number: chkNo,
          amount_irr: chkAmt,
          due_date: chkDue,
        },
      });
      setNotice({ text: `چک صیادی ${res.sayadi_id_16} با موفقیت در کارتابل مالی کارخانه ثبت شد.` });
      await loadPortal();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در ثبت چک صیادی", err: true });
    }
  }

  if (!user) {
    return (
      <main style={{ minHeight: "100vh", display: "grid", placeItems: "center", color: "var(--muted)" }}>
        در حال ورود به پورتال اختصاصی سفارش‌دهندگان B2B...
      </main>
    );
  }

  return (
    <main className="content">
      <header className="topbar">
        <div className="row" style={{ gap: 12 }}>
          <PersianBrandEmblem size={40} />
          <div>
            <h1 className="topbar-title">پورتال اختصاصی مشتریان B2B (ایزوله)</h1>
            <div className="topbar-sub">
              {user.full_name} • {formatJalaliDate(new Date())}
            </div>
          </div>
        </div>
        <div className="row">
          <span className="badge turquoise">شبکه امن ایزوله مشتری</span>
          <button type="button" className="btn outline sm" onClick={() => void handleLogout()}>
            <LogOut size={14} /> خروج
          </button>
        </div>
      </header>

      {notice && <div className={`alert-banner ${notice.err ? "err" : "ok"}`}>{notice.text}</div>}

      <div className="kpi-grid">
        <div className="kpi-card">
          <div>
            <div className="kpi-label">کلیشه و سیلندرهای فعال شما</div>
            <div className="kpi-value">{formatNumberFa(tooling.length)}</div>
          </div>
          <div className="kpi-icon">
            <Wrench size={20} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">پیش‌فاکتورهای صادرشده</div>
            <div className="kpi-value">{formatNumberFa(proformas.length)}</div>
          </div>
          <div className="kpi-icon turquoise">
            <FileCheck2 size={20} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">سفارش‌های فعال و آرشیو</div>
            <div className="kpi-value">{formatNumberFa(orders.length)}</div>
          </div>
          <div className="kpi-icon success">
            <Package size={20} />
          </div>
        </div>
        {wallet && (
          <div className="kpi-card">
            <div>
              <div className="kpi-label">مانده بدهی باز و اعتبار</div>
              <div className="kpi-value" style={{ fontSize: 18 }}>
                {formatIrr(wallet.current_debt_irr)}
              </div>
              <div className="topbar-sub">
                سقف اعتبار: {formatIrr(wallet.credit_limit_irr)}
              </div>
            </div>
            <div className="kpi-icon warn">
              <Wallet size={20} />
            </div>
          </div>
        )}
      </div>

      {wallet && (
        <div className="grid-2" style={{ marginBottom: 18 }}>
          <div className="card">
            <h3>
              <CreditCard size={16} color="var(--lapis)" /> فاکتورهای مالی (رسمی / غیررسمی) و
              پرداخت آنلاین
            </h3>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>شماره فاکتور</th>
                    <th>نوع</th>
                    <th>مانده قابل پرداخت</th>
                    <th>وضعیت / پرداخت</th>
                  </tr>
                </thead>
                <tbody>
                  {wallet.invoices.map((inv) => (
                    <tr key={inv.id}>
                      <td>
                        <code>{inv.invoice_number}</code>
                        {inv.moadian_tax_id_22 && (
                          <div className="topbar-sub">
                            مودیان: <code dir="ltr">{inv.moadian_tax_id_22.slice(0, 12)}...</code>
                          </div>
                        )}
                      </td>
                      <td>
                        <span
                          className={`badge ${
                            inv.ledger_type === "OFFICIAL_TAX" ? "info" : "neutral"
                          }`}
                        >
                          {inv.ledger_type === "OFFICIAL_TAX" ? "رسمی" : "غیررسمی"}
                        </span>
                      </td>
                      <td>
                        <b>{formatIrr(inv.remaining_balance_irr)}</b>
                        <div className="topbar-sub">کل: {formatIrr(inv.grand_total_irr)}</div>
                      </td>
                      <td>
                        {Number(inv.remaining_balance_irr) > 0 && inv.status !== "CANCELLED" ? (
                          <button
                            type="button"
                            className="btn success sm"
                            onClick={() =>
                              void handlePortalOnlinePay(inv.id, inv.remaining_balance_irr)
                            }
                          >
                            پرداخت آنلاین شاپرک
                          </button>
                        ) : (
                          <span className="badge ok">تسویه شده</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card">
            <h3>
              <Banknote size={16} color="var(--turquoise)" /> ثبت چک صیادی و تصویر چک
            </h3>
            <form onSubmit={handleSubmitPortalCheck}>
              <div className="grid-2" style={{ gap: 10 }}>
                <div>
                  <label>شناسه صیادی ۱۶ رقمی</label>
                  <input
                    dir="ltr"
                    value={chkSayadi}
                    onChange={(e) => setChkSayadi(e.target.value)}
                    pattern="\d{16}"
                    maxLength={16}
                    required
                  />
                </div>
                <div>
                  <label>نام بانک</label>
                  <input value={chkBank} onChange={(e) => setChkBank(e.target.value)} required />
                </div>
                <div>
                  <label>شماره چک</label>
                  <input dir="ltr" value={chkNo} onChange={(e) => setChkNo(e.target.value)} required />
                </div>
                <div>
                  <label>مبلغ (ریال)</label>
                  <input
                    dir="ltr"
                    type="number"
                    value={chkAmt}
                    onChange={(e) => setChkAmt(e.target.value)}
                    required
                  />
                </div>
                <div>
                  <label>تاریخ سررسید</label>
                  <input
                    dir="ltr"
                    type="date"
                    value={chkDue}
                    onChange={(e) => setChkDue(e.target.value)}
                    required
                  />
                </div>
              </div>
              <button type="submit" className="btn turquoise sm" style={{ marginTop: 10 }}>
                ارسال چک صیادی به خزانه‌داری
              </button>
            </form>
            {wallet.checks.length > 0 && (
              <div style={{ marginTop: 12 }}>
                {wallet.checks.map((c) => (
                  <div
                    key={c.id}
                    className="sub-panel row"
                    style={{ justifyContent: "space-between", marginBottom: 6 }}
                  >
                    <span>
                      <code>{c.sayadi_id_16}</code> • {c.bank_name} • {formatIrr(c.amount_irr)}
                    </span>
                    <span
                      className={`badge ${
                        c.status === "CLEARED" ? "ok" : c.status === "BOUNCED" ? "err" : "warn"
                      }`}
                    >
                      {c.status}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      <div className="grid-2">
        <div className="card featured">
          <div className="card-header">
            <h3>
              <RefreshCw size={16} color="var(--lapis)" /> سفارش مجدد ۱-کلیکی
            </h3>
            <div style={{ width: 150 }}>
              <input
                type="number"
                value={reorderQty}
                onChange={(e) => setReorderQty(Number(e.target.value) || 50000)}
                aria-label="تیراژ سفارش مجدد"
              />
            </div>
          </div>
          {tooling.map((t) => (
            <div
              key={t.id}
              className="sub-panel row"
              style={{ justifyContent: "space-between", marginBottom: 10 }}
            >
              <div>
                <code>{t.code}</code> — <b>{t.name}</b>
              </div>
              <button
                type="button"
                className="btn success sm"
                onClick={() => void handleReorder(t.id)}
              >
                <RefreshCw size={13} /> ثبت تکرار ({formatNumberFa(reorderQty)} عدد)
              </button>
            </div>
          ))}
        </div>

        <div className="card">
          <h3>پیش‌فاکتورها و صورت‌حساب شما</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>شماره</th>
                  <th>محصول</th>
                  <th>وزن تحویلی</th>
                  <th>جمع کل (ریال)</th>
                </tr>
              </thead>
              <tbody>
                {proformas.map((p) => (
                  <tr key={p.id}>
                    <td>
                      <code>{p.proforma_number}</code>
                    </td>
                    <td>{p.product_title}</td>
                    <td>{p.finished_net_weight_kg} kg</td>
                    <td>
                      <b>{formatIrr(p.grand_total_irr)}</b>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div className="card" style={{ marginTop: 18 }}>
        <h3>رهگیری زنده ایستگاه‌های تولید، تایید شیت چاپی و گواهی کنترل کیفیت (COA)</h3>
        {orders.map((o) => {
          const tr = trackingMap[o.id];
          const pr = proofMap[o.id];
          const coas = coaMap[o.id] || [];
          const dsps = dispatchMap[o.id] || [];
          return (
            <div key={o.id} className="sub-panel" style={{ marginBottom: 14 }}>
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                <div className="row" style={{ gap: 8 }}>
                  <code>{o.order_number}</code>
                  <b style={{ fontSize: 14 }}>{o.product_title}</b>
                </div>
                <span className="badge info">{o.station_label_fa}</span>
              </div>

              {tr && (
                <div className="timeline">
                  {tr.timeline.map((step) => (
                    <span key={step.code} className={`step-chip ${step.state}`}>
                      {step.label_fa}
                    </span>
                  ))}
                </div>
              )}

              <div className="row" style={{ marginTop: 14 }}>
                <label className="btn outline sm" style={{ cursor: "pointer", margin: 0 }}>
                  <FileUp size={14} /> بارگذاری فایل طراحی
                  <input
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg"
                    style={{ display: "none" }}
                    onChange={(e) => void handleArtworkUpload(o.id, e.target.files?.[0])}
                  />
                </label>

                {pr && pr.proof_approved ? (
                  <span className="badge ok">
                    <CheckCircle2 size={12} /> شیت چاپی تایید و امضا شد ({pr.customer_signer_name})
                  </span>
                ) : pr && pr.proof_sent_at ? (
                  <button
                    type="button"
                    className="btn warn sm"
                    onClick={() => void handleSignProof(o.id)}
                  >
                    امضای دیجیتال تایید شیت چاپی ({pr.proof_notes})
                  </button>
                ) : (
                  <span style={{ color: "var(--muted)", fontSize: 12 }}>
                    شیت تاییدیه هنوز توسط لیتوگرافی ارسال نشده است.
                  </span>
                )}
              </div>

              {coas.length > 0 && (
                <div style={{ marginTop: 14, paddingTop: 12, borderTop: "1px dashed var(--border-strong)" }}>
                  <div className="row" style={{ marginBottom: 6 }}>
                    <Award size={15} color="var(--success)" />
                    <b style={{ fontSize: 12.5 }}>گواهی کنترل کیفیت نهایی (COA) و توزین باسکول</b>
                  </div>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>شماره COA</th>
                          <th>بارکد رول نهایی</th>
                          <th>عرض / جهت</th>
                          <th>وزن خالص</th>
                        </tr>
                      </thead>
                      <tbody>
                        {coas.map((c) => (
                          <tr key={c.slit_roll_barcode}>
                            <td>
                              <code>{c.coa_certificate_no || "-"}</code>
                            </td>
                            <td>
                              <code>{c.slit_roll_barcode}</code>
                            </td>
                            <td>
                              {c.slit_width_mm} mm • جهت #{c.unwind_direction}
                            </td>
                            <td>
                              <b>{c.net_weight_kg} kg</b>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {dsps.length > 0 && (
                <div style={{ marginTop: 10 }}>
                  {dsps.map((d) => (
                    <div key={d.dispatch_number} className="row" style={{ gap: 10, fontSize: 12 }}>
                      <Truck size={15} color="var(--turquoise)" />
                      <span>
                        حواله خروج <code>{d.dispatch_number}</code> — {d.roll_count} رول ({d.total_net_weight_kg} kg خالص)
                      </span>
                      <span className={`badge ${d.status === "DISPATCHED" ? "ok" : "warn"}`}>
                        {d.status === "DISPATCHED" ? "ارسال شد" : d.status}
                      </span>
                      {d.waybill_number && <span>بارنامه: <code>{d.waybill_number}</code></span>}
                    </div>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </main>
  );
}

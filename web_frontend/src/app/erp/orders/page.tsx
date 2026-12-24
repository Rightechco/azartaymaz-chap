"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  ClipboardList,
  Clock,
  Download,
  FileCheck,
  FileSpreadsheet,
  Play,
  Printer,
  Search,
  ShieldCheck,
  UserCheck,
  XCircle,
} from "lucide-react";
import Link from "next/link";
import { ErpShell } from "@/components/ErpShell";
import { apiFetch, formatIrr, formatNumberFa, hasPerm } from "@/lib/api";
import type { JobCard, MachineItem, SalesOrder, UserSummary } from "@/lib/types";

type DashboardTab =
  | "ALL"
  | "REGISTERED"
  | "APPROVED"
  | "REJECTED"
  | "FINAL"
  | "CANCELLED";

function OrdersGatesBoard({ user }: { user: UserSummary }) {
  const [orders, setOrders] = useState<SalesOrder[]>([]);
  const [jobCards, setJobCards] = useState<JobCard[]>([]);
  const [machines, setMachines] = useState<MachineItem[]>([]);
  const [selectedMachineId, setSelectedMachineId] = useState<string>("");
  const [notice, setNotice] = useState<{ text: string; err?: boolean } | null>(null);
  const [activeTab, setActiveTab] = useState<DashboardTab>("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [proformaOrder, setProformaOrder] = useState<SalesOrder | null>(null);

  const loadData = useCallback(async () => {
    try {
      const ordList = await apiFetch<SalesOrder[]>("/api/v1/internal/orders");
      setOrders(ordList);
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در دریافت لیست سفارش‌ها", err: true });
    }
    if (hasPerm(user.permissions, "planning:read")) {
      try {
        const [jcList, mList] = await Promise.all([
          apiFetch<JobCard[]>("/api/v1/internal/orders/job-cards"),
          apiFetch<MachineItem[]>("/api/v1/internal/master-data/machines"),
        ]);
        setJobCards(jcList);
        setMachines(mList);
        if (mList.length > 0 && !selectedMachineId) {
          setSelectedMachineId(mList[0].id);
        }
      } catch {
        // ignored if role lacks permission
      }
    }
  }, [user.permissions, selectedMachineId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  async function approveProduction(orderId: string) {
    setNotice(null);
    try {
      await apiFetch(`/api/v1/internal/orders/${orderId}/approve/production`, {
        method: "POST",
        json: { notes: "تایید مشخصات فنی، سیلندر و قابلیت اجرای چاپ توسط مدیر تولید" },
      });
      setNotice({ text: "سفارش توسط مدیر تولید با موفقیت تایید شد." });
      await loadData();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در تایید مدیر تولید", err: true });
    }
  }

  async function approveCeo(orderId: string) {
    setNotice(null);
    try {
      await apiFetch(`/api/v1/internal/orders/${orderId}/approve/ceo`, {
        method: "POST",
        json: { notes: `تایید مبلغ سفارش توسط ${user.full_name}` },
      });
      setNotice({ text: "مبلغ سفارش توسط مدیرعامل تایید شد و فرم سفارش بدون قیمت به پنل طراحی ارسال گردید." });
      await loadData();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در تایید مدیرعامل", err: true });
    }
  }

  async function rejectOrder(orderId: string) {
    const reason = window.prompt(
      "تغییرات اعلامی مدیرعامل / دلیل رد سفارش را جهت اصلاح توسط سفارش‌گیرنده وارد نمایید:",
      "مبلغ یا شرایط پرداخت نیاز به اصلاح دارد"
    );
    if (reason === null) return;
    setNotice(null);
    try {
      await apiFetch(`/api/v1/internal/orders/${orderId}/reject`, {
        method: "POST",
        json: { notes: reason },
      });
      setNotice({ text: "سفارش رد شد و جهت اصلاح تغییرات اعلامی به پنل سفارش‌گیرنده برگشت داده شد." });
      await loadData();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در رد سفارش", err: true });
    }
  }

  async function issueJobCard(orderId: string) {
    setNotice(null);
    try {
      const jc = await apiFetch<JobCard>(`/api/v1/internal/orders/${orderId}/job-cards`, {
        method: "POST",
        json: { machine_id: selectedMachineId || null },
      });
      setNotice({ text: `برگه کارگاه تولید با شماره ${jc.job_card_number} صادر شد و در صف چاپ قرار گرفت.` });
      await loadData();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در صدور برگه کارگاه", err: true });
    }
  }

  function exportExcelCsv(list: SalesOrder[]) {
    const headers = [
      "شماره سفارش",
      "نام شرکت",
      "نام محصول",
      "تیراژ",
      "نوع فاکتور",
      "تایید مدیر تولید",
      "تایید مدیرعامل",
      "مبلغ کل (ریال)",
    ];
    const rows = list.map((o) => [
      o.order_number,
      o.customer_name || "",
      o.product_title,
      String(o.quantity_labels),
      o.invoice_type === "OFFICIAL" ? "رسمی" : "غیررسمی",
      o.production_approved ? "تایید" : "در انتظار",
      o.ceo_approved ? "تایید" : "در انتظار",
      o.total_price_irr || "0",
    ]);
    const csv = "\uFEFF" + [headers, ...rows].map((r) => r.map((c) => `"${c}"`).join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `azar-taimaz-orders-${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const canApproveProduction = user.role_code === "PRODUCTION_PLANNER" || user.role_code === "CEO_ADMIN";
  const canApproveCeo = user.role_code === "CEO_ADMIN";
  const canExportExcel = user.role_code === "CEO_ADMIN" || user.role_code === "FINANCE_MANAGER" || user.role_code === "ACCOUNTANT_OFFICIAL";

  const categorized = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const searched = q
      ? orders.filter((o) => {
          const form = (o.order_form_details as Record<string, any>) || {};
          return (
            o.order_number.toLowerCase().includes(q) ||
            (o.customer_name || "").toLowerCase().includes(q) ||
            o.product_title.toLowerCase().includes(q) ||
            String(form.customer_item_code || "").toLowerCase().includes(q)
          );
        })
      : orders;

    const isRejected = (o: SalesOrder) =>
      Boolean((o.order_form_details as Record<string, any>)?.is_rejected) || o.station_status === "NEEDS_REVISION";

    return {
      ALL: searched,
      REGISTERED: searched.filter((o) => !isRejected(o) && !o.ceo_approved),
      APPROVED: searched.filter((o) => !isRejected(o) && o.ceo_approved && !o.production_approved),
      REJECTED: searched.filter((o) => isRejected(o)),
      FINAL: searched.filter((o) => !isRejected(o) && o.ceo_approved && (!o.order_form_details || o.production_approved)),
      CANCELLED: searched.filter((o) => isRejected(o)),
    };
  }, [orders, searchQuery]);

  const displayedOrders = categorized[activeTab];

  const pendingDualApproval = orders.filter(
    (o) => o.order_form_details && !(o.order_form_details as any)?.is_rejected && (!o.production_approved || !o.ceo_approved)
  ).length;

  const fullyApprovedCount = orders.filter(
    (o) => !(o.order_form_details as any)?.is_rejected && (!o.order_form_details || (o.production_approved && o.ceo_approved))
  ).length;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      {notice && (
        <div className={`alert-banner ${notice.err ? "err" : "ok"}`} style={{ boxShadow: "var(--shadow-card)" }}>
          {notice.err ? <AlertTriangle size={18} /> : <CheckCircle2 size={18} />}
          <span>{notice.text}</span>
        </div>
      )}

      {/* شاخص‌های آماری */}
      <div className="kpi-grid">
        <div className="kpi-card">
          <div>
            <div className="kpi-label">کل سفارش‌های ثبت‌شده</div>
            <div className="kpi-value">{formatNumberFa(orders.length)}</div>
          </div>
          <div className="kpi-icon">
            <ClipboardList size={22} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">در انتظار تعیین تکلیف مدیران</div>
            <div className="kpi-value" style={{ color: "#d97706" }}>
              {formatNumberFa(pendingDualApproval)}
            </div>
          </div>
          <div className="kpi-icon warn">
            <Clock size={22} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">تاییدشده و نهایی (آماده تولید)</div>
            <div className="kpi-value" style={{ color: "var(--success)" }}>
              {formatNumberFa(fullyApprovedCount)}
            </div>
          </div>
          <div className="kpi-icon success">
            <CheckCircle2 size={22} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">برگه‌های کارگاه صادرشده</div>
            <div className="kpi-value">{formatNumberFa(jobCards.length)}</div>
          </div>
          <div className="kpi-icon turquoise">
            <Play size={22} />
          </div>
        </div>
      </div>

      {/* ۶ بخش داشبورد فروش + جستجو + خروجی Excel / PDF */}
      <div className="card" style={{ padding: 16 }}>
        <div className="tab-strip" style={{ marginBottom: 14 }}>
          {[
            { id: "ALL" as DashboardTab, label: `همه سفارش‌ها (${formatNumberFa(categorized.ALL.length)})` },
            { id: "REGISTERED" as DashboardTab, label: `کارتابل مدیرعامل — تایید مبلغ (${formatNumberFa(categorized.REGISTERED.length)})` },
            { id: "APPROVED" as DashboardTab, label: `تایید شده — در پنل طراحی (${formatNumberFa(categorized.APPROVED.length)})` },
            { id: "FINAL" as DashboardTab, label: `سفارش نهایی (${formatNumberFa(categorized.FINAL.length)})` },
            { id: "REJECTED" as DashboardTab, label: `برگشتی به سفارش‌گیرنده / نیازمند اصلاح (${formatNumberFa(categorized.REJECTED.length)})` },
            { id: "CANCELLED" as DashboardTab, label: `بایگانی رد شده‌ها (${formatNumberFa(categorized.CANCELLED.length)})` },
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

        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: 12,
          }}
        >
          <div style={{ flex: "1 1 280px", position: "relative" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Search size={16} color="var(--muted)" />
              <input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="جستجو بر اساس نام شرکت، برند، نام محصول یا کد سفارش..."
              />
            </div>
          </div>

          <div className="row" style={{ gap: 10 }}>
            {machines.length > 0 && (
              <select
                value={selectedMachineId}
                onChange={(e) => setSelectedMachineId(e.target.value)}
                style={{ width: "auto", minWidth: 200 }}
              >
                {machines.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                  </option>
                ))}
              </select>
            )}

            {canExportExcel && (
              <button
                type="button"
                className="btn outline sm"
                onClick={() => exportExcelCsv(displayedOrders)}
              >
                <FileSpreadsheet size={15} /> خروجی اکسل (Excel)
              </button>
            )}

            <Link
              href="/erp/pricing"
              className="btn"
              style={{
                background: "linear-gradient(135deg, #1d4ed8 0%, #0d9488 100%)",
                color: "#fff",
                fontWeight: 800,
                textDecoration: "none",
              }}
            >
              <FileCheck size={16} /> ثبت سفارش جدید
            </Link>
          </div>
        </div>
      </div>

      {/* لیست کارت‌های سفارش */}
      <div className="grid-2">
        {displayedOrders.map((o) => {
          const hasJc = jobCards.some((j) => j.order_id === o.id);
          const isManualForm = Boolean(o.order_form_details);
          const form = (o.order_form_details as Record<string, any>) || {};
          const isRejected = Boolean(form.is_rejected) || o.station_status === "NEEDS_REVISION";
          const isProdOk = Boolean(o.production_approved);
          const isCeoOk = Boolean(o.ceo_approved);
          const isDualReady = !isRejected && (!isManualForm || (isProdOk && isCeoOk));

          return (
            <div
              key={o.id}
              className="card"
              style={{
                display: "flex",
                flexDirection: "column",
                gap: 12,
                borderTop: isRejected
                  ? "3px solid var(--danger)"
                  : isDualReady
                  ? "3px solid var(--success)"
                  : "3px solid #d97706",
              }}
            >
              <div className="card-header" style={{ marginBottom: 4 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                  <code style={{ fontSize: 13, fontWeight: 800 }}>{o.order_number}</code>
                  {form.custom_order_code && (
                    <span className="badge info">کد مشتری: {form.custom_order_code}</span>
                  )}
                  {form.customer_item_code && (
                    <span className="badge neutral">کد کالا مشتری: {form.customer_item_code}</span>
                  )}
                  <strong style={{ fontSize: 15, color: "var(--ink)" }}>{o.product_title}</strong>
                </div>
                <span className={`badge ${isRejected ? "err" : isDualReady ? "ok" : "warn"}`}>
                  {isRejected ? "تاییدنشده / لغو شده" : o.station_label_fa}
                </span>
              </div>

              <div
                style={{
                  color: "var(--ink-2)",
                  fontSize: 12.5,
                  display: "flex",
                  flexWrap: "wrap",
                  justifyContent: "space-between",
                  gap: 10,
                  background: "#f8fafc",
                  padding: "10px 14px",
                  borderRadius: 10,
                  border: "1px solid #e2e8f0",
                }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  <Building2 size={14} color="var(--muted)" />
                  <span>خریدار: <b>{o.customer_name || "محرمانه"}</b></span>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <span className="num">
                    تیراژ: <b>{formatNumberFa(o.quantity_labels)}</b>
                  </span>
                  {o.invoice_type && (
                    <span className={`badge ${o.invoice_type === "OFFICIAL" ? "info" : "warn"}`}>
                      {o.invoice_type === "OFFICIAL" ? "رسمی (+۱۰٪)" : "غیر رسمی (۰٪)"}
                    </span>
                  )}
                </div>
              </div>

              {isManualForm && (
                <div
                  style={{
                    fontSize: 12,
                    color: "var(--ink)",
                    background: "#f1f5f9",
                    border: "1px solid #cbd5e1",
                    padding: 12,
                    borderRadius: 12,
                    display: "grid",
                    gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
                    gap: 8,
                  }}
                >
                  <div>نوع محصول: <b>{form.product_category || "رول چاپدار"}</b></div>
                  <div>متریال: <b>{form.material_type || "کاغذ گلاسه"}</b></div>
                  <div>دستگاه: <b>{form.assigned_machine || "فلکسو"}</b></div>
                  <div>سیلندر: <b>{form.selected_cylinder || "-"}</b></div>
                  {o.total_price_irr && (
                    <div style={{ gridColumn: "1 / -1", borderTop: "1px dashed #cbd5e1", paddingTop: 6 }}>
                      مبلغ کل فاکتور:{" "}
                      <b className="num" style={{ color: "var(--success)", fontSize: 14.5 }}>
                        {formatIrr(o.total_price_irr)} ریال
                      </b>
                    </div>
                  )}
                </div>
              )}

              {isRejected && form.rejected_reason && (
                <div className="alert-banner err" style={{ marginBottom: 0, padding: "8px 12px" }}>
                  <XCircle size={15} />
                  <span>دلیل لغو/عدم تایید: {form.rejected_reason}</span>
                </div>
              )}

              {/* نشان‌های تایید دوگانه */}
              <div style={{ display: "flex", flexWrap: "wrap", gap: 8, borderTop: "1px solid var(--border)", paddingTop: 10 }}>
                <span className={`badge ${isProdOk ? "ok" : "warn"}`}>
                  <UserCheck size={13} />
                  مدیر تولید: {isProdOk ? "تایید شد" : "در انتظار"}
                </span>
                <span className={`badge ${isCeoOk ? "ok" : "warn"}`}>
                  <ShieldCheck size={13} />
                  مدیرعامل: {isCeoOk ? "تایید نهایی شد" : "در انتظار"}
                </span>
                {o.ceo_approval_notes && isCeoOk && (
                  <span style={{ fontSize: 11, color: "var(--muted)" }}>({o.ceo_approval_notes})</span>
                )}
              </div>

              {/* دکمه‌های اقدام */}
              <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginTop: "auto", paddingTop: 8 }}>
                {!isCeoOk && canApproveCeo && (
                  <button type="button" className="btn sm success" onClick={() => void approveCeo(o.id)}>
                    <ShieldCheck size={14} /> تایید نهایی مدیرعامل
                  </button>
                )}

                {!isProdOk && canApproveProduction && (
                  <button type="button" className="btn sm" onClick={() => void approveProduction(o.id)}>
                    <UserCheck size={14} /> تایید مدیر تولید
                  </button>
                )}

                {!isRejected && (canApproveCeo || canApproveProduction) && (
                  <button type="button" className="btn sm danger" onClick={() => void rejectOrder(o.id)}>
                    <XCircle size={14} /> رد و ارجاع به سفارش‌گیرنده
                  </button>
                )}

                {isRejected && isManualForm && (
                  <Link
                    href={`/erp/pricing?editOrderId=${o.id}`}
                    className="btn sm"
                    style={{
                      background: "linear-gradient(135deg, #d97706 0%, #b45309 100%)",
                      color: "#fff",
                      fontWeight: 700,
                      textDecoration: "none",
                    }}
                  >
                    <FileCheck size={14} /> اصلاح و ارسال مجدد به مدیرعامل
                  </Link>
                )}

                {/* خروجی پیش‌فاکتور PDF برای ارسال به مشتری */}
                <button
                  type="button"
                  className="btn sm outline"
                  onClick={() => setProformaOrder(o)}
                >
                  <Printer size={14} /> پیش‌فاکتور PDF
                </button>

                {!hasJc && isDualReady && (
                  <button type="button" className="btn success sm" onClick={() => void issueJobCard(o.id)}>
                    <Play size={14} /> صدور برگه کارگاه
                  </button>
                )}

                {hasJc && (
                  <span className="badge turquoise">
                    <Play size={12} /> برگه کارگاه صادر شد
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* مودال پیش‌فاکتور چاپی / PDF (مطابق صفحه ۳ دستنویس) */}
      {proformaOrder && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(15, 23, 42, 0.55)",
            backdropFilter: "blur(4px)",
            zIndex: 100,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: 16,
          }}
        >
          <div
            className="card"
            style={{
              maxWidth: 820,
              width: "100%",
              maxHeight: "90vh",
              overflowY: "auto",
              background: "#ffffff",
              padding: 28,
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", borderBottom: "2px solid var(--ink)", paddingBottom: 14, marginBottom: 18 }}>
              <div>
                <h2 style={{ margin: 0, fontSize: 20, fontWeight: 900 }}>پیش فاکتور فروش — آذر تایماز</h2>
                <div style={{ fontSize: 12, color: "var(--muted)" }}>تولید تخصصی لیبل رول</div>
              </div>
              <div style={{ textAlign: "left" }}>
                <div>کد سفارش: <code>{proformaOrder.order_number}</code></div>
                <div style={{ fontSize: 12 }}>
                  نوع فاکتور: <b>{proformaOrder.invoice_type === "OFFICIAL" ? "رسمی (+۱۰٪ مالیات)" : "غیر رسمی"}</b>
                </div>
              </div>
            </div>

            <div style={{ marginBottom: 14, fontSize: 13 }}>
              <span>نام شرکت خریدار: <b>{proformaOrder.customer_name || "مشتری گرامی"}</b></span>
            </div>

            <div className="table-wrap" style={{ marginBottom: 18 }}>
              <table>
                <thead>
                  <tr>
                    <th>ردیف</th>
                    <th>کد کالا مشتری</th>
                    <th>نام محصول</th>
                    <th>تیراژ</th>
                    <th>ابعاد</th>
                    <th>سلفون</th>
                    <th>فویل</th>
                    <th>یووی</th>
                    <th>مبلغ کل (ریال)</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>۱</td>
                    <td>{(proformaOrder.order_form_details as any)?.customer_item_code || proformaOrder.order_number}</td>
                    <td>{proformaOrder.product_title}</td>
                    <td>{formatNumberFa(proformaOrder.quantity_labels)}</td>
                    <td>
                      {(proformaOrder.order_form_details as any)?.cylinder_length_mm || "-"}×
                      {(proformaOrder.order_form_details as any)?.paper_width_mm || "-"}
                    </td>
                    <td>{(proformaOrder.order_form_details as any)?.lamination_type || "ندارد"}</td>
                    <td>{(proformaOrder.order_form_details as any)?.foil_type || "ندارد"}</td>
                    <td>{(proformaOrder.order_form_details as any)?.uv_type || "ندارد"}</td>
                    <td><b>{formatIrr(proformaOrder.total_price_irr || "0")}</b></td>
                  </tr>
                </tbody>
              </table>
            </div>

            <div className="sub-panel" style={{ marginBottom: 18, fontSize: 12 }}>
              <div style={{ fontWeight: 800, marginBottom: 6 }}>بندهای توضیحات پیش‌فاکتور:</div>
              <div>۱. اعتبار این پیش‌فاکتور به مدت ۷ روز کاری از تاریخ صدور می‌باشد.</div>
              <div>۲. شروع طراحی و ساخت کلیشه منوط به تایید نهایی و واریز پیش‌پرداخت طبق شرایط توافق‌شده است.</div>
              <div>۳. زمان تحویل کالا: {proformaOrder.delivery_time_text || "۷ روز کاری"} پس از تایید شیت چاپی.</div>
              <div>۴. شرایط پرداخت: {proformaOrder.payment_terms_text || "توافقی"}.</div>
            </div>

            <div className="row" style={{ justifyContent: "flex-end", gap: 10 }}>
              <button type="button" className="btn outline" onClick={() => setProformaOrder(null)}>
                بستن
              </button>
              <button type="button" className="btn" onClick={() => window.print()}>
                <Download size={16} /> چاپ / ذخیره PDF جهت ارسال به مشتری
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function ErpHomePage() {
  return (
    <ErpShell
      title="داشبورد فروش، کارتابل مدیرعامل و تایید نهایی"
      subtitle="جستجو، تعیین تکلیف سفارش‌ها (تایید نهایی / لغو)، صدور پیش‌فاکتور PDF و ارسال به خط تولید"
    >
      {(user) => <OrdersGatesBoard user={user} />}
    </ErpShell>
  );
}

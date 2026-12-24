"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  Calculator,
  CheckCircle2,
  ClipboardList,
  Clock,
  Cpu,
  FileCheck,
  Landmark,
  Layers,
  PackageCheck,
  Printer,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";
import Link from "next/link";
import { ErpShell } from "@/components/ErpShell";
import { apiFetch, formatIrr, formatNumberFa, hasPerm } from "@/lib/api";
import type {
  InventoryRollItem,
  MachineItem,
  SalesOrder,
  SayadiCheckItem,
  UserSummary,
} from "@/lib/types";

function ManagementDashboardView({ user }: { user: UserSummary }) {
  const [orders, setOrders] = useState<SalesOrder[]>([]);
  const [machines, setMachines] = useState<MachineItem[]>([]);
  const [rolls, setRolls] = useState<InventoryRollItem[]>([]);
  const [checks, setChecks] = useState<SayadiCheckItem[]>([]);

  const loadDashboard = useCallback(async () => {
    try {
      const ordList = await apiFetch<SalesOrder[]>("/api/v1/internal/orders");
      setOrders(ordList);
    } catch {
      // ignore if restricted
    }
    if (hasPerm(user.permissions, "master_data:read")) {
      apiFetch<MachineItem[]>("/api/v1/internal/master-data/machines")
        .then(setMachines)
        .catch(() => undefined);
    }
    if (hasPerm(user.permissions, "planning:read") || hasPerm(user.permissions, "warehouse:roll_in")) {
      apiFetch<InventoryRollItem[]>("/api/v1/internal/warehouse/rolls")
        .then(setRolls)
        .catch(() => undefined);
    }
    if (hasPerm(user.permissions, "finance:tax_book:read") || hasPerm(user.permissions, "finance:management_book:read")) {
      apiFetch<SayadiCheckItem[]>("/api/v1/internal/finance/checks")
        .then(setChecks)
        .catch(() => undefined);
    }
  }, [user.permissions]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const activeOrders = orders.filter((o) => !(o.order_form_details as any)?.is_rejected);
  const pendingApproval = activeOrders.filter((o) => !o.ceo_approved || !o.production_approved);
  const readyForProd = activeOrders.filter((o) => o.ceo_approved && o.production_approved);
  const totalRollMeters = rolls.reduce((acc, r) => acc + Number(r.remaining_length_m || 0), 0);
  const pendingChecks = checks.filter((c) => c.status === "PENDING" || c.status === "IN_COLLECTION");
  const totalCheckAmount = pendingChecks.reduce((acc, c) => acc + Number(c.amount_irr || 0), 0);
  const pressMachines = machines.filter((m) => Array.isArray((m as any).cylinder_specs) && (m as any).cylinder_specs.length > 0);

  const quickLinks = [
    {
      href: "/erp/pricing",
      title: "ثبت سفارش جدید",
      desc: "فرم سفارش دستی، انتخاب هوشمند دستگاه و پیش‌نمایش چاپ",
      icon: Calculator,
      color: "#1d4ed8",
      bg: "#eff6ff",
    },
    {
      href: "/erp/orders",
      title: "سفارشات و وضعیت‌ها",
      desc: "کارتابل مدیرعامل، تایید نهایی، پیش‌فاکتور PDF و خروجی اکسل",
      icon: ClipboardList,
      color: "#059669",
      bg: "#ecfdf5",
    },
    {
      href: "/erp/machines",
      title: "دستگاه‌ها و سیلندرها",
      desc: "نیل‌پتر FA4، ZBS 10 یونیت، تس‌فلکس 6 یونیت و جدول دنده‌ها",
      icon: Printer,
      color: "#0d9488",
      bg: "#f0fdfa",
    },
    {
      href: "/erp/prepress",
      title: "فایل‌های طراحی و وضعیت",
      desc: "مسئول طراحی هر فایل، تایمر KPI و کنترل لیتوگرافی",
      icon: Layers,
      color: "#7c3aed",
      bg: "#f5f3ff",
    },
    {
      href: "/erp/warehouse",
      title: "انبار کاغذ و رول",
      desc: "موجودی رول‌های مادر و نیمه‌مصرف، عرض و متراژ کل",
      icon: PackageCheck,
      color: "#d97706",
      bg: "#fffbeb",
    },
    {
      href: "/erp/finance",
      title: "مالی، حسابداری و چک‌ها",
      desc: "گزارش بدهکاران/بستانکاران، چک‌های صیادی، خرید و فروش",
      icon: Landmark,
      color: "#0284c7",
      bg: "#f0f9ff",
    },
    {
      href: "/erp/crm",
      title: "مشتریان و تماس‌ها (CRM)",
      desc: "گروه‌بندی مشتریان، کدبندی خاص، تماس ویپ و سوابق سفارش",
      icon: Users,
      color: "#db2777",
      bg: "#fdf2f8",
    },
    {
      href: "/erp/ai",
      title: "دستیار هوشمند",
      desc: "تحلیل خطاها، پیشنهاد خرید مواد و هشدارهای مدیریتی",
      icon: Sparkles,
      color: "#4f46e5",
      bg: "#eef2ff",
    },
  ];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      {/* بنر خوش‌آمدگویی مدیریتی */}
      <div
        className="card featured"
        style={{
          background: "linear-gradient(135deg, #ffffff 0%, #eff6ff 55%, #f0fdfa 100%)",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 16,
        }}
      >
        <div>
          <div style={{ fontSize: 18, fontWeight: 900, color: "var(--ink)" }}>
            سلام، {user.full_name} 👋
          </div>
          <div style={{ fontSize: 13, color: "var(--ink-2)", marginTop: 4 }}>
            خلاصه وضعیت زنده فروش، طراحی، تولید، انبار کاغذ و مالی کارخانه آذر تایماز
          </div>
        </div>
        <div className="row" style={{ gap: 10 }}>
          <Link href="/erp/pricing" className="btn" style={{ textDecoration: "none" }}>
            <FileCheck size={16} /> ثبت سفارش جدید
          </Link>
          <Link href="/erp/orders" className="btn outline" style={{ textDecoration: "none" }}>
            کارتابل تایید مدیران ({formatNumberFa(pendingApproval.length)})
          </Link>
        </div>
      </div>

      {/* ۴ کارت شاخص کلیدی */}
      <div className="kpi-grid">
        <div className="kpi-card">
          <div>
            <div className="kpi-label">کل سفارش‌های فعال</div>
            <div className="kpi-value">{formatNumberFa(activeOrders.length)}</div>
          </div>
          <div className="kpi-icon">
            <ClipboardList size={22} />
          </div>
        </div>

        <div className="kpi-card">
          <div>
            <div className="kpi-label">در انتظار تایید مدیران</div>
            <div className="kpi-value" style={{ color: "#d97706" }}>
              {formatNumberFa(pendingApproval.length)}
            </div>
          </div>
          <div className="kpi-icon warn">
            <Clock size={22} />
          </div>
        </div>

        <div className="kpi-card">
          <div>
            <div className="kpi-label">موجودی انبار کاغذ</div>
            <div className="kpi-value" style={{ color: "var(--turquoise)" }}>
              {formatNumberFa(Math.round(totalRollMeters))} <span style={{ fontSize: 13 }}>متر</span>
            </div>
          </div>
          <div className="kpi-icon turquoise">
            <PackageCheck size={22} />
          </div>
        </div>

        <div className="kpi-card">
          <div>
            <div className="kpi-label">چک‌های در جریان ({formatNumberFa(pendingChecks.length)} فقره)</div>
            <div className="kpi-value" style={{ fontSize: 16, color: "var(--lapis)" }}>
              {formatIrr(totalCheckAmount)} <span style={{ fontSize: 11 }}>ریال</span>
            </div>
          </div>
          <div className="kpi-icon success">
            <Landmark size={22} />
          </div>
        </div>
      </div>

      {/* دسترسی سریع به بخش‌های اصلی */}
      <div>
        <h3 style={{ fontSize: 15, fontWeight: 800, marginBottom: 12, color: "var(--ink)" }}>
          دسترسی سریع به بخش‌های سامانه
        </h3>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))",
            gap: 14,
          }}
        >
          {quickLinks.map((item) => {
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className="card"
                style={{
                  textDecoration: "none",
                  display: "flex",
                  flexDirection: "column",
                  gap: 10,
                  padding: 18,
                }}
              >
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                  <div
                    style={{
                      width: 40,
                      height: 40,
                      borderRadius: 12,
                      background: item.bg,
                      color: item.color,
                      display: "grid",
                      placeItems: "center",
                    }}
                  >
                    <Icon size={20} />
                  </div>
                  <ArrowLeft size={16} color="var(--muted)" />
                </div>
                <div>
                  <div style={{ fontWeight: 800, fontSize: 14, color: "var(--ink)" }}>{item.title}</div>
                  <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 3 }}>{item.desc}</div>
                </div>
              </Link>
            );
          })}
        </div>
      </div>

      {/* وضعیت دستگاه‌های چاپ و سفارش‌های در انتظار */}
      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <h3>
              <Cpu size={17} color="var(--turquoise)" /> وضعیت ۳ دستگاه چاپ کارخانه
            </h3>
            <Link href="/erp/machines" className="btn outline sm" style={{ textDecoration: "none" }}>
              مشاهده سیلندرها
            </Link>
          </div>
          <div style={{ display: "grid", gap: 10 }}>
            {pressMachines.length === 0 ? (
              <div className="sub-panel" style={{ color: "var(--muted)" }}>
                در حال بارگذاری اطلاعات دستگاه‌ها...
              </div>
            ) : (
              pressMachines.map((m: any) => (
                <div key={m.id} className="sub-panel" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
                  <div>
                    <div style={{ fontWeight: 800, fontSize: 13.5 }}>{m.name}</div>
                    <div style={{ fontSize: 11.5, color: "var(--muted)" }}>
                      حداکثر عرض کاغذ: {m.max_web_width_mm}mm • {m.color_stations} یونیت رنگ
                    </div>
                  </div>
                  <span className="badge ok">
                    {formatNumberFa((m.cylinder_specs || []).length)} سایز سیلندر آماده
                  </span>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h3>
              <ShieldCheck size={17} color="var(--lapis)" /> آخرین سفارش‌های در انتظار تایید
            </h3>
            <Link href="/erp/orders" className="btn outline sm" style={{ textDecoration: "none" }}>
              مشاهده همه
            </Link>
          </div>
          <div style={{ display: "grid", gap: 10 }}>
            {pendingApproval.length === 0 ? (
              <div className="sub-panel" style={{ color: "var(--success)", display: "flex", alignItems: "center", gap: 8 }}>
                <CheckCircle2 size={16} /> همه سفارش‌های ثبت‌شده تعیین تکلیف شده‌اند.
              </div>
            ) : (
              pendingApproval.slice(0, 4).map((o) => (
                <div key={o.id} className="sub-panel" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
                  <div>
                    <div style={{ fontWeight: 700, fontSize: 13 }}>
                      <code>{o.order_number}</code> {o.product_title}
                    </div>
                    <div style={{ fontSize: 11.5, color: "var(--muted)" }}>
                      خریدار: {o.customer_name || "ثبت‌شده"} • تیراژ: {formatNumberFa(o.quantity_labels)}
                    </div>
                  </div>
                  <span className="badge warn">
                    <AlertTriangle size={12} />
                    {!o.ceo_approved ? "در انتظار تایید مدیرعامل" : "در انتظار تایید مدیر تولید"}
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export default function ErpDashboardPage() {
  return (
    <ErpShell
      title="داشبورد مدیریتی آذر تایماز"
      subtitle="نمای یکپارچه و ساده از وضعیت سفارش‌ها، دستگاه‌ها، انبار کاغذ و امور مالی کارخانه"
    >
      {(user) => <ManagementDashboardView user={user} />}
    </ErpShell>
  );
}

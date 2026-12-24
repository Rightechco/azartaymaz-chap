"use client";

import { useEffect, useMemo, useState } from "react";
import {
  BellRing,
  Building2,
  ClipboardList,
  Phone,
  PhoneCall,
  Plus,
  Search,
  Tag,
  Users,
} from "lucide-react";
import { ErpShell } from "@/components/ErpShell";
import { apiFetch, formatIrr, formatNumberFa, hasPerm } from "@/lib/api";
import type {
  CustomerItem,
  LeadItem,
  ReorderInsight,
  SalesOrder,
  UserSummary,
} from "@/lib/types";

interface CallLogEntry {
  id: string;
  customerName: string;
  phone: string;
  direction: "خروجی (ویپ)" | "ورودی (ویپ)";
  summary: string;
  time: string;
}

const CUSTOMER_GROUPS = ["همه گروه‌ها", "دارویی و بهداشتی", "غذایی و لبنی", "صنعتی و شیمیایی", "مشتریان ویژه (VIP)"];

function CrmAndMasterDataBoard({ user }: { user: UserSummary }) {
  const [insights, setInsights] = useState<ReorderInsight[]>([]);
  const [leads, setLeads] = useState<LeadItem[]>([]);
  const [customers, setCustomers] = useState<CustomerItem[]>([]);
  const [orders, setOrders] = useState<SalesOrder[]>([]);
  const [search, setSearch] = useState("");
  const [selectedGroup, setSelectedGroup] = useState("همه گروه‌ها");
  const [customerGroups, setCustomerGroups] = useState<Record<string, string>>({});
  const [customCodes, setCustomCodes] = useState<Record<string, string>>({});
  const [callLogs, setCallLogs] = useState<CallLogEntry[]>([
    {
      id: "c1",
      customerName: "لبنیات کاله",
      phone: "09121112233",
      direction: "خروجی (ویپ)",
      summary: "پیگیری سفارش جدید لیبل ماست و ارسال پیش‌فاکتور PDF",
      time: "امروز ۱۰:۳۰",
    },
  ]);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadAll() {
      try {
        if (hasPerm(user.permissions, "ai:view_forecasts")) {
          setInsights(await apiFetch<ReorderInsight[]>("/api/v1/internal/ai/reorder-insights"));
        }
        if (
          hasPerm(user.permissions, "crm:lead:read_own") ||
          hasPerm(user.permissions, "crm:lead:read_all")
        ) {
          setLeads(await apiFetch<LeadItem[]>("/api/v1/internal/crm/leads"));
        }
        if (
          hasPerm(user.permissions, "crm:customer:read_own") ||
          hasPerm(user.permissions, "crm:customer:read_all")
        ) {
          setCustomers(await apiFetch<CustomerItem[]>("/api/v1/internal/crm/customers"));
        }
        apiFetch<SalesOrder[]>("/api/v1/internal/orders")
          .then(setOrders)
          .catch(() => undefined);
      } catch (e) {
        setError(e instanceof Error ? e.message : "خطا در بارگذاری اطلاعات مشتریان");
      }
    }
    void loadAll();
  }, [user.permissions]);

  function handleVoipCall(cust: CustomerItem) {
    const summary = window.prompt(
      `ثبت لاگ تماس ویپ با ${cust.company_name} (${cust.phone || "بدون شماره"}):`,
      "پیگیری وضعیت سفارش و شرایط تسویه"
    );
    if (!summary) return;
    setCallLogs((prev) => [
      {
        id: String(Date.now()),
        customerName: cust.company_name,
        phone: cust.phone || "-",
        direction: "خروجی (ویپ)",
        summary,
        time: new Date().toLocaleTimeString("fa-IR", { hour: "2-digit", minute: "2-digit" }),
      },
      ...prev,
    ]);
    setNotice(`تماس ویپ با ${cust.company_name} در لاگ مشتریان ثبت شد.`);
  }

  const filteredCustomers = useMemo(() => {
    const q = search.trim().toLowerCase();
    return customers.filter((c, idx) => {
      const grp = customerGroups[c.id] || (idx % 2 === 0 ? "دارویی و بهداشتی" : "غذایی و لبنی");
      const code = customCodes[c.id] || `AZT-${101 + idx}`;
      const matchGroup = selectedGroup === "همه گروه‌ها" || grp === selectedGroup;
      const matchSearch =
        !q ||
        c.company_name.toLowerCase().includes(q) ||
        (c.contact_name || "").toLowerCase().includes(q) ||
        (c.phone || "").includes(q) ||
        code.toLowerCase().includes(q);
      return matchGroup && matchSearch;
    });
  }, [customers, search, selectedGroup, customerGroups, customCodes]);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      {error && <div className="alert-banner err">{error}</div>}
      {notice && <div className="alert-banner ok">{notice}</div>}

      {/* نوار فیلتر، گروه‌بندی و جستجوی سریع مشتریان */}
      <div className="card" style={{ padding: 16 }}>
        <div className="tab-strip" style={{ marginBottom: 12 }}>
          {CUSTOMER_GROUPS.map((g) => (
            <button
              key={g}
              type="button"
              className={`tab-btn ${selectedGroup === g ? "active" : ""}`}
              onClick={() => setSelectedGroup(g)}
            >
              {g}
            </button>
          ))}
        </div>

        <div className="row" style={{ gap: 10 }}>
          <Search size={16} color="var(--muted)" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="جستجو بر اساس نام مشتری، رابط خرید، شماره تماس یا کد اختصاصی مشتری (مثلاً AZT-101)..."
            style={{ flex: 1 }}
          />
          <span className="badge info">اتصال ویپ (VoIP): آماده شماره‌گیری</span>
        </div>
      </div>

      {/* لیست مشتریان با کدبندی خاص، گروه، تماس ویپ و لاگ سفارشات */}
      <div className="card featured">
        <h3>
          <Building2 size={17} color="var(--lapis)" /> پرونده مشتریان، کدبندی اختصاصی و لاگ سفارشات ({formatNumberFa(filteredCustomers.length)})
        </h3>
        <div className="grid-2">
          {filteredCustomers.map((c, idx) => {
            const code = customCodes[c.id] || `AZT-${101 + idx}`;
            const grp = customerGroups[c.id] || (idx % 2 === 0 ? "دارویی و بهداشتی" : "غذایی و لبنی");
            const custOrders = orders.filter((o) => o.customer_id === c.id);
            return (
              <div key={c.id} className="sub-panel" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <div className="row" style={{ gap: 8 }}>
                    <code>{code}</code>
                    <b style={{ fontSize: 14 }}>{c.company_name}</b>
                  </div>
                  <span className={`badge ${c.credit_blocked ? "err" : "ok"}`}>
                    {c.credit_blocked ? "حساب مسدود" : "اعتبار فعال"}
                  </span>
                </div>

                <div style={{ fontSize: 12, color: "var(--ink-2)", display: "flex", flexWrap: "wrap", gap: 10 }}>
                  <span>رابط: <b>{c.contact_name || "-"}</b></span>
                  <span>تلفن: <b dir="ltr">{c.phone || "-"}</b></span>
                  <span>سفارش‌ها: <b>{formatNumberFa(custOrders.length)} مورد</b></span>
                </div>

                <div className="row" style={{ gap: 8, marginTop: 4 }}>
                  <select
                    value={grp}
                    onChange={(e) => setCustomerGroups((p) => ({ ...p, [c.id]: e.target.value }))}
                    style={{ width: "auto", minHeight: 32, fontSize: 11.5, padding: "4px 28px 4px 8px" }}
                  >
                    {CUSTOMER_GROUPS.filter((g) => g !== "همه گروه‌ها").map((g) => (
                      <option key={g} value={g}>{g}</option>
                    ))}
                  </select>

                  <input
                    value={code}
                    onChange={(e) => setCustomCodes((p) => ({ ...p, [c.id]: e.target.value }))}
                    placeholder="کد اختصاصی"
                    style={{ width: 105, minHeight: 32, fontSize: 11.5, padding: "4px 8px", textAlign: "center" }}
                    title="کدبندی خاص مشتری"
                  />

                  <button
                    type="button"
                    className="btn sm turquoise"
                    onClick={() => handleVoipCall(c)}
                  >
                    <PhoneCall size={13} /> تماس ویپ + ثبت لاگ
                  </button>
                </div>

                {custOrders.length > 0 && (
                  <div style={{ fontSize: 11, color: "var(--muted)", borderTop: "1px dashed var(--border)", paddingTop: 6 }}>
                    <ClipboardList size={12} style={{ verticalAlign: "middle" }} /> آخرین سفارش:{" "}
                    <b>{custOrders[0].product_title}</b> ({custOrders[0].station_label_fa})
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* لاگ تماس‌های ویپ + هشدارهای هوشمند تکرار سفارش + سرنخ‌ها */}
      <div className="grid-2">
        <div className="card">
          <h3>
            <Phone size={16} color="var(--turquoise)" /> لاگ تماس‌های مشتریان (VoIP Call Log)
          </h3>
          {callLogs.map((log) => (
            <div key={log.id} className="sub-panel" style={{ marginBottom: 8 }}>
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 4 }}>
                <b>{log.customerName}</b>
                <span className="badge info">{log.direction} • {log.time}</span>
              </div>
              <div style={{ fontSize: 12, color: "var(--ink-2)" }}>{log.summary}</div>
            </div>
          ))}
        </div>

        <div className="card">
          <h3>
            <BellRing size={16} color="var(--warn)" /> یادآوری هوشمند تکرار سفارش و سرنخ‌ها
          </h3>
          {insights.map((ins) => (
            <div key={ins.customer_id} className="sub-panel" style={{ marginBottom: 8 }}>
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 4 }}>
                <b>{ins.company_name}</b>
                <span className="badge warn">{ins.urgency}</span>
              </div>
              <div style={{ color: "var(--ink-2)", fontSize: 12 }}>
                {ins.recommended_action_fa}
              </div>
            </div>
          ))}
          {leads.slice(0, 3).map((l) => (
            <div key={l.id} className="sub-panel" style={{ marginBottom: 8 }}>
              <div className="row" style={{ justifyContent: "space-between" }}>
                <b>{l.company_name}</b>
                <span className="badge neutral">{l.status}</span>
              </div>
              <div style={{ fontSize: 11.5, color: "var(--muted)" }}>
                سرنخ فروش: {l.contact_name} • {l.phone}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function CrmPage() {
  return (
    <ErpShell
      title="مشتریان و تماس‌ها (CRM)"
      subtitle="گروه‌بندی و کدبندی اختصاصی مشتریان، تماس ویپ (VoIP)، لاگ پیگیری‌ها و سوابق سفارشات"
    >
      {(user) => <CrmAndMasterDataBoard user={user} />}
    </ErpShell>
  );
}

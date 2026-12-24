"use client";

import { useCallback, useEffect, useState } from "react";
import { BarChart3, Calculator, Coins, Layers, RefreshCw, TrendingUp } from "lucide-react";
import { ErpShell } from "@/components/ErpShell";
import { apiFetch, formatIrr, formatNumberFa, hasPerm } from "@/lib/api";
import type { DualLedgerSummary, JobCostingItem, ScheduledJobItem } from "@/lib/types";

function JobCostingAndPnlBoard() {
  const [summary, setSummary] = useState<DualLedgerSummary | null>(null);
  const [costings, setCostings] = useState<JobCostingItem[]>([]);
  const [jobs, setJobs] = useState<ScheduledJobItem[]>([]);
  const [selectedJcId, setSelectedJcId] = useState("");
  const [notice, setNotice] = useState<{ text: string; err?: boolean } | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [sumRes, costList, jcList] = await Promise.all([
        apiFetch<DualLedgerSummary>("/api/v1/internal/finance/ledger/summary"),
        apiFetch<JobCostingItem[]>("/api/v1/internal/finance/job-costing"),
        apiFetch<ScheduledJobItem[]>("/api/v1/internal/mes/planning/schedule").catch(() => []),
      ]);
      setSummary(sumRes);
      setCostings(costList);
      setJobs(jcList);
      if (jcList.length > 0 && !selectedJcId) setSelectedJcId(jcList[0].job_card_id);
    } catch (e) {
      setNotice({
        text: e instanceof Error ? e.message : "خطا در بارگذاری بهای تمام‌شده و سود و زیان",
        err: true,
      });
    }
  }, [selectedJcId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleRecomputeJobCosting() {
    if (!selectedJcId) return;
    setNotice(null);
    try {
      const res = await apiFetch<JobCostingItem>(
        `/api/v1/internal/finance/job-costing/${selectedJcId}/compute`,
        { method: "POST" }
      );
      setNotice({
        text: `بهای تمام‌شده واقعی کارت تولید ${res.job_card_number} بر اساس مصرف فیلم، مرکب و ساعت کارکرد ماشین محاسبه و ثبت شد.`,
      });
      await loadAll();
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در محاسبه بهای تمام‌شده", err: true });
    }
  }

  return (
    <>
      {notice && <div className={`alert-banner ${notice.err ? "err" : "ok"}`}>{notice.text}</div>}

      {summary && (
        <div className="kpi-grid">
          <div className="kpi-card">
            <div>
              <div className="kpi-label">درآمد تجمیعی واقعی (رسمی + مدیریتی)</div>
              <div className="kpi-value" style={{ fontSize: 18 }}>
                {formatIrr(summary.consolidated_revenue_irr)}
              </div>
              <div className="topbar-sub">
                رسمی: {formatIrr(summary.official_sales_subtotal_irr)} • مدیریتی:{" "}
                {formatIrr(summary.management_sales_total_irr)}
              </div>
            </div>
            <div className="kpi-icon">
              <Coins size={20} />
            </div>
          </div>
          <div className="kpi-card">
            <div>
              <div className="kpi-label">بهای تمام‌شده واقعی تولید (MES)</div>
              <div className="kpi-value" style={{ fontSize: 18, color: "var(--warn)" }}>
                {formatIrr(summary.consolidated_actual_production_cost_irr)}
              </div>
              <div className="topbar-sub">فیلم مصرفی + ضایعات + مرکب/حلال + سربار ماشین</div>
            </div>
            <div className="kpi-icon warn">
              <Layers size={20} />
            </div>
          </div>
          <div className="kpi-card">
            <div>
              <div className="kpi-label">سود خالص تلفیقی کارخانه</div>
              <div
                className="kpi-value"
                style={{
                  fontSize: 18,
                  color:
                    Number(summary.consolidated_net_profit_irr) >= 0
                      ? "var(--success)"
                      : "var(--danger)",
                }}
              >
                {formatIrr(summary.consolidated_net_profit_irr)}
              </div>
              <div className="topbar-sub">پس از کسر خریدها و هزینه‌های هر دو دفتر</div>
            </div>
            <div className="kpi-icon success">
              <TrendingUp size={20} />
            </div>
          </div>
          <div className="kpi-card">
            <div>
              <div className="kpi-label">مانده مطالبات و VAT</div>
              <div className="kpi-value" style={{ fontSize: 18 }}>
                {formatIrr(summary.total_receivables_irr)}
              </div>
              <div className="topbar-sub">VAT رسمی: {formatIrr(summary.official_vat_irr)}</div>
            </div>
            <div className="kpi-icon turquoise">
              <BarChart3 size={20} />
            </div>
          </div>
        </div>
      )}

      <div className="card featured" style={{ marginBottom: 18 }}>
        <div className="card-header">
          <div>
            <h2>
              <Calculator size={18} color="var(--lapis)" /> محاسبه بهای تمام‌شده واقعی کارت تولید
              (Job Costing Engine)
            </h2>
            <div className="topbar-sub">
              اتصال مستقیم خروجی واقعی کف کارگاه فاز ۳ (فیلم مصرفی، ضایعات واقعی، مصرف مرکب/حلال و
              ساعت کارکرد ماشین) به بهای تمام‌شده واقعی کار.
            </div>
          </div>
        </div>

        <div className="row" style={{ alignItems: "flex-end", gap: 12, marginBottom: 14 }}>
          <div style={{ minWidth: 320, flex: 1 }}>
            <label>انتخاب کارت تولید فعال</label>
            <select value={selectedJcId} onChange={(e) => setSelectedJcId(e.target.value)}>
              {jobs.map((j) => (
                <option key={j.job_card_id} value={j.job_card_id}>
                  {j.job_card_number} — {j.order_number} ({j.product_title})
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            className="btn"
            disabled={!selectedJcId}
            onClick={() => void handleRecomputeJobCosting()}
          >
            <RefreshCw size={14} /> استخراج و محاسبه مجدد بهای تمام‌شده واقعی
          </button>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>کارت / سفارش</th>
                <th>فیلم و ضایعات واقعی</th>
                <th>مرکب و حلال مصرفی</th>
                <th>سربار کارکرد ماشین</th>
                <th>بهای واقعی vs برآورد</th>
                <th>سود واقعی (حاشیه)</th>
              </tr>
            </thead>
            <tbody>
              {costings.map((c) => {
                const variance = Number(c.cost_variance_irr);
                return (
                  <tr key={c.id}>
                    <td>
                      <b>{c.job_card_number}</b> • <code>{c.order_number}</code>
                      <div className="topbar-sub">
                        {c.customer_name} — {c.product_title}
                      </div>
                    </td>
                    <td>
                      <div>{formatNumberFa(c.actual_film_kg)} kg فیلم</div>
                      <div className="topbar-sub">
                        ضایعات: {formatNumberFa(c.actual_scrap_meters)} m (
                        {formatIrr(c.actual_scrap_cost_irr)})
                      </div>
                    </td>
                    <td>
                      <div>{formatNumberFa(c.actual_ink_solvent_kg)} kg</div>
                      <div className="topbar-sub">{formatIrr(c.actual_ink_solvent_cost_irr)}</div>
                    </td>
                    <td>
                      <div>{formatNumberFa(c.actual_machine_hours)} ساعت</div>
                      <div className="topbar-sub">{formatIrr(c.actual_machine_overhead_irr)}</div>
                    </td>
                    <td>
                      <b>{formatIrr(c.actual_total_cost_irr)}</b>
                      <div
                        className="topbar-sub"
                        style={{ color: variance > 0 ? "var(--danger)" : "var(--success)" }}
                      >
                        انحراف: {variance > 0 ? "+" : ""}
                        {formatIrr(c.cost_variance_irr)}
                      </div>
                    </td>
                    <td>
                      <b
                        style={{
                          color:
                            Number(c.actual_profit_irr) >= 0 ? "var(--success)" : "var(--danger)",
                        }}
                      >
                        {formatIrr(c.actual_profit_irr)}
                      </b>
                      <div>
                        <span className="badge info">{formatNumberFa(c.actual_margin_pct)}٪</span>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {summary && (
        <div className="card">
          <h2>
            <TrendingUp size={18} color="var(--success)" /> تحلیل سودآوری محرمانه به تفکیک مشتری
            (ارتباط پنهان رسمی + تولید)
          </h2>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>نام مشتری</th>
                  <th>فروش رسمی (ریال)</th>
                  <th>فروش مدیریتی</th>
                  <th>جمع درآمد</th>
                  <th>بهای تمام‌شده واقعی</th>
                  <th>سود خالص و حاشیه</th>
                </tr>
              </thead>
              <tbody>
                {summary.customer_profitability.map((cp) => (
                  <tr key={cp.customer_id}>
                    <td>
                      <b>{cp.company_name}</b>
                    </td>
                    <td>{formatIrr(cp.official_sales_irr)}</td>
                    <td>{formatIrr(cp.management_sales_irr)}</td>
                    <td>
                      <b>{formatIrr(cp.total_revenue_irr)}</b>
                    </td>
                    <td>{formatIrr(cp.actual_production_cost_irr)}</td>
                    <td>
                      <b style={{ color: "var(--success)" }}>{formatIrr(cp.real_profit_irr)}</b>{" "}
                      <span className="badge ok">{formatNumberFa(cp.margin_pct)}٪</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </>
  );
}

export default function CostingPage() {
  return (
    <ErpShell
      title="بهای تمام‌شده واقعی و سود و زیان تلفیقی (فاز ۴)"
      subtitle="اختصاصی مدیر مالی و مدیرعامل — محرمانگی کامل نسبت به واحد فروش، کارگاه و حسابدار رسمی"
    >
      {(user) =>
        hasPerm(user.permissions, "finance:management_book:read") ? (
          <JobCostingAndPnlBoard />
        ) : (
          <div className="alert-banner err">
            <BarChart3 size={16} /> دسترسی به بهای تمام‌شده واقعی و دفتر مدیریتی محدود به مدیر مالی و
            مدیرعامل است.
          </div>
        )
      }
    </ErpShell>
  );
}

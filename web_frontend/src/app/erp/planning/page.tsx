"use client";

import { useCallback, useEffect, useState } from "react";
import { Activity, CalendarClock, Flame, Gauge, Layers } from "lucide-react";
import { ErpShell } from "@/components/ErpShell";
import { apiFetch, formatNumberFa, hasPerm } from "@/lib/api";
import type { MachineItem, OeeDashboard, ScheduledJobItem, UserSummary } from "@/lib/types";

const REASON_LABELS: Record<string, string> = {
  FILM_BREAK: "پارگی فیلم / رول",
  ANILOX_CLOG: "گرفتگی آنیلوکس",
  HEATER_FAULT: "خرابی هیتر خشک‌کن",
  WAIT_QC: "انتظار تایید کنترل کیفیت",
  SETUP_CHANGEOVER: "تنظیم و تعویض کار",
  OTHER: "سایر موارد",
};

function ApsAndOeeBoard({ user }: { user: UserSummary }) {
  const [schedule, setSchedule] = useState<ScheduledJobItem[]>([]);
  const [machines, setMachines] = useState<MachineItem[]>([]);
  const [oee, setOee] = useState<OeeDashboard | null>(null);
  const [machinePick, setMachinePick] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<{ text: string; err?: boolean } | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [sch, mList, oeeData] = await Promise.all([
        apiFetch<ScheduledJobItem[]>("/api/v1/internal/mes/planning/schedule"),
        apiFetch<MachineItem[]>("/api/v1/internal/master-data/machines"),
        apiFetch<OeeDashboard>("/api/v1/internal/mes/oee"),
      ]);
      setSchedule(sch);
      setMachines(mList);
      setOee(oeeData);
      const map: Record<string, string> = {};
      for (const item of sch) {
        if (item.machine_id) map[item.job_card_id] = item.machine_id;
      }
      setMachinePick(map);
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا در بارگذاری برنامه", err: true });
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function saveAssignment(jobCardId: string) {
    setMsg(null);
    try {
      await apiFetch(`/api/v1/internal/mes/planning/job-cards/${jobCardId}/schedule`, {
        method: "PATCH",
        json: { machine_id: machinePick[jobCardId] || null },
      });
      setMsg({ text: "زمان‌بندی ماشین برای کارت تولید به‌روزرسانی شد." });
      await refresh();
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا", err: true });
    }
  }

  const canAssign = hasPerm(user.permissions, "planning:issue_job_card");

  return (
    <div>
      {msg && <div className={`alert-banner ${msg.err ? "err" : "ok"}`}>{msg.text}</div>}

      {oee && (
        <div className="kpi-grid">
          <div className="kpi-card">
            <div>
              <div className="kpi-label">شاخص کلی بهره‌وری OEE</div>
              <div className="kpi-value">{oee.overall_oee_pct}%</div>
            </div>
            <div className="kpi-icon">
              <Gauge size={20} />
            </div>
          </div>
          <div className="kpi-card">
            <div>
              <div className="kpi-label">در دسترس بودن (Availability)</div>
              <div className="kpi-value">{oee.overall_availability_pct}%</div>
            </div>
            <div className="kpi-icon turquoise">
              <Activity size={20} />
            </div>
          </div>
          <div className="kpi-card">
            <div>
              <div className="kpi-label">کیفیت تولید سالم (Quality)</div>
              <div className="kpi-value">{oee.overall_quality_pct}%</div>
            </div>
            <div className="kpi-icon success">
              <Layers size={20} />
            </div>
          </div>
          <div className="kpi-card">
            <div>
              <div className="kpi-label">نرخ ضایعات و مصرف مرکب</div>
              <div className="kpi-value">{oee.scrap_rate_pct}%</div>
              <div style={{ fontSize: 11, color: "var(--muted)" }}>
                مصرف مرکب/چسب: {oee.total_ink_consumed_kg} kg
              </div>
            </div>
            <div className="kpi-icon warn">
              <Flame size={20} />
            </div>
          </div>
        </div>
      )}

      <div className="card featured" style={{ marginBottom: 18 }}>
        <h3>
          <CalendarClock size={16} color="var(--lapis)" /> تابلوی زمان‌بندی هوشمند ماشین‌آلات (چیدمان
          بهینه هم‌عرض و هم‌رنگ جهت کاهش تعویض کار)
        </h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>کارت کار / سفارش</th>
                <th>محصول</th>
                <th>مشتری</th>
                <th>گروه تجمیع APS</th>
                <th>متراژ برنامه</th>
                <th>ماشین تخصیصی</th>
                <th>وضعیت خط</th>
              </tr>
            </thead>
            <tbody>
              {schedule.map((item) => (
                <tr key={item.job_card_id}>
                  <td>
                    <code>{item.job_card_number}</code>
                    <div style={{ fontSize: 11, color: "var(--muted)" }}>{item.order_number}</div>
                  </td>
                  <td>
                    <b>{item.product_title}</b>
                  </td>
                  <td>{item.customer_name || <span className="badge neutral">محرمانه</span>}</td>
                  <td>
                    <span className="badge turquoise">{item.aps_batch_key}</span>
                  </td>
                  <td>{item.planned_net_meters} m</td>
                  <td style={{ minWidth: 230 }}>
                    {canAssign ? (
                      <div className="row" style={{ flexWrap: "nowrap", gap: 6 }}>
                        <select
                          value={machinePick[item.job_card_id] || ""}
                          onChange={(e) =>
                            setMachinePick((prev) => ({
                              ...prev,
                              [item.job_card_id]: e.target.value,
                            }))
                          }
                        >
                          <option value="">انتخاب ماشین...</option>
                          {machines.map((m) => (
                            <option key={m.id} value={m.id}>
                              {m.code} — {m.name}
                            </option>
                          ))}
                        </select>
                        <button
                          type="button"
                          className="btn outline sm"
                          onClick={() => void saveAssignment(item.job_card_id)}
                        >
                          ثبت
                        </button>
                      </div>
                    ) : (
                      <span>{item.machine_name || "تعیین نشده"}</span>
                    )}
                  </td>
                  <td>
                    <span className="badge info">{item.station_status}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {oee && (
        <div className="grid-2">
          <div className="card">
            <h3>تحلیل OEE به تفکیک ماشین‌آلات</h3>
            {oee.by_machine.length === 0 ? (
              <p style={{ color: "var(--muted)" }}>هنوز لاگ تولیدی ثبت نشده است.</p>
            ) : (
              oee.by_machine.map((m) => (
                <div key={m.machine_label} className="sub-panel" style={{ marginBottom: 10 }}>
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
                    <b>{m.machine_label}</b>
                    <span className="badge ok">OEE: {m.oee_pct}%</span>
                  </div>
                  <div className="meter-track" style={{ marginBottom: 6 }}>
                    <div className="meter-fill" style={{ width: `${Math.min(100, Number(m.oee_pct))}%` }} />
                  </div>
                  <div style={{ fontSize: 11.5, color: "var(--muted)" }}>
                    تولید سالم: {m.total_produced_meters} m • ضایعات: {m.total_scrap_meters} m • توقف:{" "}
                    {formatNumberFa(m.total_downtime_minutes)} دقیقه
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="card">
            <h3>تفکیک علل توقف خط تولید (دقیقه)</h3>
            {Object.keys(oee.downtime_by_reason).length === 0 ? (
              <p style={{ color: "var(--muted)" }}>توقفی ثبت نشده است.</p>
            ) : (
              Object.entries(oee.downtime_by_reason).map(([reason, mins]) => (
                <div
                  key={reason}
                  className="sub-panel row"
                  style={{ justifyContent: "space-between", marginBottom: 8 }}
                >
                  <div>
                    <b>{REASON_LABELS[reason] || reason}</b>
                    <div style={{ fontSize: 11, color: "var(--muted)" }}>
                      <code>{reason}</code>
                    </div>
                  </div>
                  <span className="badge warn">{formatNumberFa(mins)} دقیقه</span>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default function PlanningPage() {
  return (
    <ErpShell
      title="برنامه‌ریزی تولید (APS) و تحلیل بهره‌وری OEE"
      subtitle="چیدمان هوشمند ماشین‌آلات برای کاهش توقف تعویض کار و پایش راندمان خطوط چاپ و لمینت"
    >
      {(user) => <ApsAndOeeBoard user={user} />}
    </ErpShell>
  );
}

"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { Award, CheckCircle2, Lock, Scale, Truck } from "lucide-react";
import { ErpShell } from "@/components/ErpShell";
import { apiFetch, hasAnyPerm, hasPerm } from "@/lib/api";
import type {
  DispatchNoteItem,
  FinishedRollItem,
  ScheduledJobItem,
  UserSummary,
} from "@/lib/types";

const UNWIND_LABELS: Record<number, string> = {
  1: "شماره ۱ — سر بالا، چاپ رو (Top First, Print Out)",
  2: "شماره ۲ — ته بالا، چاپ رو (Bottom First, Print Out)",
  3: "شماره ۳ — راست به چپ، چاپ رو (Right First, Print Out)",
  4: "شماره ۴ — چپ به راست، چاپ رو (Left First, Print Out)",
  5: "شماره ۵ — سر بالا، چاپ زیر (Print In)",
  6: "شماره ۶ — ته بالا، چاپ زیر (Print In)",
  7: "شماره ۷ — راست به چپ، چاپ زیر (Print In)",
  8: "شماره ۸ — چپ به راست، چاپ زیر (Print In)",
};

function SlittingAndDispatchBoard({ user }: { user: UserSummary }) {
  const [finishedRolls, setFinishedRolls] = useState<FinishedRollItem[]>([]);
  const [dispatches, setDispatches] = useState<DispatchNoteItem[]>([]);
  const [jobs, setJobs] = useState<ScheduledJobItem[]>([]);

  // Scale Form
  const [jobCardId, setJobCardId] = useState("");
  const [slitWidth, setSlitWidth] = useState(240);
  const [rollLengthM, setRollLengthM] = useState("1400");
  const [estLabels, setEstLabels] = useState(50000);
  const [unwindDir, setUnwindDir] = useState(3);
  const [grossKg, setGrossKg] = useState("45.450");
  const [coreKg, setCoreKg] = useState("0.450");
  const [stroboOk, setStroboOk] = useState(true);

  const [vehiclePlate, setVehiclePlate] = useState("۱۲ب۳۴۵-ایران۱۱");
  const [driverName, setDriverName] = useState("آقای رضایی");
  const [waybillNo, setWaybillNo] = useState("WB-1405-001");
  const [msg, setMsg] = useState<{ text: string; err?: boolean } | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [finList, dspList, jobList] = await Promise.all([
        apiFetch<FinishedRollItem[]>("/api/v1/internal/warehouse/finished-rolls"),
        apiFetch<DispatchNoteItem[]>("/api/v1/internal/warehouse/dispatch-notes").catch(() => []),
        apiFetch<ScheduledJobItem[]>("/api/v1/internal/mes/planning/schedule").catch(() => []),
      ]);
      setFinishedRolls(finList);
      setDispatches(dspList);
      setJobs(jobList);
      if (jobList.length > 0 && !jobCardId) setJobCardId(jobList[0].job_card_id);
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا در دریافت داده‌ها", err: true });
    }
  }, [jobCardId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function handleScaleRegister(e: FormEvent) {
    e.preventDefault();
    setMsg(null);
    try {
      const created = await apiFetch<FinishedRollItem>("/api/v1/internal/warehouse/finished-rolls", {
        method: "POST",
        json: {
          job_card_id: jobCardId,
          slit_width_mm: slitWidth,
          roll_length_m: rollLengthM,
          estimated_label_count: estLabels,
          unwind_direction: unwindDir,
          stroboscope_inspected: stroboOk,
          splice_count: 0,
          gross_weight_kg: grossKg,
          core_weight_kg: coreKg,
        },
      });
      setMsg({
        text: `رول نهایی ${created.slit_roll_barcode} با وزن خالص ${created.net_weight_kg} kg (پس از کسر بوبین) ثبت شد.`,
      });
      await refresh();
    } catch (err) {
      setMsg({ text: err instanceof Error ? err.message : "خطا", err: true });
    }
  }

  async function handleApproveCoa(pkgId: string) {
    setMsg(null);
    try {
      const res = await apiFetch<FinishedRollItem>(
        `/api/v1/internal/warehouse/finished-rolls/${pkgId}/coa/approve`,
        {
          method: "POST",
          json: { approved: true, coa_notes: "تطابق کامل جهت بازشدن، رنگ و بسته بندی" },
        }
      );
      setMsg({ text: `گواهی کنترل کیفیت ${res.coa_certificate_no} صادر شد.` });
      await refresh();
    } catch (err) {
      setMsg({ text: err instanceof Error ? err.message : "خطا", err: true });
    }
  }

  async function handleCreateDispatch(orderId: string) {
    setMsg(null);
    try {
      const d = await apiFetch<DispatchNoteItem>("/api/v1/internal/warehouse/dispatch-notes", {
        method: "POST",
        json: { order_id: orderId, notes: "تهیه بارنامه پس از توزین باسکول" },
      });
      setMsg({ text: `حواله خروج ${d.dispatch_number} ثبت و در انتظار تایید مالی است.` });
      await refresh();
    } catch (err) {
      setMsg({ text: err instanceof Error ? err.message : "خطا", err: true });
    }
  }

  async function handleFinanceRelease(dispatchId: string) {
    setMsg(null);
    try {
      await apiFetch(`/api/v1/internal/warehouse/dispatch-notes/${dispatchId}/finance-release`, {
        method: "POST",
      });
      setMsg({ text: "مجوز مالی تسویه نهایی و خروج بار صادر شد." });
      await refresh();
    } catch (err) {
      setMsg({ text: err instanceof Error ? err.message : "خطا", err: true });
    }
  }

  async function handleExecuteDispatch(dispatchId: string) {
    setMsg(null);
    try {
      const res = await apiFetch<DispatchNoteItem>(
        `/api/v1/internal/warehouse/dispatch-notes/${dispatchId}/execute`,
        {
          method: "POST",
          json: {
            vehicle_plate: vehiclePlate,
            driver_name: driverName,
            waybill_number: waybillNo,
          },
        }
      );
      setMsg({ text: `محموله ${res.dispatch_number} ارسال و پورتال مشتری به‌روز شد.` });
      await refresh();
    } catch (err) {
      setMsg({ text: err instanceof Error ? err.message : "خطا", err: true });
    }
  }

  const netPreview = Math.max(0, Number(grossKg || 0) - Number(coreKg || 0)).toFixed(3);
  const canWeigh = hasAnyPerm(user.permissions, ["warehouse:weigh_final", "mes:operate_station"]);
  const canCoa = hasPerm(user.permissions, "qc:approve_coa");
  const canCreateDsp = hasPerm(user.permissions, "warehouse:dispatch");
  const canFinRel = hasPerm(user.permissions, "finance:approve_dispatch_release");

  return (
    <div>
      {msg && <div className={`alert-banner ${msg.err ? "err" : "ok"}`}>{msg.text}</div>}

      <div className="grid-2" style={{ marginBottom: 18 }}>
        <div className="card featured">
          <h3>
            <Scale size={16} color="var(--lapis)" /> برش طولی، باسکول دیجیتال و کنترل جهت رول (۱ تا ۸)
          </h3>
          <form onSubmit={handleScaleRegister} className="grid-2" style={{ gap: 10 }}>
            <div style={{ gridColumn: "1 / -1" }}>
              <label>کارت تولید</label>
              <select value={jobCardId} onChange={(e) => setJobCardId(e.target.value)} required>
                {jobs.map((j) => (
                  <option key={j.job_card_id} value={j.job_card_id}>
                    {j.job_card_number} ({j.order_number}) — {j.product_title}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label>عرض برش خروجی (mm)</label>
              <input
                type="number"
                value={slitWidth}
                onChange={(e) => setSlitWidth(Number(e.target.value))}
                required
              />
            </div>
            <div>
              <label>متراژ رول نهایی (m)</label>
              <input value={rollLengthM} onChange={(e) => setRollLengthM(e.target.value)} required />
            </div>
            <div style={{ gridColumn: "1 / -1" }}>
              <label>استاندارد جهت باز شدن رول (تطبیق با پروفایل دستگاه بسته بندی مشتری)</label>
              <select
                value={unwindDir}
                onChange={(e) => setUnwindDir(Number(e.target.value))}
              >
                {Object.entries(UNWIND_LABELS).map(([k, lbl]) => (
                  <option key={k} value={k}>
                    {lbl}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label>وزن ناخالص باسکول (kg)</label>
              <input value={grossKg} onChange={(e) => setGrossKg(e.target.value)} required />
            </div>
            <div>
              <label>وزن بوبین مقوایی کسرشونده (kg)</label>
              <input value={coreKg} onChange={(e) => setCoreKg(e.target.value)} required />
            </div>
            <div>
              <label>تعداد تخمینی لیبل</label>
              <input
                type="number"
                value={estLabels}
                onChange={(e) => setEstLabels(Number(e.target.value))}
              />
            </div>
            <div className="sub-panel row" style={{ justifyContent: "space-between" }}>
              <span style={{ fontSize: 12 }}>وزن خالص دقیق:</span>
              <b className="num" style={{ color: "var(--success)", fontSize: 15 }}>
                {netPreview} kg
              </b>
            </div>
            <label className="row" style={{ gridColumn: "1 / -1", cursor: "pointer", margin: 0 }}>
              <input
                type="checkbox"
                checked={stroboOk}
                onChange={(e) => setStroboOk(e.target.checked)}
                style={{ width: "auto" }}
              />
              <span>بازرسی دوربین استروبوسکوپ و Splicing تایید شده است</span>
            </label>
            <div style={{ gridColumn: "1 / -1" }}>
              <button type="submit" className="btn" disabled={!canWeigh} style={{ width: "100%" }}>
                ثبت وزن باسکول و صدور بارکد شناسنامه رول نهایی
              </button>
            </div>
          </form>
        </div>

        <div className="card">
          <h3>
            <Truck size={16} color="var(--turquoise)" /> حواله خروج و دروازه تسویه مالی
          </h3>
          <div className="grid-2" style={{ gap: 8, marginBottom: 14 }}>
            <div>
              <label>پلاک خودرو حمل</label>
              <input value={vehiclePlate} onChange={(e) => setVehiclePlate(e.target.value)} />
            </div>
            <div>
              <label>نام راننده</label>
              <input value={driverName} onChange={(e) => setDriverName(e.target.value)} />
            </div>
            <div style={{ gridColumn: "1 / -1" }}>
              <label>شماره بارنامه</label>
              <input value={waybillNo} onChange={(e) => setWaybillNo(e.target.value)} />
            </div>
          </div>

          {dispatches.length === 0 ? (
            <p style={{ color: "var(--muted)", margin: 0 }}>
              هنوز حواله خروجی ایجاد نشده است. ابتدا COA رول‌ها را تایید و حواله خروج بسازید.
            </p>
          ) : (
            dispatches.map((d) => (
              <div key={d.id} className="sub-panel" style={{ marginBottom: 10 }}>
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
                  <div className="row" style={{ gap: 6 }}>
                    <code>{d.dispatch_number}</code>
                    <b>{d.order_number}</b>
                  </div>
                  <span
                    className={`badge ${
                      d.status === "DISPATCHED"
                        ? "ok"
                        : d.finance_release_approved
                        ? "turquoise"
                        : "warn"
                    }`}
                  >
                    {d.status}
                  </span>
                </div>
                <div style={{ fontSize: 12, color: "var(--ink-2)", marginBottom: 8 }}>
                  {d.roll_count} رول | خالص باسکول: <b>{d.total_net_weight_kg} kg</b> | انحراف تحویل:{" "}
                  <span className={`badge ${d.within_10_pct_tolerance ? "ok" : "err"}`}>
                    {d.tolerance_variance_pct}% (±۱۰٪)
                  </span>
                </div>
                <div className="row">
                  {!d.finance_release_approved ? (
                    <>
                      <span className="badge warn">
                        <Lock size={11} /> خروج قفل تا مجوز مالی
                      </span>
                      {canFinRel && (
                        <button
                          type="button"
                          className="btn warn sm"
                          onClick={() => void handleFinanceRelease(d.id)}
                        >
                          صدور مجوز مالی خروج بار
                        </button>
                      )}
                    </>
                  ) : d.status !== "DISPATCHED" && canCreateDsp ? (
                    <button
                      type="button"
                      className="btn success sm"
                      onClick={() => void handleExecuteDispatch(d.id)}
                    >
                      <CheckCircle2 size={13} /> ثبت خروج نهایی از انبار
                    </button>
                  ) : (
                    <span className="badge ok">ارسال با بارنامه {d.waybill_number || "-"}</span>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      <div className="card">
        <h3>
          <Award size={16} color="var(--success)" /> رول‌های نهایی توزین‌شده، تایید QC و صدور COA
        </h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>بارکد نهایی</th>
                <th>سفارش / مشتری</th>
                <th>جهت رول (۱-۸)</th>
                <th>ناخالص / کسر بوبین</th>
                <th>وزن خالص</th>
                <th>گواهی COA</th>
                <th>عملیات</th>
              </tr>
            </thead>
            <tbody>
              {finishedRolls.map((r) => (
                <tr key={r.id}>
                  <td>
                    <code>{r.slit_roll_barcode}</code>
                  </td>
                  <td>
                    <code>{r.order_number}</code>
                    <div style={{ fontSize: 11, color: "var(--muted)" }}>
                      {r.customer_name || "محرمانه"}
                    </div>
                  </td>
                  <td>
                    <span className="badge info">استاندارد #{r.unwind_direction}</span>
                  </td>
                  <td>
                    {r.gross_weight_kg} - {r.core_weight_kg} kg
                  </td>
                  <td>
                    <b style={{ color: "var(--success)" }}>{r.net_weight_kg} kg</b>
                  </td>
                  <td>
                    {r.coa_certificate_no ? (
                      <span className="badge ok">{r.coa_certificate_no}</span>
                    ) : (
                      <span className="badge warn">{r.qc_status}</span>
                    )}
                  </td>
                  <td>
                    <div className="row" style={{ gap: 6 }}>
                      {r.qc_status === "PENDING_COA" && canCoa && (
                        <button
                          type="button"
                          className="btn success sm"
                          onClick={() => void handleApproveCoa(r.id)}
                        >
                          تایید و صدور COA
                        </button>
                      )}
                      {r.qc_status === "COA_APPROVED" && canCreateDsp && (
                        <button
                          type="button"
                          className="btn outline sm"
                          onClick={() => void handleCreateDispatch(r.order_id)}
                        >
                          ایجاد حواله خروج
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
    </div>
  );
}

export default function SlittingPage() {
  return (
    <ErpShell
      title="برش طولی، باسکول دیجیتال، COA و بارنامه خروج"
      subtitle="تطبیق جهت بازشدن رول با دستگاه بسته‌بندی مشتری، کسر خودکار وزن بوبین و کنترل مجوز مالی خروج"
    >
      {(user) => <SlittingAndDispatchBoard user={user} />}
    </ErpShell>
  );
}

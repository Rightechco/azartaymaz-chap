"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  Activity,
  CheckCircle2,
  Droplets,
  Lock,
  Play,
  ShieldCheck,
  Timer,
} from "lucide-react";
import { ErpShell } from "@/components/ErpShell";
import { apiFetch, formatJalaliDateTime, hasPerm } from "@/lib/api";
import type {
  InkDispenseItem,
  InventoryRollItem,
  MachineItem,
  ScheduledJobItem,
  StationLogItem,
  UserSummary,
} from "@/lib/types";

function ShopFloorMesBoard({ user }: { user: UserSummary }) {
  const [stations, setStations] = useState<StationLogItem[]>([]);
  const [jobs, setJobs] = useState<ScheduledJobItem[]>([]);
  const [machines, setMachines] = useState<MachineItem[]>([]);
  const [rolls, setRolls] = useState<InventoryRollItem[]>([]);
  const [inkLogs, setInkLogs] = useState<InkDispenseItem[]>([]);

  // Start station form
  const [jobId, setJobId] = useState("");
  const [stationType, setStationType] = useState("PRINTING");
  const [machineId, setMachineId] = useState("");
  const [rollId, setRollId] = useState("");
  const [curingHours, setCuringHours] = useState(24);

  // Ink Kitchen form
  const [inkName, setInkName] = useState("مرکب لاجوردی ساختنی");
  const [pantone, setPantone] = useState("Pantone 286 C");
  const [compType, setCompType] = useState("INK");
  const [issuedKg, setIssuedKg] = useState("15.0");
  const [returnKgMap, setReturnKgMap] = useState<Record<string, string>>({});

  // Progress inputs per station
  const [prodMeters, setProdMeters] = useState<Record<string, string>>({});
  const [scrapMeters, setScrapMeters] = useState<Record<string, string>>({});
  const [dtMinutes, setDtMinutes] = useState<Record<string, number>>({});
  const [dtReason, setDtReason] = useState<Record<string, string>>({});

  const [notice, setNotice] = useState<{ text: string; err?: boolean } | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [stList, jobList, mList, rList] = await Promise.all([
        apiFetch<StationLogItem[]>("/api/v1/internal/mes/stations/board"),
        apiFetch<ScheduledJobItem[]>("/api/v1/internal/mes/planning/schedule"),
        apiFetch<MachineItem[]>("/api/v1/internal/master-data/machines"),
        apiFetch<InventoryRollItem[]>("/api/v1/internal/warehouse/rolls"),
      ]);
      setStations(stList);
      setJobs(jobList);
      setMachines(mList);
      setRolls(rList.filter((r) => r.status !== "CONSUMED"));
      const targetJob = jobId || (jobList[0]?.job_card_id ?? "");
      if (targetJob) {
        if (!jobId) setJobId(targetJob);
        const inkList = await apiFetch<InkDispenseItem[]>(
          `/api/v1/internal/mes/job-cards/${targetJob}/ink-dispense`
        ).catch(() => []);
        setInkLogs(inkList);
      }
      if (mList.length > 0 && !machineId) setMachineId(mList[0].id);
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در بارگذاری تبلت کارگاه", err: true });
    }
  }, [jobId, machineId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleStartStation(e: FormEvent) {
    e.preventDefault();
    setNotice(null);
    try {
      await apiFetch(`/api/v1/internal/mes/job-cards/${jobId}/stations/start`, {
        method: "POST",
        json: {
          station_type: stationType,
          machine_id: machineId || null,
          input_roll_id: rollId || null,
          curing_min_hours: curingHours,
          curing_temperature_c: "45.0",
        },
      });
      setNotice({ text: `عملیات ایستگاه ${stationType} شروع شد.` });
      await loadAll();
    } catch (err) {
      setNotice({ text: err instanceof Error ? err.message : "خطا", err: true });
    }
  }

  async function handleApproveFai(logId: string) {
    setNotice(null);
    try {
      await apiFetch(`/api/v1/internal/mes/stations/${logId}/fai/approve`, {
        method: "POST",
        json: {
          approved: true,
          spectro_delta_e: "0.85",
          scotch_tape_passed: true,
          barcode_readable: true,
          notes: "طیف رنگ و تست چسبندگی تایید و مجوز شروع تیراژ صادر شد.",
        },
      });
      setNotice({ text: "مجوز نمونه اول (FAI) صادر شد؛ تیراژ باز است." });
      await loadAll();
    } catch (err) {
      setNotice({ text: err instanceof Error ? err.message : "خطا", err: true });
    }
  }

  async function handleLogProgress(logId: string, complete: boolean) {
    setNotice(null);
    try {
      await apiFetch(`/api/v1/internal/mes/stations/${logId}/progress`, {
        method: "POST",
        json: {
          produced_meters: prodMeters[logId] || "500",
          scrap_meters: scrapMeters[logId] || "25",
          scrap_weight_kg: "1.200",
          downtime_minutes: dtMinutes[logId] || 0,
          downtime_reason: dtMinutes[logId] ? dtReason[logId] || "FILM_BREAK" : null,
          complete_station: complete,
        },
      });
      setNotice({ text: complete ? "ایستگاه با موفقیت تکمیل شد." : "گزارش متراژ و ضایعات ثبت شد." });
      await loadAll();
    } catch (err) {
      setNotice({ text: err instanceof Error ? err.message : "خطا", err: true });
    }
  }

  async function handleReleaseCuring(logId: string) {
    setNotice(null);
    try {
      await apiFetch(`/api/v1/internal/mes/stations/${logId}/curing/release`, {
        method: "POST",
        json: { notes: "تایید استحکام باند لمینت توسط QC و آزادی برش" },
      });
      setNotice({ text: "قفل اتاق پخت باز شد و کارت برای ایستگاه برش آماده است." });
      await loadAll();
    } catch (err) {
      setNotice({ text: err instanceof Error ? err.message : "خطا", err: true });
    }
  }

  async function handleDispenseInk(e: FormEvent) {
    e.preventDefault();
    if (!jobId) return;
    setNotice(null);
    try {
      await apiFetch(`/api/v1/internal/mes/job-cards/${jobId}/ink-dispense`, {
        method: "POST",
        json: {
          component_type: compType,
          color_or_grade_name: inkName,
          pantone_code: pantone,
          issued_weight_kg: issuedKg,
        },
      });
      setNotice({ text: "تحویل مرکب/حلال به پای دستگاه ثبت شد." });
      await loadAll();
    } catch (err) {
      setNotice({ text: err instanceof Error ? err.message : "خطا", err: true });
    }
  }

  async function handleReturnInk(dispenseId: string) {
    setNotice(null);
    try {
      await apiFetch(`/api/v1/internal/mes/ink-dispense/${dispenseId}/return`, {
        method: "POST",
        json: { returned_weight_kg: returnKgMap[dispenseId] || "3.0" },
      });
      setNotice({ text: "مرکب برگشتی پایان شیفت ثبت و مصرف خالص محاسبه شد." });
      await loadAll();
    } catch (err) {
      setNotice({ text: err instanceof Error ? err.message : "خطا", err: true });
    }
  }

  const canOperate = hasPerm(user.permissions, "mes:operate_station");
  const canQcFai = hasPerm(user.permissions, "qc:approve_fai");
  const canQcCuring = hasPerm(user.permissions, "qc:approve_curing");

  return (
    <div>
      {notice && <div className={`alert-banner ${notice.err ? "err" : "ok"}`}>{notice.text}</div>}

      <div className="grid-2" style={{ marginBottom: 18 }}>
        <div className="card featured">
          <h3>
            <Play size={16} color="var(--lapis)" /> راه‌اندازی ایستگاه کاری و اسکن کارت / رول
          </h3>
          <form onSubmit={handleStartStation} className="grid-2" style={{ gap: 10 }}>
            <div>
              <label>کارت تولید (Job Card)</label>
              <select value={jobId} onChange={(e) => setJobId(e.target.value)} required>
                {jobs.map((j) => (
                  <option key={j.job_card_id} value={j.job_card_id}>
                    {j.job_card_number} ({j.order_number}) — {j.product_title}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label>ایستگاه کاری</label>
              <select value={stationType} onChange={(e) => setStationType(e.target.value)}>
                <option value="PRINTING">چاپ فلکسو / هلیو (PRINTING)</option>
                <option value="LAMINATION">لمینت (LAMINATION)</option>
                <option value="CURING_ROOM">اتاق پخت ۴۵ درجه (CURING ROOM)</option>
                <option value="DIE_CUTTING">دایکات / پوشال‌برداری (DIE CUT)</option>
                <option value="SLITTING">برش و رول‌پیچی (SLITTING)</option>
              </select>
            </div>
            <div>
              <label>دستگاه خط</label>
              <select value={machineId} onChange={(e) => setMachineId(e.target.value)}>
                <option value="">انتخاب ماشین...</option>
                {machines.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.code} — {m.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label>اسکن بارکد رول مصرفی</label>
              <select value={rollId} onChange={(e) => setRollId(e.target.value)}>
                <option value="">بدون اسکن رول...</option>
                {rolls.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.roll_barcode} ({r.remaining_length_m} m)
                  </option>
                ))}
              </select>
            </div>
            {stationType === "CURING_ROOM" && (
              <div style={{ gridColumn: "1 / -1" }}>
                <label>حداقل زمان استاندارد قفل اتاق پخت (ساعت — پیش‌فرض ۲۴ ساعت)</label>
                <input
                  type="number"
                  value={curingHours}
                  onChange={(e) => setCuringHours(Number(e.target.value))}
                />
              </div>
            )}
            <div style={{ gridColumn: "1 / -1" }}>
              <button type="submit" className="btn" disabled={!canOperate} style={{ width: "100%" }}>
                شروع عملیات ایستگاه
              </button>
            </div>
          </form>
        </div>

        <div className="card">
          <h3>
            <Droplets size={16} color="var(--turquoise)" /> آشپزخانه مرکب، حلال و چسب (پای دستگاه)
          </h3>
          <form onSubmit={handleDispenseInk} className="grid-2" style={{ gap: 8, marginBottom: 12 }}>
            <div>
              <label>نوع ماده</label>
              <select value={compType} onChange={(e) => setCompType(e.target.value)}>
                <option value="INK">مرکب ساختنی (Ink)</option>
                <option value="SOLVENT">حلال / اتیل استات (Solvent)</option>
                <option value="ADHESIVE">چسب لمینت (Adhesive)</option>
              </select>
            </div>
            <div>
              <label>نام رنگ / گرید</label>
              <input value={inkName} onChange={(e) => setInkName(e.target.value)} required />
            </div>
            <div>
              <label>کد پنتون</label>
              <input value={pantone} onChange={(e) => setPantone(e.target.value)} />
            </div>
            <div>
              <label>وزن تحویلی از باسکول (kg)</label>
              <input value={issuedKg} onChange={(e) => setIssuedKg(e.target.value)} required />
            </div>
            <div style={{ gridColumn: "1 / -1" }}>
              <button type="submit" className="btn turquoise sm" style={{ width: "100%" }}>
                ثبت تحویل به پای دستگاه
              </button>
            </div>
          </form>

          {inkLogs.map((ink) => (
            <div
              key={ink.id}
              className="sub-panel row"
              style={{ justifyContent: "space-between", marginBottom: 6 }}
            >
              <div>
                <b>{ink.color_or_grade_name}</b> {ink.pantone_code && <code>{ink.pantone_code}</code>}
                <div style={{ fontSize: 11.5, color: "var(--muted)" }}>
                  تحویلی: {ink.issued_weight_kg} kg
                  {ink.net_consumed_weight_kg && (
                    <> • <b style={{ color: "var(--success)" }}>مصرف واقعی: {ink.net_consumed_weight_kg} kg</b></>
                  )}
                </div>
              </div>
              {ink.returned_weight_kg === null ? (
                <div className="row" style={{ gap: 6 }}>
                  <input
                    style={{ width: 70 }}
                    placeholder="برگشتی"
                    value={returnKgMap[ink.id] ?? "3.5"}
                    onChange={(e) =>
                      setReturnKgMap((p) => ({ ...p, [ink.id]: e.target.value }))
                    }
                  />
                  <button
                    type="button"
                    className="btn outline sm"
                    onClick={() => void handleReturnInk(ink.id)}
                  >
                    برگشت شیفت
                  </button>
                </div>
              ) : (
                <span className="badge ok">تسویه شیفت شد</span>
              )}
            </div>
          ))}
        </div>
      </div>

      <div className="card">
        <h3>
          <Activity size={16} color="var(--lapis)" /> ایستگاه‌های فعال کف کارگاه، گیت FAI و اتاق پخت
        </h3>
        <div className="grid-2">
          {stations.map((s) => (
            <div key={s.id} className="sub-panel">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
                <div className="row" style={{ gap: 6 }}>
                  <code>{s.job_card_number}</code>
                  <span className="badge info">{s.station_type}</span>
                </div>
                <span
                  className={`badge ${
                    s.curing_lock_active
                      ? "warn"
                      : s.status === "COMPLETED"
                      ? "ok"
                      : "turquoise"
                  }`}
                >
                  {s.status}
                </span>
              </div>

              <div style={{ fontSize: 12.5, marginBottom: 8 }}>
                <b>{s.product_title}</b> ({s.order_number})
                <div style={{ color: "var(--muted)", fontSize: 11.5 }}>
                  مشتری: <b>{s.customer_name || "محرمانه (مخفی برای اپراتور)"}</b> • شروع:{" "}
                  {formatJalaliDateTime(s.started_at)}
                </div>
              </div>

              {(s.station_type === "PRINTING" || s.station_type === "DIE_CUTTING") && (
                <div className="row" style={{ marginBottom: 10 }}>
                  {s.fai_approved ? (
                    <span className="badge ok">
                      <CheckCircle2 size={12} /> مجوز نمونه اول (FAI) تایید شد (Delta-E:{" "}
                      {s.fai_spectro_delta_e})
                    </span>
                  ) : (
                    <>
                      <span className="badge warn">
                        <Lock size={12} /> تیراژ قفل — در انتظار تایید نمونه اول (QC)
                      </span>
                      {canQcFai && (
                        <button
                          type="button"
                          className="btn warn sm"
                          onClick={() => void handleApproveFai(s.id)}
                        >
                          <ShieldCheck size={13} /> صدور مجوز شروع تیراژ (FAI)
                        </button>
                      )}
                    </>
                  )}
                </div>
              )}

              {s.station_type === "CURING_ROOM" && (
                <div
                  className="sub-panel"
                  style={{
                    marginBottom: 10,
                    background: s.curing_lock_active ? "var(--warn-soft)" : "var(--success-soft)",
                    borderColor: s.curing_lock_active ? "var(--warn-border)" : "var(--success-border)",
                  }}
                >
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
                    <span className="row" style={{ gap: 5, fontWeight: 700, fontSize: 12 }}>
                      <Timer size={14} /> اتاق پخت ({s.curing_temperature_c || 45}°C)
                    </span>
                    <b className="num">
                      {s.curing_elapsed_hours} / {s.curing_min_hours} ساعت
                    </b>
                  </div>
                  {s.curing_lock_active ? (
                    canQcCuring && (
                      <button
                        type="button"
                        className="btn warn sm"
                        onClick={() => void handleReleaseCuring(s.id)}
                      >
                        تایید QC و خروج از اتاق پخت
                      </button>
                    )
                  ) : (
                    <span className="badge ok">خروج از اتاق پخت تایید و برش آزاد شد</span>
                  )}
                </div>
              )}

              <div style={{ fontSize: 12, color: "var(--ink-2)", marginBottom: 8 }}>
                تولید ثبت‌شده: <b>{s.produced_meters} m</b> | ضایعات: <b>{s.scrap_meters} m</b> |
                توقف: <b>{s.downtime_minutes} دقیقه</b>
              </div>

              {s.status !== "COMPLETED" && s.station_type !== "CURING_ROOM" && canOperate && (
                <div className="grid-2" style={{ gap: 6 }}>
                  <input
                    placeholder="متراژ سالم"
                    value={prodMeters[s.id] ?? "600"}
                    onChange={(e) => setProdMeters((p) => ({ ...p, [s.id]: e.target.value }))}
                  />
                  <input
                    placeholder="متراژ ضایعات"
                    value={scrapMeters[s.id] ?? "20"}
                    onChange={(e) => setScrapMeters((p) => ({ ...p, [s.id]: e.target.value }))}
                  />
                  <input
                    type="number"
                    placeholder="توقف (دقیقه)"
                    value={dtMinutes[s.id] ?? 0}
                    onChange={(e) =>
                      setDtMinutes((p) => ({ ...p, [s.id]: Number(e.target.value) }))
                    }
                  />
                  <select
                    value={dtReason[s.id] ?? "FILM_BREAK"}
                    onChange={(e) => setDtReason((p) => ({ ...p, [s.id]: e.target.value }))}
                  >
                    <option value="FILM_BREAK">پارگی فیلم</option>
                    <option value="ANILOX_CLOG">گرفتگی آنیلوکس</option>
                    <option value="HEATER_FAULT">خرابی هیتر</option>
                    <option value="WAIT_QC">انتظار QC</option>
                  </select>
                  <button
                    type="button"
                    className="btn outline sm"
                    onClick={() => void handleLogProgress(s.id, false)}
                  >
                    ثبت شیفت
                  </button>
                  <button
                    type="button"
                    className="btn success sm"
                    onClick={() => void handleLogProgress(s.id, true)}
                  >
                    اتمام ایستگاه
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function MesPage() {
  return (
    <ErpShell
      title="تابلت کف کارگاه (MES)، آشپزخانه مرکب، FAI و اتاق پخت"
      subtitle="اسکن رول، تایید نمونه اول (QC)، قفل زمان‌دار اتاق پخت لمینت و ردیابی ضایعات/توقفات"
    >
      {(user) => <ShopFloorMesBoard user={user} />}
    </ErpShell>
  );
}

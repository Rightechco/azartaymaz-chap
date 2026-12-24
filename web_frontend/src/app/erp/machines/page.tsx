"use client";

import { useEffect, useState } from "react";
import { CalendarClock, Cpu, Layers, Printer } from "lucide-react";
import Link from "next/link";
import { ErpShell } from "@/components/ErpShell";
import { apiFetch, formatNumberFa } from "@/lib/api";
import type { MachineItem } from "@/lib/types";

interface CylinderRow {
  teeth: number;
  qty: number;
  circumference_mm: number;
  distortion_pct: number;
}

interface MachineWithCylinders extends MachineItem {
  setup_waste_base_meters?: string;
  cylinder_specs?: CylinderRow[];
}

function MachinesBoard() {
  const [machines, setMachines] = useState<MachineWithCylinders[]>([]);
  const [selectedCode, setSelectedCode] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [wasteEdits, setWasteEdits] = useState<Record<string, string>>({});
  const [savingId, setSavingId] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<MachineWithCylinders[]>("/api/v1/internal/master-data/machines")
      .then((list) => {
        setMachines(list);
        const wMap: Record<string, string> = {};
        for (const m of list) {
          wMap[m.id] = String(m.running_waste_pct ?? "5");
        }
        setWasteEdits(wMap);
        const firstWithCyl = list.find((m) => (m.cylinder_specs || []).length > 0);
        if (firstWithCyl) setSelectedCode(firstWithCyl.code);
      })
      .catch((e) => setError(e instanceof Error ? e.message : "خطا در دریافت لیست دستگاه‌ها"));
  }, []);

  async function saveMachineWaste(m: MachineWithCylinders) {
    const val = Number(wasteEdits[m.id]);
    if (Number.isNaN(val) || val < 0 || val > 50) {
      setError("درصد ضایعات باید عددی بین ۰ تا ۵۰ باشد.");
      return;
    }
    setError(null);
    setMsg(null);
    setSavingId(m.id);
    try {
      const updated = await apiFetch<MachineWithCylinders>(`/api/v1/internal/master-data/machines/${m.id}`, {
        method: "PATCH",
        json: { running_waste_pct: val },
      });
      setMachines((prev) => prev.map((x) => (x.id === m.id ? { ...x, running_waste_pct: updated.running_waste_pct } : x)));
      setMsg(`درصد کل ضایعات دستگاه «${m.name}» به ${updated.running_waste_pct}% تغییر یافت.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "خطا در ذخیره درصد ضایعات");
    } finally {
      setSavingId(null);
    }
  }

  const pressMachines = machines.filter((m) => (m.cylinder_specs || []).length > 0);
  const otherMachines = machines.filter((m) => !(m.cylinder_specs || []).length);
  const activeMachine = pressMachines.find((m) => m.code === selectedCode) || pressMachines[0];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      {error && <div className="alert-banner err">{error}</div>}
      {msg && <div className="alert-banner ok">{msg}</div>}

      <div
        className="card"
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 12,
        }}
      >
        <div>
          <h3 style={{ margin: 0 }}>
            <Printer size={18} color="var(--lapis)" /> دستگاه‌های چاپ و مشخصات سیلندرهای کارخانه
          </h3>
          <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 4 }}>
            انتخاب خودکار بهترین برش در فرم ثبت سفارش بر اساس جدول دنده‌ها و درصد ارتجاعی زیر انجام می‌شود.
          </div>
        </div>
        <div className="row" style={{ gap: 8 }}>
          <Link href="/erp/planning" className="btn outline sm" style={{ textDecoration: "none" }}>
            <CalendarClock size={14} /> نوبت‌بندی دستگاه‌ها
          </Link>
          <Link href="/erp/mes" className="btn sm" style={{ textDecoration: "none" }}>
            ثبت کار در کارگاه
          </Link>
        </div>
      </div>

      {/* کارت‌های ۳ دستگاه اصلی */}
      <div className="grid-3">
        {pressMachines.map((m) => {
          const isActive = activeMachine?.code === m.code;
          const cyls = m.cylinder_specs || [];
          return (
            <div
              key={m.id}
              className="card"
              onClick={() => setSelectedCode(m.code)}
              style={{
                cursor: "pointer",
                border: isActive ? "2px solid var(--lapis)" : "1px solid var(--border)",
                background: isActive ? "linear-gradient(135deg, #ffffff 0%, #eff6ff 100%)" : "#ffffff",
              }}
            >
              <div className="card-header">
                <code>{m.code}</code>
                <span className="badge ok">{m.color_stations} یونیت رنگ</span>
              </div>
              <div style={{ fontWeight: 900, fontSize: 15, color: "var(--ink)", marginBottom: 8 }}>
                {m.name}
              </div>
              <div style={{ fontSize: 12.5, color: "var(--ink-2)", display: "grid", gap: 6 }}>
                <div>حداکثر عرض کاغذ: <b>{m.max_web_width_mm} میلی‌متر</b></div>
                <div>تعداد سایز سیلندر: <b>{formatNumberFa(cyls.length)} سایز</b></div>
                <div
                  onClick={(e) => e.stopPropagation()}
                  style={{
                    marginTop: 4,
                    padding: "8px 10px",
                    background: "#f8fafc",
                    border: "1px solid #cbd5e1",
                    borderRadius: 8,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 8,
                    flexWrap: "wrap",
                  }}
                >
                  <span style={{ fontSize: 12, fontWeight: 700 }}>
                    کل ضایعات (راه‌اندازی و خطا):
                  </span>
                  <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                    <input
                      type="number"
                      step="0.1"
                      min={0}
                      max={50}
                      value={wasteEdits[m.id] ?? String(m.running_waste_pct)}
                      onChange={(e) =>
                        setWasteEdits((prev) => ({ ...prev, [m.id]: e.target.value }))
                      }
                      style={{ width: 68, minHeight: 30, textAlign: "center", fontWeight: 800 }}
                    />
                    <span>%</span>
                    <button
                      type="button"
                      className="btn sm"
                      disabled={savingId === m.id}
                      onClick={() => void saveMachineWaste(m)}
                    >
                      {savingId === m.id ? "..." : "ذخیره"}
                    </button>
                  </div>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* جدول سیلندرهای دستگاه انتخاب‌شده */}
      {activeMachine && (
        <div className="card featured">
          <h3>
            <Layers size={17} color="var(--turquoise)" /> جدول سیلندرهای دستگاه: {activeMachine.name}
          </h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ردیف</th>
                  <th>تعداد دنده</th>
                  <th>تعداد سیلندر موجود</th>
                  <th>اندازه سیلندر (میلی‌متر)</th>
                  <th>درصد ارتجاعی کلیشه</th>
                </tr>
              </thead>
              <tbody>
                {(activeMachine.cylinder_specs || []).map((c, idx) => (
                  <tr key={`${c.teeth}-${c.circumference_mm}-${idx}`}>
                    <td>{formatNumberFa(idx + 1)}</td>
                    <td><b>{formatNumberFa(c.teeth)} دنده</b></td>
                    <td>{formatNumberFa(c.qty)} عدد</td>
                    <td className="num"><b>{c.circumference_mm} mm</b></td>
                    <td dir="ltr" style={{ fontWeight: 700, color: c.distortion_pct >= 0 ? "var(--success)" : "var(--lapis)" }}>
                      {c.distortion_pct > 0 ? `+${c.distortion_pct}%` : `${c.distortion_pct}%`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {otherMachines.length > 0 && (
        <div className="card">
          <h3>
            <Cpu size={16} color="var(--muted)" /> سایر ماشین‌آلات کارخانه (برش و لمینت)
          </h3>
          <div className="grid-2">
            {otherMachines.map((m) => (
              <div key={m.id} className="sub-panel">
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <b>{m.name}</b>
                  <code>{m.code}</code>
                </div>
                <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 4 }}>
                  حداکثر عرض: {m.max_web_width_mm}mm
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default function MachinesPage() {
  return (
    <ErpShell
      title="بخش دستگاه‌ها و سیلندرها"
      subtitle="مدیریت دستگاه‌های چاپ کارخانه، موجودی سیلندرها، تعداد دنده و درصد ارتجاعی"
    >
      {() => <MachinesBoard />}
    </ErpShell>
  );
}

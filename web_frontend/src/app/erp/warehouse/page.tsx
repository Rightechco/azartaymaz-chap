"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Layers,
  PackageCheck,
  Scissors,
  Sparkles,
  Warehouse,
} from "lucide-react";
import { ErpShell } from "@/components/ErpShell";
import { apiFetch, formatJalaliDate, formatNumberFa, hasAnyPerm } from "@/lib/api";
import type {
  InventoryRollItem,
  MaterialItem,
  RollSplitResult,
  ScheduledJobItem,
  UserSummary,
} from "@/lib/types";

function WarehouseMrpBoard({ user }: { user: UserSummary }) {
  const [rolls, setRolls] = useState<InventoryRollItem[]>([]);
  const [materials, setMaterials] = useState<MaterialItem[]>([]);
  const [jobs, setJobs] = useState<ScheduledJobItem[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [suggestions, setSuggestions] = useState<InventoryRollItem[]>([]);

  // New Jumbo Roll Form
  const [matId, setMatId] = useState("");
  const [widthMm, setWidthMm] = useState(800);
  const [lengthM, setLengthM] = useState("4000");
  const [weightKg, setWeightKg] = useState("58.0");
  const [batchNo, setBatchNo] = useState("SUP-1405-BOPP");
  const [location, setLocation] = useState("RACK-RM-A2");
  const [coronaDays, setCoronaDays] = useState(120);

  // Remnant Split Meters map per roll
  const [splitMeters, setSplitMeters] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState<{ text: string; err?: boolean } | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [rList, mList, jList] = await Promise.all([
        apiFetch<InventoryRollItem[]>("/api/v1/internal/warehouse/rolls"),
        apiFetch<MaterialItem[]>("/api/v1/internal/master-data/materials"),
        apiFetch<ScheduledJobItem[]>("/api/v1/internal/mes/planning/schedule").catch(() => []),
      ]);
      setRolls(rList);
      const filmMats = mList.filter((m) => m.category === "FILM_ROLL");
      const usedMats = filmMats.length > 0 ? filmMats : mList;
      setMaterials(usedMats);
      if (usedMats.length > 0 && !matId) setMatId(usedMats[0].id);
      setJobs(jList);
      if (jList.length > 0 && !selectedJobId) setSelectedJobId(jList[0].job_card_id);
    } catch (e) {
      setNotice({ text: e instanceof Error ? e.message : "خطا در بارگذاری انبار", err: true });
    }
  }, [matId, selectedJobId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const loadSuggestions = useCallback(async (jcId: string) => {
    if (!jcId) return;
    try {
      const list = await apiFetch<InventoryRollItem[]>(
        `/api/v1/internal/warehouse/rolls/suggest-for-job/${jcId}`
      );
      setSuggestions(list);
    } catch {
      setSuggestions([]);
    }
  }, []);

  useEffect(() => {
    if (selectedJobId) void loadSuggestions(selectedJobId);
  }, [selectedJobId, loadSuggestions]);

  async function handleRegisterJumbo(e: FormEvent) {
    e.preventDefault();
    setNotice(null);
    const exp = new Date();
    exp.setDate(exp.getDate() + coronaDays);
    try {
      const created = await apiFetch<InventoryRollItem>("/api/v1/internal/warehouse/rolls", {
        method: "POST",
        json: {
          material_id: matId,
          width_mm: widthMm,
          length_m: lengthM,
          net_weight_kg: weightKg,
          supplier_batch_no: batchNo,
          corona_expiry_date: exp.toISOString().slice(0, 10),
          warehouse_location: location,
        },
      });
      setNotice({ text: `رول مادر با بارکد ${created.roll_barcode} در انبار ثبت شد.` });
      await loadAll();
      if (selectedJobId) await loadSuggestions(selectedJobId);
    } catch (err) {
      setNotice({ text: err instanceof Error ? err.message : "خطا", err: true });
    }
  }

  async function handleIssueRoll(rollId: string) {
    if (!selectedJobId) return;
    setNotice(null);
    try {
      const res = await apiFetch<InventoryRollItem>(
        `/api/v1/internal/warehouse/rolls/${rollId}/issue-to-job`,
        { method: "POST", json: { job_card_id: selectedJobId } }
      );
      setNotice({ text: `رول ${res.roll_barcode} به کارت کار انتخاب‌شده تخصیص یافت.` });
      await loadAll();
      await loadSuggestions(selectedJobId);
    } catch (err) {
      setNotice({ text: err instanceof Error ? err.message : "خطا", err: true });
    }
  }

  async function handleSplitRemnant(rollId: string) {
    const meters = splitMeters[rollId] || "1200";
    setNotice(null);
    try {
      const res = await apiFetch<RollSplitResult>(
        `/api/v1/internal/warehouse/rolls/${rollId}/split-remnant`,
        { method: "POST", json: { consumed_meters: meters } }
      );
      const remMsg = res.remnant_roll
        ? `بارکد نیمه‌مصرف جدید صادر شد: ${res.remnant_roll.roll_barcode} (${res.remnant_roll.remaining_length_m} متر)`
        : "رول به طور کامل مصرف شد.";
      const cylMsg = res.tooling_updated_code
        ? ` | کارکرد ابزار ${res.tooling_updated_code} به‌روز شد${res.tooling_alert_triggered ? " (هشدار عمر!)" : ""}.`
        : "";
      setNotice({ text: remMsg + cylMsg });
      await loadAll();
      if (selectedJobId) await loadSuggestions(selectedJobId);
    } catch (err) {
      setNotice({ text: err instanceof Error ? err.message : "خطا", err: true });
    }
  }

  const remnantCount = rolls.filter((r) => r.status === "REMNANT").length;
  const activeMeters = rolls
    .filter((r) => r.status !== "CONSUMED")
    .reduce((acc, r) => acc + Number(r.remaining_length_m || 0), 0);
  const expiredCount = rolls.filter((r) => r.corona_expired).length;

  const canWriteRoll = hasAnyPerm(user.permissions, ["warehouse:roll_in", "master_data:write"]);

  return (
    <div>
      {notice && <div className={`alert-banner ${notice.err ? "err" : "ok"}`}>{notice.text}</div>}

      <div className="kpi-grid">
        <div className="kpi-card">
          <div>
            <div className="kpi-label">رول‌های موجود (جامبو + نیمه‌مصرف)</div>
            <div className="kpi-value">
              {formatNumberFa(rolls.filter((r) => r.status !== "CONSUMED").length)}
            </div>
          </div>
          <div className="kpi-icon">
            <Warehouse size={20} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">مجموع متراژ فیلم موجود</div>
            <div className="kpi-value">{formatNumberFa(Math.round(activeMeters))} m</div>
          </div>
          <div className="kpi-icon turquoise">
            <Layers size={20} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">رول‌های نیمه‌مصرف آماده (Remnant)</div>
            <div className="kpi-value">{formatNumberFa(remnantCount)}</div>
          </div>
          <div className="kpi-icon success">
            <Scissors size={20} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">هشدار انقضای کرونا</div>
            <div className="kpi-value">{formatNumberFa(expiredCount)}</div>
          </div>
          <div className="kpi-icon warn">
            <AlertTriangle size={20} />
          </div>
        </div>
      </div>

      <div className="grid-2" style={{ marginBottom: 18 }}>
        <div className="card featured">
          <h3>
            <PackageCheck size={16} color="var(--lapis)" /> ورود رول مادر به انبار (Jumbo Roll Intake)
          </h3>
          <form onSubmit={handleRegisterJumbo} className="grid-2" style={{ gap: 10 }}>
            <div>
              <label>ماده / فیلم استاندارد</label>
              <select value={matId} onChange={(e) => setMatId(e.target.value)} required>
                {materials.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.code} — {m.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label>عرض رول (mm)</label>
              <input
                type="number"
                value={widthMm}
                onChange={(e) => setWidthMm(Number(e.target.value))}
                required
              />
            </div>
            <div>
              <label>متراژ کل رول (m)</label>
              <input value={lengthM} onChange={(e) => setLengthM(e.target.value)} required />
            </div>
            <div>
              <label>وزن خالص (kg)</label>
              <input value={weightKg} onChange={(e) => setWeightKg(e.target.value)} required />
            </div>
            <div>
              <label>شماره بچ تامین‌کننده</label>
              <input value={batchNo} onChange={(e) => setBatchNo(e.target.value)} required />
            </div>
            <div>
              <label>اعتبار کرونا (روز آینده)</label>
              <input
                type="number"
                value={coronaDays}
                onChange={(e) => setCoronaDays(Number(e.target.value))}
              />
            </div>
            <div style={{ gridColumn: "1 / -1" }}>
              <label>آدرس قفسه در انبار</label>
              <input value={location} onChange={(e) => setLocation(e.target.value)} />
            </div>
            <div style={{ gridColumn: "1 / -1" }}>
              <button type="submit" className="btn" disabled={!canWriteRoll} style={{ width: "100%" }}>
                ثبت ورود رول مادر و صدور بارکد یکتا
              </button>
            </div>
          </form>
        </div>

        <div className="card">
          <h3>
            <Sparkles size={16} color="var(--turquoise)" /> موتور پیشنهاد هوشمند رول نیمه‌مصرف (MRP)
          </h3>
          <div style={{ marginBottom: 12 }}>
            <label>انتخاب کارت تولید جهت پیشنهاد بهترین رول انبار</label>
            <select value={selectedJobId} onChange={(e) => setSelectedJobId(e.target.value)}>
              {jobs.map((j) => (
                <option key={j.job_card_id} value={j.job_card_id}>
                  {j.job_card_number} ({j.order_number}) — عرض هدف: {j.web_width_mm || 800} mm
                </option>
              ))}
            </select>
          </div>

          {suggestions.length === 0 ? (
            <div className="sub-panel" style={{ color: "var(--muted)" }}>
              رول واجد شرایط (غیرمنقضی و هم‌عرض) یافت نشد.
            </div>
          ) : (
            suggestions.slice(0, 4).map((s) => (
              <div
                key={s.id}
                className="sub-panel row"
                style={{
                  justifyContent: "space-between",
                  marginBottom: 8,
                  borderColor: s.is_remnant ? "var(--turquoise-border)" : undefined,
                  background: s.is_remnant ? "var(--turquoise-soft)" : undefined,
                }}
              >
                <div>
                  <div className="row" style={{ gap: 6 }}>
                    <code>{s.roll_barcode}</code>
                    {s.is_remnant && (
                      <span className="badge turquoise">اولویت اول: رول نیمه‌مصرف</span>
                    )}
                  </div>
                  <div style={{ fontSize: 11.5, color: "var(--ink-2)", marginTop: 3 }}>
                    {s.material_name} | عرض {s.width_mm} mm | باقیمانده: <b>{s.remaining_length_m} m</b>
                  </div>
                </div>
                <button
                  type="button"
                  className="btn turquoise sm"
                  onClick={() => void handleIssueRoll(s.id)}
                >
                  تحویل به خط تولید
                </button>
              </div>
            ))
          )}
        </div>
      </div>

      <div className="card">
        <h3>موجودی زنده انبار رول‌ها و صدور بارکد نیمه‌مصرف (Split Remnant)</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>بارکد رول</th>
                <th>نوع</th>
                <th>ماده و بچ</th>
                <th>ابعاد و وزن باقیمانده</th>
                <th>انقضای کرونا</th>
                <th>وضعیت</th>
                <th>ثبت مصرف و تولید بارکد فرعی</th>
              </tr>
            </thead>
            <tbody>
              {rolls.map((r) => (
                <tr key={r.id}>
                  <td>
                    <code>{r.roll_barcode}</code>
                  </td>
                  <td>
                    <span className={`badge ${r.is_remnant ? "turquoise" : "neutral"}`}>
                      {r.is_remnant ? "نیمه‌مصرف" : "جامبو مادر"}
                    </span>
                  </td>
                  <td>
                    <b>{r.material_name}</b>
                    <div style={{ fontSize: 11, color: "var(--muted)" }}>
                      بچ: {r.supplier_batch_no} • قفسه: {r.warehouse_location || "-"}
                    </div>
                  </td>
                  <td>
                    {r.width_mm} mm • <b>{r.remaining_length_m} m</b>
                    <div style={{ fontSize: 11, color: "var(--muted)" }}>
                      {r.remaining_weight_kg} kg
                    </div>
                  </td>
                  <td>
                    <span className={`badge ${r.corona_expired ? "err" : "ok"}`}>
                      {formatJalaliDate(r.corona_expiry_date)}
                    </span>
                  </td>
                  <td>
                    <span
                      className={`badge ${
                        r.status === "ALLOCATED" || r.status === "IN_PRODUCTION"
                          ? "info"
                          : r.status === "REMNANT"
                          ? "turquoise"
                          : r.status === "CONSUMED"
                          ? "neutral"
                          : "ok"
                      }`}
                    >
                      {r.status}
                    </span>
                  </td>
                  <td>
                    {r.status !== "CONSUMED" ? (
                      <div className="row" style={{ gap: 6, flexWrap: "nowrap" }}>
                        <input
                          style={{ width: 92 }}
                          placeholder="متراژ مصرف"
                          value={splitMeters[r.id] ?? "1000"}
                          onChange={(e) =>
                            setSplitMeters((prev) => ({ ...prev, [r.id]: e.target.value }))
                          }
                        />
                        <button
                          type="button"
                          className="btn outline sm"
                          onClick={() => void handleSplitRemnant(r.id)}
                        >
                          ثبت مصرف + Remnant
                        </button>
                      </div>
                    ) : (
                      <span style={{ color: "var(--muted)", fontSize: 11 }}>مصرف شده</span>
                    )}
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

export default function WarehousePage() {
  return (
    <ErpShell
      title="انبار رول مادر، ردیابی بچ و رول‌های نیمه‌مصرف (MRP)"
      subtitle="کدینگ بارکدی جامبو رول، کنترل تاریخ انقضای کرونا، پیشنهاد رول بازشده و صدور بارکد فرعی"
    >
      {(user) => <WarehouseMrpBoard user={user} />}
    </ErpShell>
  );
}

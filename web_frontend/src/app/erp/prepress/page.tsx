"use client";

import { useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
  Clock,
  Eye,
  FileUp,
  Layers,
  MessageCircle,
  Pause,
  Play,
  RefreshCw,
  Send,
  Settings,
  ShieldAlert,
  Sparkles,
  Wrench,
  X,
} from "lucide-react";
import { ErpShell } from "@/components/ErpShell";
import { apiFetch, formatNumberFa } from "@/lib/api";
import type { PrepressRecord, ToolingItem } from "@/lib/types";

type DesignTab = "ALL" | "UNDESIGNED" | "DESIGNED" | "LITHOGRAPHY";

const DESIGNERS = ["مهندس حسینی (سرپرست طراحی)", "خانم محمدی (طراح ارشد)", "آقای کریمی (لیتوگرافی)"];

function PrepressBoard() {
  const [queue, setQueue] = useState<PrepressRecord[]>([]);
  const [tooling, setTooling] = useState<ToolingItem[]>([]);
  const [msg, setMsg] = useState<{ text: string; err?: boolean } | null>(null);
  const [activeTab, setActiveTab] = useState<DesignTab>("ALL");
  const [activeTimerOrderId, setActiveTimerOrderId] = useState<string | null>(null);
  const [timersSec, setTimersSec] = useState<Record<string, number>>({});
  const [assignedDesigners, setAssignedDesigners] = useState<Record<string, string>>({});
  const [specModalRecord, setSpecModalRecord] = useState<PrepressRecord | null>(null);

  // تنظیمات API هوش مصنوعی و ربات بله
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [aiProvider, setAiProvider] = useState<"OPENAI" | "GOOGLE_AI_STUDIO">("OPENAI");
  const [openaiKeyInput, setOpenaiKeyInput] = useState("");
  const [googleKeyInput, setGoogleKeyInput] = useState("");
  const [baleTokenInput, setBaleTokenInput] = useState("");
  const [defaultOrderTakerChat, setDefaultOrderTakerChat] = useState("");
  const [integrationInfo, setIntegrationInfo] = useState<{
    has_openai_key: boolean;
    openai_key_preview?: string | null;
    has_google_ai_key: boolean;
    google_ai_key_preview?: string | null;
    has_bale_token: boolean;
    bale_token_preview?: string | null;
  } | null>(null);

  // مودال تولید طرح هوش مصنوعی
  const [aiModalRecord, setAiModalRecord] = useState<PrepressRecord | null>(null);
  const [aiCustomPrompt, setAiCustomPrompt] = useState("");
  const [aiInlineKey, setAiInlineKey] = useState("");
  const [generatingAi, setGeneratingAi] = useState(false);

  // مودال ارسال به بله و بازخورد
  const [baleModalRecord, setBaleModalRecord] = useState<PrepressRecord | null>(null);
  const [baleOrderTakerChat, setBaleOrderTakerChat] = useState("");
  const [baleCustomerChat, setBaleCustomerChat] = useState("");
  const [baleMessage, setBaleMessage] = useState("");
  const [sendingBale, setSendingBale] = useState(false);
  const [baleFeedbackOrderId, setBaleFeedbackOrderId] = useState<string | null>(null);
  const [baleFeedbackDecision, setBaleFeedbackDecision] = useState<"APPROVED" | "REVISION_REQUESTED">("REVISION_REQUESTED");
  const [baleFeedbackRole, setBaleFeedbackRole] = useState<"CUSTOMER" | "ORDER_TAKER">("CUSTOMER");
  const [baleFeedbackComment, setBaleFeedbackComment] = useState("");

  useEffect(() => {
    if (!activeTimerOrderId) return;
    const id = setInterval(() => {
      setTimersSec((prev) => ({
        ...prev,
        [activeTimerOrderId]: (prev[activeTimerOrderId] || 0) + 1,
      }));
    }, 1000);
    return () => clearInterval(id);
  }, [activeTimerOrderId]);

  function formatTimer(sec: number) {
    const mins = Math.floor(sec / 60);
    const rem = sec % 60;
    return `${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
  }

  const refresh = useCallback(async () => {
    try {
      const [q, t, integ] = await Promise.all([
        apiFetch<PrepressRecord[]>("/api/v1/internal/prepress/queue"),
        apiFetch<ToolingItem[]>("/api/v1/internal/master-data/tooling"),
        apiFetch<{
          ai_provider: "OPENAI" | "GOOGLE_AI_STUDIO";
          has_openai_key: boolean;
          openai_key_preview?: string | null;
          has_google_ai_key: boolean;
          google_ai_key_preview?: string | null;
          has_bale_token: boolean;
          bale_token_preview?: string | null;
          default_order_taker_chat_id: string;
        }>("/api/v1/internal/prepress/integrations").catch(() => null),
      ]);
      setQueue(q);
      setTooling(t);
      if (integ) {
        setAiProvider(integ.ai_provider);
        setDefaultOrderTakerChat(integ.default_order_taker_chat_id || "");
        setIntegrationInfo(integ);
      }
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا", err: true });
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function handleArtworkUpload(orderId: string, file: File | undefined) {
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      await apiFetch(`/api/v1/internal/prepress/orders/${orderId}/artwork`, {
        method: "POST",
        body: fd,
      });
      setMsg({ text: "فایل طراحی آپلود و آنالیز خودکار Pre-flight انجام شد." });
      await refresh();
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا", err: true });
    }
  }

  async function passPreflightAndPublish(orderId: string) {
    try {
      await apiFetch(`/api/v1/internal/prepress/orders/${orderId}/preflight`, {
        method: "PATCH",
        json: {
          preflight_status: "PASSED",
          cmyk_pantone_verified: true,
          pantone_codes: ["Pantone 485C", "CMYK"],
          trapping_ok: true,
          bleed_safe_margin_ok: true,
          eyemark_verified: true,
          eyemark_spec: "5x10mm Black Eye-Mark",
        },
      });
      const fd = new FormData();
      fd.append("proof_notes", "خطوط قالب، اورپرینت و محل فتوسل تایید شد.");
      await apiFetch(`/api/v1/internal/prepress/orders/${orderId}/proof-sheet`, {
        method: "POST",
        body: fd,
      });
      setMsg({ text: "پری‌فلایت تایید و شیت برای امضای مشتری منتشر شد." });
      await refresh();
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا", err: true });
    }
  }

  async function verifyToolingHealth(orderId: string) {
    try {
      await apiFetch(`/api/v1/internal/prepress/orders/${orderId}/tooling`, {
        method: "PATCH",
        json: {
          tooling_mode: "REPEAT_JOB",
          physical_health_verified: true,
          physical_health_notes: "سلامت فیزیکی سیلندر در انبار ابزار تایید شد.",
        },
      });
      setMsg({ text: "تایید سلامت فیزیکی ابزار ثبت شد." });
      await refresh();
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا", err: true });
    }
  }

  async function approvePrepressGate(orderId: string) {
    try {
      await apiFetch(`/api/v1/internal/prepress/orders/${orderId}/approve`, {
        method: "POST",
      });
      setMsg({ text: "گیت لیتوگرافی تایید شد؛ سفارش آماده صدور کارت تولید است." });
      await refresh();
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا", err: true });
    }
  }

  async function saveIntegrationSettings() {
    try {
      await apiFetch("/api/v1/internal/prepress/integrations", {
        method: "PATCH",
        json: {
          ai_provider: aiProvider,
          ...(openaiKeyInput.trim() ? { openai_api_key: openaiKeyInput.trim() } : {}),
          ...(googleKeyInput.trim() ? { google_ai_api_key: googleKeyInput.trim() } : {}),
          ...(baleTokenInput.trim() ? { bale_bot_token: baleTokenInput.trim() } : {}),
          default_order_taker_chat_id: defaultOrderTakerChat.trim(),
        },
      });
      setOpenaiKeyInput("");
      setGoogleKeyInput("");
      setBaleTokenInput("");
      setSettingsOpen(false);
      setMsg({ text: "تنظیمات API هوش مصنوعی و ربات بله ذخیره شد." });
      await refresh();
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا در ذخیره تنظیمات", err: true });
    }
  }

  async function handleGenerateAiConcept() {
    if (!aiModalRecord) return;
    setGeneratingAi(true);
    try {
      await apiFetch(`/api/v1/internal/prepress/orders/${aiModalRecord.order_id}/ai-concept`, {
        method: "POST",
        json: {
          provider: aiProvider,
          api_key: aiInlineKey.trim() || undefined,
          custom_prompt: aiCustomPrompt.trim() || undefined,
        },
      });
      setAiModalRecord(null);
      setAiCustomPrompt("");
      setAiInlineKey("");
      setMsg({ text: "طرح نمونه هوش مصنوعی بر اساس مشخصات سفارش تولید و در کارت طراحی ثبت شد." });
      await refresh();
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا در تولید طرح هوش مصنوعی", err: true });
    } finally {
      setGeneratingAi(false);
    }
  }

  async function handleSendToBale() {
    if (!baleModalRecord) return;
    setSendingBale(true);
    try {
      await apiFetch(`/api/v1/internal/prepress/orders/${baleModalRecord.order_id}/bale/send`, {
        method: "POST",
        json: {
          order_taker_chat_id: baleOrderTakerChat.trim() || defaultOrderTakerChat.trim() || undefined,
          customer_chat_id: baleCustomerChat.trim() || undefined,
          message: baleMessage.trim() || undefined,
          attach_ai_concept: true,
        },
      });
      setBaleModalRecord(null);
      setBaleMessage("");
      setMsg({ text: "طرح برای بازبینی و تایید نهایی به بله سفارش‌گیرنده و مشتری ارسال شد." });
      await refresh();
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا در ارسال به بله", err: true });
    } finally {
      setSendingBale(false);
    }
  }

  async function handleSyncBale(orderId: string) {
    try {
      await apiFetch(`/api/v1/internal/prepress/orders/${orderId}/bale/sync`, { method: "POST" });
      setMsg({ text: "پاسخ‌ها و تغییرات ثبت‌شده در بله همگام‌سازی شد." });
      await refresh();
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا در همگام‌سازی بله", err: true });
    }
  }

  async function handleSubmitBaleFeedback() {
    if (!baleFeedbackOrderId) return;
    try {
      await apiFetch(`/api/v1/internal/prepress/orders/${baleFeedbackOrderId}/bale/feedback`, {
        method: "POST",
        json: {
          decision: baleFeedbackDecision,
          sender_role: baleFeedbackRole,
          comment: baleFeedbackComment.trim(),
        },
      });
      setBaleFeedbackOrderId(null);
      setBaleFeedbackComment("");
      setMsg({ text: "بازخورد / تغییرات مشتری از بله در پنل طراح ثبت شد." });
      await refresh();
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا در ثبت بازخورد بله", err: true });
    }
  }

  const undesigned = queue.filter((q) => !q.artwork_filename);
  const designed = queue.filter((q) => Boolean(q.artwork_filename) && q.preflight_status !== "PASSED");
  const litho = queue.filter((q) => q.preflight_status === "PASSED");
  const displayedQueue =
    activeTab === "ALL"
      ? queue
      : activeTab === "UNDESIGNED"
      ? undesigned
      : activeTab === "DESIGNED"
      ? designed
      : litho;

  return (
    <div>
      {msg && <div className={`alert-banner ${msg.err ? "err" : "ok"}`}>{msg.text}</div>}

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10, marginBottom: 16 }}>
        <div className="tab-strip" style={{ marginBottom: 0 }}>
          <button type="button" className={`tab-btn ${activeTab === "ALL" ? "active" : ""}`} onClick={() => setActiveTab("ALL")}>
            جمع کارها ({formatNumberFa(queue.length)})
          </button>
          <button type="button" className={`tab-btn ${activeTab === "UNDESIGNED" ? "active" : ""}`} onClick={() => setActiveTab("UNDESIGNED")}>
            طراحی‌نشده ({formatNumberFa(undesigned.length)})
          </button>
          <button type="button" className={`tab-btn ${activeTab === "DESIGNED" ? "active" : ""}`} onClick={() => setActiveTab("DESIGNED")}>
            طراحی‌شده / آپلود طرح ({formatNumberFa(designed.length)})
          </button>
          <button type="button" className={`tab-btn ${activeTab === "LITHOGRAPHY" ? "active" : ""}`} onClick={() => setActiveTab("LITHOGRAPHY")}>
            لیتوگرافی و کلیشه ({formatNumberFa(litho.length)})
          </button>
        </div>

        <button type="button" className="btn outline sm" onClick={() => setSettingsOpen(true)}>
          <Settings size={14} /> تنظیمات API هوش مصنوعی (ChatGPT / AI Studio) و بله
        </button>
      </div>

      <div className="card featured" style={{ marginBottom: 18 }}>
        <h3>
          <Layers size={16} color="var(--lapis)" /> داشبورد طراحی، تایمر KPI و لیتوگرافی
        </h3>
        {displayedQueue.length === 0 ? (
          <p style={{ color: "var(--muted)", margin: 0 }}>موردی در این کارتابل وجود ندارد.</p>
        ) : (
          displayedQueue.map((q) => {
            const elapsed = timersSec[q.order_id] || 0;
            const isRunning = activeTimerOrderId === q.order_id;
            const spec = q.order_spec_no_price || {};
            return (
            <div key={q.id} className="sub-panel" style={{ marginBottom: 12 }}>
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
                  <span>
                    سفارش: <code>{q.order_number || q.order_id.slice(0, 8)}</code>
                  </span>
                  {q.product_title && <strong style={{ fontSize: 13.5 }}>{q.product_title}</strong>}
                  {q.customer_name && <span className="badge neutral">مشتری: {q.customer_name}</span>}
                  {q.quantity_labels && <span className="badge info num">تیراژ: {formatNumberFa(q.quantity_labels)}</span>}
                  <span className={`badge ${elapsed > 2700 ? "warn" : "info"}`}>
                    <Clock size={12} /> تایمر KPI: {formatTimer(elapsed)} / ۴۵:۰۰
                  </span>
                  <button
                    type="button"
                    className={`btn sm ${isRunning ? "warn" : "outline"}`}
                    onClick={() => setActiveTimerOrderId(isRunning ? null : q.order_id)}
                  >
                    {isRunning ? <><Pause size={12} /> توقف</> : <><Play size={12} /> شروع طراحی</>}
                  </button>
                  <button
                    type="button"
                    className="btn sm"
                    style={{ background: "var(--lapis)", color: "#fff" }}
                    onClick={() => setSpecModalRecord(q)}
                  >
                    <Eye size={13} /> فرم سفارش (بدون قیمت)
                  </button>
                </div>
                <div className="row">
                  <span className={`badge ${q.preflight_status === "PASSED" ? "ok" : "warn"}`}>
                    کنترل فایل: {q.preflight_status === "PASSED" ? "تایید" : "در انتظار"}
                  </span>
                  <span className={`badge ${q.physical_health_verified ? "ok" : "neutral"}`}>
                    سلامت کلیشه/قالب: {q.physical_health_verified ? "تایید" : "در انتظار"}
                  </span>
                </div>
              </div>
              <div style={{ color: "var(--ink-2)", fontSize: 12, marginBottom: 10, display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center" }}>
                <span>
                  فایل طراحی: <b>{q.artwork_filename || "آپلود نشده"}</b>
                </span>
                <span>
                  امضای مشتری: <b>{q.customer_signer_name || "در انتظار امضای مشتری"}</b>
                </span>
                <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                  طراح مسئول:
                  <select
                    value={assignedDesigners[q.order_id] || DESIGNERS[0]}
                    onChange={(e) =>
                      setAssignedDesigners((prev) => ({ ...prev, [q.order_id]: e.target.value }))
                    }
                    style={{ width: "auto", minHeight: 30, padding: "3px 28px 3px 8px", fontSize: 11.5 }}
                  >
                    {DESIGNERS.map((d) => (
                      <option key={d} value={d}>{d}</option>
                    ))}
                  </select>
                </span>
              </div>
              <div className="row" style={{ gap: 6, flexWrap: "wrap" }}>
                <button
                  type="button"
                  className="btn sm"
                  style={{ background: "linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%)", color: "#fff" }}
                  onClick={() => {
                    setAiModalRecord(q);
                    setAiCustomPrompt("");
                  }}
                >
                  <Sparkles size={13} /> تولید طرح نمونه با هوش مصنوعی
                </button>
                <button
                  type="button"
                  className="btn sm"
                  style={{ background: "#0d9488", color: "#fff" }}
                  onClick={() => {
                    setBaleModalRecord(q);
                    setBaleOrderTakerChat(defaultOrderTakerChat);
                  }}
                >
                  <Send size={13} /> ارسال به بله (سفارش‌گیرنده و مشتری)
                </button>
                <label className="btn outline sm" style={{ cursor: "pointer", margin: 0 }}>
                  <FileUp size={13} /> آپلود فایل PDF/PNG
                  <input
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg"
                    style={{ display: "none" }}
                    onChange={(e) => void handleArtworkUpload(q.order_id, e.target.files?.[0])}
                  />
                </label>
                <button
                  type="button"
                  className="btn outline sm"
                  onClick={() => void passPreflightAndPublish(q.order_id)}
                >
                  تایید فنی + انتشار شیت مشتری
                </button>
                <button
                  type="button"
                  className="btn outline sm"
                  onClick={() => void verifyToolingHealth(q.order_id)}
                >
                  تایید سلامت فیزیکی سیلندر
                </button>
                <button
                  type="button"
                  className="btn success sm"
                  onClick={() => void approvePrepressGate(q.order_id)}
                >
                  <CheckCircle2 size={13} /> تایید نهایی گیت لیتوگرافی
                </button>
              </div>

              {/* نمایش طرح نمونه هوش مصنوعی و وضعیت بازبینی در بله */}
              {(() => {
                const rep = (q.preflight_report_json || {}) as Record<string, any>;
                const aiConcept = rep.ai_concept as Record<string, any> | undefined;
                const baleReview = rep.bale_review as Record<string, any> | undefined;
                if (!aiConcept && !baleReview) return null;
                return (
                  <div
                    style={{
                      marginTop: 10,
                      paddingTop: 10,
                      borderTop: "1px dashed #cbd5e1",
                      display: "grid",
                      gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))",
                      gap: 12,
                    }}
                  >
                    {aiConcept && (
                      <div style={{ background: "#f5f3ff", border: "1px solid #ddd6fe", borderRadius: 10, padding: 10 }}>
                        <div style={{ fontSize: 12, fontWeight: 800, color: "#5b21b6", marginBottom: 6 }}>
                          <Sparkles size={13} /> طرح نمونه هوش مصنوعی ({aiConcept.model_used || aiConcept.provider})
                        </div>
                        {aiConcept.image_data_url && (
                          <img
                            src={String(aiConcept.image_data_url)}
                            alt="AI Label Concept"
                            style={{ width: "100%", maxHeight: 220, objectFit: "contain", borderRadius: 8, background: "#fff" }}
                          />
                        )}
                      </div>
                    )}

                    {baleReview && (
                      <div style={{ background: "#f0fdfa", border: "1px solid #99f6e4", borderRadius: 10, padding: 10 }}>
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, marginBottom: 6, flexWrap: "wrap" }}>
                          <strong style={{ fontSize: 12, color: "#0f766e", display: "flex", alignItems: "center", gap: 4 }}>
                            <MessageCircle size={13} /> بازبینی در پیام‌رسان بله
                          </strong>
                          <span
                            className={`badge ${
                              baleReview.status === "APPROVED"
                                ? "ok"
                                : baleReview.status === "REVISION_REQUESTED"
                                ? "err"
                                : "info"
                            }`}
                          >
                            {baleReview.status === "APPROVED"
                              ? "تایید نهایی شد"
                              : baleReview.status === "REVISION_REQUESTED"
                              ? "نیاز به اصلاح"
                              : "ارسال شده برای بررسی"}
                          </span>
                        </div>
                        {baleReview.latest_comment && (
                          <div style={{ fontSize: 12, color: "#1e293b", marginBottom: 6, background: "#fff", padding: "6px 8px", borderRadius: 6, border: "1px solid #e2e8f0" }}>
                            <b>آخرین پیام ({baleReview.latest_sender_role === "ORDER_TAKER" ? "سفارش‌گیرنده" : "مشتری"}):</b>{" "}
                            {baleReview.latest_comment}
                          </div>
                        )}
                        {Array.isArray(baleReview.feedback_history) && baleReview.feedback_history.length > 0 && (
                          <div style={{ fontSize: 11, color: "var(--muted)", marginBottom: 6 }}>
                            تعداد بازخوردها: {formatNumberFa(baleReview.feedback_history.length)} مورد
                          </div>
                        )}
                        <div className="row" style={{ gap: 6 }}>
                          {integrationInfo?.has_bale_token && (
                            <button type="button" className="btn outline sm" onClick={() => void handleSyncBale(q.order_id)}>
                              <RefreshCw size={12} /> همگام‌سازی بله
                            </button>
                          )}
                          <button
                            type="button"
                            className="btn outline sm"
                            onClick={() => setBaleFeedbackOrderId(q.order_id)}
                          >
                            ثبت پاسخ / تغییرات بله
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })()}
            </div>
            );
          })
        )}
      </div>

      <div className="card">
        <h3>
          <Wrench size={16} color="var(--turquoise)" /> انبار کلیشه، سیلندر و قالب (پایش عمر ۸۰۰ هزار متری)
        </h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>کد ابزار</th>
                <th>عنوان ابزار</th>
                <th>قفسه آرشیو</th>
                <th>کارکرد و پیشرفت عمر مفید</th>
                <th>وضعیت سلامت</th>
              </tr>
            </thead>
            <tbody>
              {tooling.map((t) => {
                const pct = Math.min(100, Number(t.usage_pct) || 0);
                return (
                  <tr key={t.id}>
                    <td>
                      <code>{t.code}</code>
                    </td>
                    <td>
                      <b>{t.name}</b>
                    </td>
                    <td>{t.shelf_location || "-"}</td>
                    <td style={{ minWidth: 210 }}>
                      <div style={{ fontSize: 11.5, marginBottom: 4 }}>
                        {t.used_meters} / {t.rated_life_meters} m (<b>{t.usage_pct}%</b>)
                      </div>
                      <div className="meter-track">
                        <div
                          className={`meter-fill ${t.lifecycle_alert_triggered ? "warn" : ""}`}
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </td>
                    <td>
                      <span className={`badge ${t.lifecycle_alert_triggered ? "warn" : "ok"}`}>
                        {t.lifecycle_alert_triggered && <ShieldAlert size={11} />}
                        {t.health_status}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {specModalRecord && (
        <div className="modal-backdrop" onClick={() => setSpecModalRecord(null)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 680 }}>
            <div className="modal-header">
              <div>
                <h3 style={{ margin: 0 }}>
                  فرم سفارش فنی و طراحی (بدون قیمت) — {specModalRecord.order_number || specModalRecord.order_id.slice(0, 8)}
                </h3>
                <p style={{ margin: "4px 0 0", fontSize: "0.82rem", color: "var(--muted)" }}>
                  تایید شده توسط مدیرعامل • فقط مشخصات فنی و چاپی (مبالغ مالی نمایش داده نمی‌شود)
                </p>
              </div>
              <button type="button" className="btn ghost" onClick={() => setSpecModalRecord(null)}>
                <X size={16} />
              </button>
            </div>
            <div className="modal-body" style={{ display: "grid", gap: 10 }}>
              {(() => {
                const s = specModalRecord.order_spec_no_price || {};
                const rows: [string, string][] = [
                  ["مشتری / شرکت", specModalRecord.customer_name || String(s.customer_name || "-")],
                  ["عنوان محصول / کار", specModalRecord.product_title || String(s.product_title || "-")],
                  ["کد کالا مشتری", String(s.customer_item_code || "-")],
                  ["نوع محصول", String(s.product_category || "رول چاپدار")],
                  ["حالت سفارش", String(s.order_mode || "جدید")],
                  ["تیراژ کل", specModalRecord.quantity_labels ? `${formatNumberFa(specModalRecord.quantity_labels)} عدد` : "-"],
                  ["ابعاد (طول سیلندر × عرض کاغذ)", `${s.cylinder_length_mm ?? "-"} × ${s.paper_width_mm ?? "-"} mm`],
                  ["فاصله مابین (طول × عرض)", `${s.gap_cylinder_length_mm ?? "-"} × ${s.gap_paper_width_mm ?? "-"} mm`],
                  ["تعداد در دور × عرض", `${s.imposition_around ?? "-"} دور × ${s.imposition_across ?? "-"} عرض`],
                  ["عرض رول مصرفی", s.allocated_paper_width_mm ? `${s.allocated_paper_width_mm} mm` : "-"],
                  ["دستگاه و سیلندر پیشنهادی", `${s.assigned_machine || "-"} | ${s.selected_cylinder || "-"}`],
                  ["متریال / کاغذ", `${s.material_type || "-"} (زیره: ${s.liner_type || "-"} / چسب: ${s.adhesive_type || "-"})`],
                  ["لمینت / سلفون", String(s.lamination_type || "ندارد")],
                  ["طلاکوب (فویل)", `${s.foil_type || "ندارد"} ${s.foil_color ? `(${s.foil_color})` : ""}`],
                  ["یووی (UV)", String(s.uv_type || "ندارد")],
                  ["رنگ و استاندارد رنگ", String(s.color_match_reference || "-")],
                  ["تعداد لیبل در هر رول", String(s.labels_per_roll ?? "-")],
                  ["قطر بوبین", s.bobbin_size_mm ? `${s.bobbin_size_mm} mm` : "-"],
                  ["طراحی ارسالی مشتری", s.artwork_sent_by_customer ? "بله (فایل ارسال شده)" : "خیر (طراحی توسط مجموعه)"],
                  ["زمان تحویل", String(s.delivery_time_text || "-")],
                  ["توضیحات سفارش‌گیرنده", String(s.management_notes || "-")],
                ];
                return (
                  <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 8 }}>
                    {rows.map(([k, v]) => (
                      <div
                        key={k}
                        style={{
                          padding: "8px 10px",
                          background: "#f8fafc",
                          border: "1px solid #e2e8f0",
                          borderRadius: 8,
                          fontSize: 12.5,
                        }}
                      >
                        <div style={{ color: "var(--muted)", fontSize: 11 }}>{k}</div>
                        <div style={{ fontWeight: 700, color: "var(--ink)" }}>{v}</div>
                      </div>
                    ))}
                  </div>
                );
              })()}
            </div>
            <div className="modal-footer">
              <button type="button" className="btn" onClick={() => setSpecModalRecord(null)}>
                بستن
              </button>
            </div>
          </div>
        </div>
      )}

      {/* مودال تنظیمات API هوش مصنوعی و ربات بله */}
      {settingsOpen && (
        <div className="modal-backdrop" onClick={() => setSettingsOpen(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 560 }}>
            <div className="modal-header">
              <div>
                <h3 style={{ margin: 0 }}>تنظیمات API طراحی هوش مصنوعی و پیام‌رسان بله</h3>
                <p style={{ margin: "4px 0 0", fontSize: "0.82rem", color: "var(--muted)" }}>
                  کلیدهای API ذخیره می‌شوند تا طراح با یک کلیک طرح نمونه بسازد و به بله ارسال کند.
                </p>
              </div>
              <button type="button" className="btn ghost" onClick={() => setSettingsOpen(false)}>
                <X size={16} />
              </button>
            </div>
            <div className="modal-body" style={{ display: "grid", gap: 12 }}>
              <div>
                <label>سرویس پیش‌فرض تولید طرح هوش مصنوعی:</label>
                <select
                  value={aiProvider}
                  onChange={(e) => setAiProvider(e.target.value as "OPENAI" | "GOOGLE_AI_STUDIO")}
                >
                  <option value="OPENAI">ChatGPT / OpenAI (GPT Image / DALL-E 3)</option>
                  <option value="GOOGLE_AI_STUDIO">Google AI Studio (Imagen 3 / Gemini 2.0)</option>
                </select>
              </div>
              <div>
                <label>
                  کلید API ChatGPT (OpenAI){" "}
                  {integrationInfo?.has_openai_key && (
                    <span className="badge ok">ثبت شده ({integrationInfo.openai_key_preview})</span>
                  )}
                </label>
                <input
                  type="password"
                  dir="ltr"
                  value={openaiKeyInput}
                  onChange={(e) => setOpenaiKeyInput(e.target.value)}
                  placeholder="sk-..."
                />
              </div>
              <div>
                <label>
                  کلید API Google AI Studio{" "}
                  {integrationInfo?.has_google_ai_key && (
                    <span className="badge ok">ثبت شده ({integrationInfo.google_ai_key_preview})</span>
                  )}
                </label>
                <input
                  type="password"
                  dir="ltr"
                  value={googleKeyInput}
                  onChange={(e) => setGoogleKeyInput(e.target.value)}
                  placeholder="AIza..."
                />
              </div>
              <div className="form-grid-2">
                <div>
                  <label>
                    توکن ربات بله (Bale Bot Token){" "}
                    {integrationInfo?.has_bale_token && (
                      <span className="badge ok">ثبت شده</span>
                    )}
                  </label>
                  <input
                    type="password"
                    dir="ltr"
                    value={baleTokenInput}
                    onChange={(e) => setBaleTokenInput(e.target.value)}
                    placeholder="123456:ABC..."
                  />
                </div>
                <div>
                  <label>شناسه چت پیش‌فرض سفارش‌گیرنده در بله:</label>
                  <input
                    dir="ltr"
                    value={defaultOrderTakerChat}
                    onChange={(e) => setDefaultOrderTakerChat(e.target.value)}
                    placeholder="مثلاً: 123456789"
                  />
                </div>
              </div>
            </div>
            <div className="modal-footer">
              <button type="button" className="btn ghost" onClick={() => setSettingsOpen(false)}>
                انصراف
              </button>
              <button type="button" className="btn success" onClick={() => void saveIntegrationSettings()}>
                <CheckCircle2 size={15} /> ذخیره تنظیمات
              </button>
            </div>
          </div>
        </div>
      )}

      {/* مودال تولید طرح نمونه با هوش مصنوعی */}
      {aiModalRecord && (
        <div className="modal-backdrop" onClick={() => setAiModalRecord(null)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 540 }}>
            <div className="modal-header">
              <div>
                <h3 style={{ margin: 0, display: "flex", alignItems: "center", gap: 6 }}>
                  <Sparkles size={18} /> تولید طرح نمونه هوش مصنوعی — {aiModalRecord.order_number || aiModalRecord.order_id.slice(0, 8)}
                </h3>
                <p style={{ margin: "4px 0 0", fontSize: "0.82rem", color: "var(--muted)" }}>
                  مشخصات سفارش ({aiModalRecord.product_title}) به‌صورت خودکار به مدل هوش مصنوعی ارسال می‌شود.
                </p>
              </div>
              <button type="button" className="btn ghost" onClick={() => setAiModalRecord(null)}>
                <X size={16} />
              </button>
            </div>
            <div className="modal-body" style={{ display: "grid", gap: 12 }}>
              <div>
                <label>انتخاب موتور هوش مصنوعی:</label>
                <select
                  value={aiProvider}
                  onChange={(e) => setAiProvider(e.target.value as "OPENAI" | "GOOGLE_AI_STUDIO")}
                >
                  <option value="OPENAI">ChatGPT / OpenAI</option>
                  <option value="GOOGLE_AI_STUDIO">Google AI Studio (Gemini / Imagen)</option>
                </select>
              </div>
              <div>
                <label>کلید API (اختیاری — در صورت خالی بودن از کلید ذخیره‌شده استفاده می‌شود):</label>
                <input
                  type="password"
                  dir="ltr"
                  value={aiInlineKey}
                  onChange={(e) => setAiInlineKey(e.target.value)}
                  placeholder={aiProvider === "OPENAI" ? "sk-..." : "AIza..."}
                />
              </div>
              <div>
                <label>توضیحات تکمیلی طراح برای هوش مصنوعی (سبک، رنگ، المان‌ها):</label>
                <textarea
                  rows={3}
                  value={aiCustomPrompt}
                  onChange={(e) => setAiCustomPrompt(e.target.value)}
                  placeholder="مثلاً: طراحی مینیمال با پس‌زمینه سفید، فویل طلایی روی لوگو و فضای بارکد در پایین لیبل..."
                />
              </div>
            </div>
            <div className="modal-footer">
              <button type="button" className="btn ghost" onClick={() => setAiModalRecord(null)}>
                انصراف
              </button>
              <button
                type="button"
                className="btn success"
                disabled={generatingAi}
                onClick={() => void handleGenerateAiConcept()}
              >
                <Sparkles size={15} /> {generatingAi ? "در حال تولید طرح..." : "تولید طرح نمونه"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* مودال ارسال طرح به بله سفارش‌گیرنده و مشتری */}
      {baleModalRecord && (
        <div className="modal-backdrop" onClick={() => setBaleModalRecord(null)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 540 }}>
            <div className="modal-header">
              <div>
                <h3 style={{ margin: 0, display: "flex", alignItems: "center", gap: 6 }}>
                  <Send size={17} /> ارسال طرح نهایی به بله — {baleModalRecord.order_number || baleModalRecord.order_id.slice(0, 8)}
                </h3>
                <p style={{ margin: "4px 0 0", fontSize: "0.82rem", color: "var(--muted)" }}>
                  طرح همراه با دکمه‌های «تایید نهایی» و «رد و ارسال تغییرات» به بله ارسال می‌شود.
                </p>
              </div>
              <button type="button" className="btn ghost" onClick={() => setBaleModalRecord(null)}>
                <X size={16} />
              </button>
            </div>
            <div className="modal-body" style={{ display: "grid", gap: 12 }}>
              <div className="form-grid-2">
                <div>
                  <label>شناسه چت بله سفارش‌گیرنده:</label>
                  <input
                    dir="ltr"
                    value={baleOrderTakerChat}
                    onChange={(e) => setBaleOrderTakerChat(e.target.value)}
                    placeholder="مثلاً: 123456789"
                  />
                </div>
                <div>
                  <label>شناسه چت بله مشتری:</label>
                  <input
                    dir="ltr"
                    value={baleCustomerChat}
                    onChange={(e) => setBaleCustomerChat(e.target.value)}
                    placeholder="مثلاً: 987654321"
                  />
                </div>
              </div>
              <div>
                <label>پیام همراه طرح:</label>
                <textarea
                  rows={3}
                  value={baleMessage}
                  onChange={(e) => setBaleMessage(e.target.value)}
                  placeholder="لطفاً طرح پیوست‌شده را از نظر متن، رنگ و ابعاد بررسی و تایید فرمایید."
                />
              </div>
            </div>
            <div className="modal-footer">
              <button type="button" className="btn ghost" onClick={() => setBaleModalRecord(null)}>
                انصراف
              </button>
              <button type="button" className="btn success" disabled={sendingBale} onClick={() => void handleSendToBale()}>
                <Send size={15} /> {sendingBale ? "در حال ارسال..." : "ارسال به بله"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* مودال ثبت بازخورد / تغییرات ارسالی از بله */}
      {baleFeedbackOrderId && (
        <div className="modal-backdrop" onClick={() => setBaleFeedbackOrderId(null)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 480 }}>
            <div className="modal-header">
              <h3 style={{ margin: 0 }}>ثبت پاسخ / تغییرات ارسالی از بله</h3>
              <button type="button" className="btn ghost" onClick={() => setBaleFeedbackOrderId(null)}>
                <X size={16} />
              </button>
            </div>
            <div className="modal-body" style={{ display: "grid", gap: 12 }}>
              <div className="form-grid-2">
                <div>
                  <label>فرستنده در بله:</label>
                  <select
                    value={baleFeedbackRole}
                    onChange={(e) => setBaleFeedbackRole(e.target.value as "CUSTOMER" | "ORDER_TAKER")}
                  >
                    <option value="CUSTOMER">مشتری</option>
                    <option value="ORDER_TAKER">سفارش‌گیرنده</option>
                  </select>
                </div>
                <div>
                  <label>نتیجه بازبینی:</label>
                  <select
                    value={baleFeedbackDecision}
                    onChange={(e) => setBaleFeedbackDecision(e.target.value as "APPROVED" | "REVISION_REQUESTED")}
                  >
                    <option value="REVISION_REQUESTED">رد و درخواست تغییرات</option>
                    <option value="APPROVED">تایید نهایی طرح</option>
                  </select>
                </div>
              </div>
              <div>
                <label>متن تغییرات / نظر مشتری:</label>
                <textarea
                  rows={3}
                  value={baleFeedbackComment}
                  onChange={(e) => setBaleFeedbackComment(e.target.value)}
                  placeholder="مثلاً: فونت عنوان بزرگ‌تر شود و رنگ لوگو کمی پررنگ‌تر شود..."
                />
              </div>
            </div>
            <div className="modal-footer">
              <button type="button" className="btn ghost" onClick={() => setBaleFeedbackOrderId(null)}>
                انصراف
              </button>
              <button type="button" className="btn success" onClick={() => void handleSubmitBaleFeedback()}>
                <CheckCircle2 size={15} /> ثبت در پنل طراح
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function PrepressPage() {
  return (
    <ErpShell
      title="لیتوگرافی، پیش از چاپ (Pre-Press) و انبار ابزار"
      subtitle="آنالیز خودکار فایل‌های چاپی، انتشار شیت تاییدیه و پایش خودکار متراژ عمر سیلندر/کلیشه"
    >
      {() => <PrepressBoard />}
    </ErpShell>
  );
}

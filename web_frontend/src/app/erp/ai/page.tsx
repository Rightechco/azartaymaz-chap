"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertOctagon,
  AlertTriangle,
  Bot,
  CheckCircle2,
  ChevronLeft,
  Cpu,
  HelpCircle,
  Info,
  Lightbulb,
  Maximize2,
  RefreshCw,
  Send,
  Sparkles,
  User,
  Wrench,
  Zap,
} from "lucide-react";
import { ErpShell } from "@/components/ErpShell";
import { apiFetch, formatNumberFa } from "@/lib/api";
import type {
  AIChatMessage,
  AIChatResponse,
  ExecutiveBriefResponse,
  FactoryAnomalyItem,
} from "@/lib/types";

interface ChatBubble {
  id: string;
  role: "user" | "assistant";
  content: string;
  intent?: string;
  metricsSnapshot?: Record<string, unknown>;
  suggestedPrompts?: string[];
  timestamp: string;
}

const QUICK_PROMPTS = [
  "تحلیل راندمان OEE و بیشترین علل توقفات",
  "کدام رول‌های ته‌مانده در انبار قابل استفاده هستند؟",
  "تحلیل بهای تمام شده واقعی سفارش‌ها و انحرافات سودآوری",
  "وضعیت اعتبار مشتریان و چک‌های صیادی برگشتی",
  "وضعیت استهلاک کلیشه و سیلندرهای هلیوگراور",
  "خلاصه ۳۶۰ درجه وضعیت کلی کارخانه",
];

function IndustrialAICopilotHub() {
  const [activeTab, setActiveTab] = useState<"chat" | "anomalies" | "roadmap">("chat");
  const [brief, setBrief] = useState<ExecutiveBriefResponse | null>(null);
  const [anomalies, setAnomalies] = useState<FactoryAnomalyItem[]>([]);
  const [anomalyFilter, setAnomalyFilter] = useState<string>("ALL");
  const [severityFilter, setSeverityFilter] = useState<string>("ALL");

  const [messages, setMessages] = useState<ChatBubble[]>([]);
  const [inputText, setInputText] = useState("");
  const [sending, setSending] = useState(false);
  const [loadingBrief, setLoadingBrief] = useState(true);
  const [notice, setNotice] = useState<{ text: string; err?: boolean } | null>(null);

  const chatBottomRef = useRef<HTMLDivElement>(null);

  const loadExecutiveData = useCallback(async () => {
    try {
      setLoadingBrief(true);
      const [briefRes, anomaliesRes] = await Promise.all([
        apiFetch<ExecutiveBriefResponse>("/api/v1/internal/ai/executive-brief"),
        apiFetch<FactoryAnomalyItem[]>("/api/v1/internal/ai/diagnostics/anomalies"),
      ]);
      setBrief(briefRes);
      setAnomalies(anomaliesRes);

      // Add default welcome greeting if messages are empty
      setMessages((prev) => {
        if (prev.length > 0) return prev;
        return [
          {
            id: "welcome-1",
            role: "assistant",
            content: `### سلام! من دستیار هوش مصنوعی صنعتی البرز هستم 🤖\n\nامروز **امتیاز سلامت عملیاتی کارخانه ${formatNumberFa(
              briefRes.factory_health_score
            )} از ۱۰۰** برآورد شده است.\n\n> **وضعیت کلی:** ${briefRes.status_headline_fa}\n\n- **متراژ کل تولید مفید:** \`${formatNumberFa(
              briefRes.oee_summary.total_produced_meters ?? "0"
            )} متر\`\n- **نرخ ضایعات ثبت‌شده:** \`${formatNumberFa(
              briefRes.oee_summary.scrap_rate_pct ?? "0"
            )}٪\`\n- **توقفات کارگاهی:** \`${formatNumberFa(
              briefRes.oee_summary.total_downtime_minutes ?? 0
            )} دقیقه\`\n- **ناهنجاری‌های فعال:** \`${formatNumberFa(
              anomaliesRes.length
            )} مورد\`\n\nمی‌توانید هر سوالی درباره *راندمان OEE، تخصیص رول‌های ته‌مانده، بهای تمام‌شده، یا چک‌های صیادی* بپرسید.`,
            intent: "EXECUTIVE_OVERVIEW",
            suggestedPrompts: briefRes.strategic_recommendations_fa.slice(0, 3),
            timestamp: new Date().toLocaleTimeString("fa-IR", { hour: "2-digit", minute: "2-digit" }),
          },
        ];
      });
    } catch (e) {
      setNotice({
        text: e instanceof Error ? e.message : "خطا در برقراری ارتباط با هسته هوش مصنوعی کارخانه",
        err: true,
      });
    } finally {
      setLoadingBrief(false);
    }
  }, []);

  useEffect(() => {
    void loadExecutiveData();
  }, [loadExecutiveData]);

  useEffect(() => {
    if (activeTab === "chat") {
      chatBottomRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, activeTab]);

  async function handleSendMessage(textToSend?: string) {
    const text = (textToSend || inputText).trim();
    if (!text || sending) return;

    const userBubble: ChatBubble = {
      id: `user-${Date.now()}`,
      role: "user",
      content: text,
      timestamp: new Date().toLocaleTimeString("fa-IR", { hour: "2-digit", minute: "2-digit" }),
    };

    setMessages((prev) => [...prev, userBubble]);
    setInputText("");
    setSending(true);
    setNotice(null);

    try {
      const historyPayload: AIChatMessage[] = messages.slice(-4).map((m) => ({
        role: m.role,
        content: m.content,
      }));

      const res = await apiFetch<AIChatResponse>("/api/v1/internal/ai/chat", {
        method: "POST",
        body: JSON.stringify({
          message: text,
          conversation_history: historyPayload,
        }),
      });

      const assistantBubble: ChatBubble = {
        id: `assistant-${Date.now()}`,
        role: "assistant",
        content: res.reply_fa,
        intent: res.intent,
        metricsSnapshot: res.metrics_snapshot,
        suggestedPrompts: res.suggested_prompts,
        timestamp: new Date().toLocaleTimeString("fa-IR", { hour: "2-digit", minute: "2-digit" }),
      };

      setMessages((prev) => [...prev, assistantBubble]);
    } catch (e) {
      const errBubble: ChatBubble = {
        id: `err-${Date.now()}`,
        role: "assistant",
        content: `❌ خطا در پردازش استنتاج صنعتی: ${
          e instanceof Error ? e.message : "خطای نامشخص رخ داد."
        }`,
        timestamp: new Date().toLocaleTimeString("fa-IR", { hour: "2-digit", minute: "2-digit" }),
      };
      setMessages((prev) => [...prev, errBubble]);
    } finally {
      setSending(false);
    }
  }

  // Filtered anomalies
  const filteredAnomalies = anomalies.filter((a) => {
    if (anomalyFilter !== "ALL" && a.category !== anomalyFilter) return false;
    if (severityFilter !== "ALL" && a.severity !== severityFilter) return false;
    return true;
  });

  // Severity color helpers
  function getSeverityColor(sev: string) {
    switch (sev) {
      case "CRITICAL":
        return {
          bg: "var(--danger-soft)",
          border: "var(--danger-border)",
          text: "var(--danger)",
          label: "بحرانی (نیازمند مداخله فوری)",
        };
      case "WARNING":
        return {
          bg: "var(--warn-soft)",
          border: "var(--warn-border)",
          text: "var(--warn)",
          label: "هشدار عملیاتی",
        };
      default:
        return {
          bg: "var(--turquoise-soft)",
          border: "var(--turquoise-border)",
          text: "var(--turquoise)",
          label: "اطلاع سیستمی",
        };
    }
  }

  function getCategoryLabel(cat: string) {
    switch (cat) {
      case "MAINTENANCE":
        return "نگهداری و ابزار";
      case "QUALITY":
        return "کیفیت و آزمایشگاه";
      case "FINANCIAL":
        return "حسابداری و اعتبار";
      case "INVENTORY":
        return "انبار و مواد اولیه";
      case "SCHEDULE":
        return "برنامه‌ریزی تولید";
      default:
        return cat;
    }
  }

  // Simple markdown renderer for Persian responses
  function renderMarkdown(content: string) {
    const lines = content.split("\n");
    return lines.map((line, idx) => {
      if (line.startsWith("### ")) {
        return (
          <h4
            key={idx}
            style={{
              fontSize: "1.05rem",
              fontWeight: 800,
              color: "var(--ink)",
              margin: "12px 0 6px 0",
            }}
          >
            {line.replace("### ", "")}
          </h4>
        );
      }
      if (line.startsWith("#### ")) {
        return (
          <h5
            key={idx}
            style={{
              fontSize: "0.95rem",
              fontWeight: 700,
              color: "var(--ink-2)",
              margin: "10px 0 4px 0",
            }}
          >
            {line.replace("#### ", "")}
          </h5>
        );
      }
      if (line.startsWith("> ")) {
        return (
          <blockquote
            key={idx}
            style={{
              margin: "8px 0",
              padding: "8px 14px",
              background: "var(--lapis-soft)",
              borderRight: "4px solid var(--lapis)",
              borderRadius: "var(--radius-sm)",
              fontSize: "0.88rem",
              color: "var(--ink-2)",
              fontWeight: 600,
            }}
          >
            {line.replace("> ", "")}
          </blockquote>
        );
      }
      if (line.startsWith("- ")) {
        const text = line.replace("- ", "");
        return (
          <li
            key={idx}
            style={{
              margin: "3px 0",
              fontSize: "0.88rem",
              color: "var(--ink-2)",
              listStyleType: "disc",
              marginRight: "18px",
            }}
          >
            {renderBoldAndCode(text)}
          </li>
        );
      }
      if (/^\d+\.\s/.test(line)) {
        return (
          <div
            key={idx}
            style={{
              margin: "4px 0",
              fontSize: "0.88rem",
              color: "var(--ink-2)",
            }}
          >
            {renderBoldAndCode(line)}
          </div>
        );
      }
      if (line.startsWith("|")) {
        return (
          <div
            key={idx}
            style={{
              fontFamily: "monospace",
              fontSize: "0.82rem",
              padding: "2px 6px",
              background: "rgba(15,23,42,0.03)",
              borderBottom: "1px solid var(--border)",
              color: "var(--ink-2)",
              direction: "rtl",
            }}
          >
            {line}
          </div>
        );
      }
      if (line.trim() === "") {
        return <div key={idx} style={{ height: "6px" }} />;
      }
      return (
        <p
          key={idx}
          style={{
            margin: "4px 0",
            fontSize: "0.9rem",
            lineHeight: 1.65,
            color: "var(--ink)",
          }}
        >
          {renderBoldAndCode(line)}
        </p>
      );
    });
  }

  function renderBoldAndCode(text: string) {
    const parts = text.split(/(\*\*.*?\*\*|`.*?`)/g);
    return parts.map((part, i) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        return (
          <strong key={i} style={{ color: "var(--ink)", fontWeight: 700 }}>
            {part.slice(2, -2)}
          </strong>
        );
      }
      if (part.startsWith("`") && part.endsWith("`")) {
        return (
          <code
            key={i}
            style={{
              background: "var(--surface-muted)",
              color: "var(--lapis)",
              padding: "1px 6px",
              borderRadius: "4px",
              fontSize: "0.84rem",
              fontFamily: "monospace",
              fontWeight: 600,
            }}
          >
            {part.slice(1, -1)}
          </code>
        );
      }
      return part;
    });
  }

  return (
    <>
      {notice && (
        <div className={`alert-banner ${notice.err ? "err" : "ok"}`}>
          {notice.text}
        </div>
      )}

      {/* 360° Health Banner (2026 Light Persian Glassmorphism) */}
      <div
        style={{
          background: "linear-gradient(135deg, rgba(255,255,255,0.95), rgba(240,253,250,0.85))",
          border: "1px solid var(--border-strong)",
          borderRadius: "var(--radius-xl)",
          padding: "22px 28px",
          marginBottom: "24px",
          boxShadow: "var(--shadow-card)",
          position: "relative",
          overflow: "hidden",
        }}
      >
        <div
          style={{
            position: "absolute",
            top: 0,
            left: 0,
            width: "5px",
            height: "100%",
            background: "linear-gradient(to bottom, var(--lapis), var(--turquoise))",
          }}
        />

        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: "16px",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "18px" }}>
            {/* Score Ring / Badge */}
            <div
              style={{
                width: "72px",
                height: "72px",
                borderRadius: "50%",
                background:
                  (brief?.factory_health_score ?? 100) >= 80
                    ? "linear-gradient(135deg, #059669, #10b981)"
                    : (brief?.factory_health_score ?? 100) >= 60
                    ? "linear-gradient(135deg, #d97706, #f59e0b)"
                    : "linear-gradient(135deg, #dc2626, #ef4444)",
                color: "#ffffff",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                boxShadow: "0 8px 20px -4px rgba(13, 148, 136, 0.35)",
              }}
            >
              <span style={{ fontSize: "1.45rem", fontWeight: 900, lineHeight: 1 }}>
                {formatNumberFa(brief?.factory_health_score ?? 0)}
              </span>
              <span style={{ fontSize: "0.62rem", opacity: 0.9, marginTop: "2px" }}>
                سلامت کارخانه
              </span>
            </div>

            <div>
              <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "4px" }}>
                <span
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: "4px",
                    padding: "3px 10px",
                    borderRadius: "9999px",
                    fontSize: "0.75rem",
                    fontWeight: 700,
                    background: "var(--lapis-soft)",
                    color: "var(--lapis)",
                    border: "1px solid var(--lapis-border)",
                  }}
                >
                  <Sparkles size={13} />
                  هسته هوش مصنوعی صنعتی ۱۴۰۵
                </span>
                <span
                  style={{
                    fontSize: "0.78rem",
                    color: "var(--muted)",
                  }}
                >
                  برخط و متصل به سنسورها و دفاتر
                </span>
              </div>
              <h2
                style={{
                  margin: 0,
                  fontSize: "1.15rem",
                  fontWeight: 800,
                  color: "var(--ink)",
                }}
              >
                {brief?.status_headline_fa ?? "در حال ارزیابی تله‌متری خطوط و انبار کارخانه..."}
              </h2>
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <button
              onClick={() => void loadExecutiveData()}
              disabled={loadingBrief}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "6px",
                padding: "8px 16px",
                borderRadius: "var(--radius-md)",
                border: "1px solid var(--border)",
                background: "var(--surface)",
                fontSize: "0.85rem",
                fontWeight: 700,
                color: "var(--ink-2)",
                cursor: loadingBrief ? "wait" : "pointer",
              }}
            >
              <RefreshCw size={15} className={loadingBrief ? "spin" : ""} />
              بروزرسانی داده‌ها
            </button>
          </div>
        </div>

        {/* 4 Quick Telemetry Chips */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))",
            gap: "14px",
            marginTop: "18px",
            paddingTop: "16px",
            borderTop: "1px solid var(--border)",
          }}
        >
          <div
            style={{
              padding: "10px 14px",
              background: "var(--surface)",
              borderRadius: "var(--radius-md)",
              border: "1px solid var(--border)",
            }}
          >
            <div style={{ fontSize: "0.75rem", color: "var(--muted)", marginBottom: "4px" }}>
              متراژ تولیدی مفید
            </div>
            <div style={{ fontSize: "1.1rem", fontWeight: 800, color: "var(--ink)" }}>
              {formatNumberFa(brief?.oee_summary?.total_produced_meters ?? "0")}{" "}
              <span style={{ fontSize: "0.75rem", fontWeight: 500, color: "var(--muted)" }}>متر</span>
            </div>
          </div>

          <div
            style={{
              padding: "10px 14px",
              background: "var(--surface)",
              borderRadius: "var(--radius-md)",
              border: "1px solid var(--border)",
            }}
          >
            <div style={{ fontSize: "0.75rem", color: "var(--muted)", marginBottom: "4px" }}>
              نرخ ضایعات کارگاه (Scrap)
            </div>
            <div style={{ fontSize: "1.1rem", fontWeight: 800, color: "var(--warn)" }}>
              {formatNumberFa(brief?.oee_summary?.scrap_rate_pct ?? "0")}٪{" "}
              <span style={{ fontSize: "0.75rem", fontWeight: 500, color: "var(--muted)" }}>
                ({formatNumberFa(brief?.oee_summary?.total_scrap_meters ?? "0")} متر)
              </span>
            </div>
          </div>

          <div
            style={{
              padding: "10px 14px",
              background: "var(--surface)",
              borderRadius: "var(--radius-md)",
              border: "1px solid var(--border)",
            }}
          >
            <div style={{ fontSize: "0.75rem", color: "var(--muted)", marginBottom: "4px" }}>
              رول‌های ته‌مانده در انبار
            </div>
            <div style={{ fontSize: "1.1rem", fontWeight: 800, color: "var(--turquoise)" }}>
              {formatNumberFa(brief?.production_volume_summary?.jumbo_remnant_rolls ?? 0)}{" "}
              <span style={{ fontSize: "0.75rem", fontWeight: 500, color: "var(--muted)" }}>رول فعال</span>
            </div>
          </div>

          <div
            style={{
              padding: "10px 14px",
              background: "var(--surface)",
              borderRadius: "var(--radius-md)",
              border: "1px solid var(--border)",
            }}
          >
            <div style={{ fontSize: "0.75rem", color: "var(--muted)", marginBottom: "4px" }}>
              ناهنجاری‌های نیازمند اقدام
            </div>
            <div
              style={{
                fontSize: "1.1rem",
                fontWeight: 800,
                color: anomalies.length > 0 ? "var(--danger)" : "var(--success)",
              }}
            >
              {formatNumberFa(anomalies.length)}{" "}
              <span style={{ fontSize: "0.75rem", fontWeight: 500, color: "var(--muted)" }}>مورد فعال</span>
            </div>
          </div>
        </div>
      </div>

      {/* Navigation Tabs */}
      <div
        style={{
          display: "flex",
          gap: "8px",
          marginBottom: "18px",
          borderBottom: "1px solid var(--border)",
          paddingBottom: "8px",
        }}
      >
        <button
          onClick={() => setActiveTab("chat")}
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "8px",
            padding: "8px 18px",
            borderRadius: "var(--radius-md)",
            border: activeTab === "chat" ? "1px solid var(--lapis-border)" : "1px solid transparent",
            background: activeTab === "chat" ? "var(--lapis-soft)" : "transparent",
            color: activeTab === "chat" ? "var(--lapis)" : "var(--muted)",
            fontWeight: 700,
            fontSize: "0.9rem",
            cursor: "pointer",
          }}
        >
          <Bot size={16} />
          چت تعاملی و کاوشگر هوشمند
        </button>

        <button
          onClick={() => setActiveTab("anomalies")}
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "8px",
            padding: "8px 18px",
            borderRadius: "var(--radius-md)",
            border: activeTab === "anomalies" ? "1px solid var(--danger-border)" : "1px solid transparent",
            background: activeTab === "anomalies" ? "var(--danger-soft)" : "transparent",
            color: activeTab === "anomalies" ? "var(--danger)" : "var(--muted)",
            fontWeight: 700,
            fontSize: "0.9rem",
            cursor: "pointer",
          }}
        >
          <AlertOctagon size={16} />
          رادار ناهنجاری‌ها و هشدارها ({formatNumberFa(anomalies.length)})
        </button>

        <button
          onClick={() => setActiveTab("roadmap")}
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "8px",
            padding: "8px 18px",
            borderRadius: "var(--radius-md)",
            border: activeTab === "roadmap" ? "1px solid var(--turquoise-border)" : "1px solid transparent",
            background: activeTab === "roadmap" ? "var(--turquoise-soft)" : "transparent",
            color: activeTab === "roadmap" ? "var(--turquoise)" : "var(--muted)",
            fontWeight: 700,
            fontSize: "0.9rem",
            cursor: "pointer",
          }}
        >
          <Lightbulb size={16} />
          توصیه‌های استراتژیک مدیریت ۳۶۰°
        </button>
      </div>

      {/* TAB 1: Interactive Chat */}
      {activeTab === "chat" && (
        <div
          style={{
            background: "var(--surface)",
            border: "1px solid var(--border)",
            borderRadius: "var(--radius-xl)",
            boxShadow: "var(--shadow-card)",
            display: "flex",
            flexDirection: "column",
            height: "640px",
            overflow: "hidden",
          }}
        >
          {/* Chat Header */}
          <div
            style={{
              padding: "14px 20px",
              background: "var(--surface-subtle)",
              borderBottom: "1px solid var(--border)",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
              <div
                style={{
                  width: "10px",
                  height: "10px",
                  borderRadius: "50%",
                  background: "var(--success)",
                  boxShadow: "0 0 0 3px rgba(5, 150, 105, 0.2)",
                }}
              />
              <span style={{ fontSize: "0.9rem", fontWeight: 700, color: "var(--ink)" }}>
                گفتگوی فعال با دستیار صنعتی چاپ و بسته‌بندی البرز
              </span>
            </div>
            <span style={{ fontSize: "0.75rem", color: "var(--muted)" }}>
              پشتیبانی از تله‌متری فاز ۱ تا ۴
            </span>
          </div>

          {/* Quick Prompt Pills */}
          <div
            style={{
              padding: "10px 16px",
              background: "rgba(246,247,251,0.6)",
              borderBottom: "1px solid var(--border)",
              display: "flex",
              gap: "8px",
              overflowX: "auto",
              whiteSpace: "nowrap",
            }}
          >
            {QUICK_PROMPTS.map((prompt, i) => (
              <button
                key={i}
                onClick={() => void handleSendMessage(prompt)}
                disabled={sending}
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: "6px",
                  padding: "5px 12px",
                  borderRadius: "9999px",
                  border: "1px solid var(--border)",
                  background: "var(--surface)",
                  fontSize: "0.78rem",
                  color: "var(--ink-2)",
                  cursor: sending ? "wait" : "pointer",
                  transition: "all 0.15s ease",
                }}
              >
                <Zap size={12} color="var(--lapis)" />
                {prompt}
              </button>
            ))}
          </div>

          {/* Messages Stream */}
          <div
            style={{
              flex: 1,
              overflowY: "auto",
              padding: "18px 20px",
              display: "flex",
              flexDirection: "column",
              gap: "18px",
              background: "var(--surface-subtle)",
            }}
          >
            {messages.map((m) => (
              <div
                key={m.id}
                style={{
                  display: "flex",
                  flexDirection: "column",
                  alignItems: m.role === "user" ? "flex-end" : "flex-start",
                }}
              >
                <div
                  style={{
                    display: "flex",
                    alignItems: "flex-start",
                    gap: "10px",
                    maxWidth: "85%",
                    flexDirection: m.role === "user" ? "row-reverse" : "row",
                  }}
                >
                  <div
                    style={{
                      width: "34px",
                      height: "34px",
                      borderRadius: "50%",
                      background: m.role === "user" ? "var(--lapis)" : "var(--surface)",
                      border: "1px solid var(--border)",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      color: m.role === "user" ? "#ffffff" : "var(--lapis)",
                      flexShrink: 0,
                      boxShadow: "var(--shadow-xs)",
                    }}
                  >
                    {m.role === "user" ? <User size={17} /> : <Bot size={18} />}
                  </div>

                  <div
                    style={{
                      background: m.role === "user" ? "var(--lapis)" : "var(--surface)",
                      color: m.role === "user" ? "#ffffff" : "var(--ink)",
                      border: m.role === "user" ? "none" : "1px solid var(--border)",
                      borderRadius: "var(--radius-lg)",
                      padding: "14px 18px",
                      boxShadow: "var(--shadow-xs)",
                      fontSize: "0.9rem",
                    }}
                  >
                    {m.role === "user" ? (
                      <p style={{ margin: 0, lineHeight: 1.6, whiteSpace: "pre-wrap" }}>
                        {m.content}
                      </p>
                    ) : (
                      <div>
                        {renderMarkdown(m.content)}

                        {/* Snapshot badge if present */}
                        {m.metricsSnapshot && Object.keys(m.metricsSnapshot).length > 0 && (
                          <div
                            style={{
                              marginTop: "12px",
                              paddingTop: "10px",
                              borderTop: "1px dashed var(--border)",
                              display: "flex",
                              gap: "8px",
                              flexWrap: "wrap",
                            }}
                          >
                            <span
                              style={{
                                fontSize: "0.75rem",
                                fontWeight: 700,
                                color: "var(--muted)",
                                display: "inline-flex",
                                alignItems: "center",
                                gap: "4px",
                              }}
                            >
                              <Activity size={12} />
                              داده‌های استنتاجی:
                            </span>
                            {Object.entries(m.metricsSnapshot).map(([k, v], ki) => (
                              <span
                                key={ki}
                                style={{
                                  fontSize: "0.72rem",
                                  padding: "2px 7px",
                                  borderRadius: "4px",
                                  background: "var(--surface-muted)",
                                  color: "var(--ink-2)",
                                  fontFamily: "monospace",
                                }}
                              >
                                {k}: {String(v)}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    )}

                    <div
                      style={{
                        marginTop: "8px",
                        fontSize: "0.68rem",
                        color: m.role === "user" ? "rgba(255,255,255,0.7)" : "var(--muted)",
                        textAlign: "left",
                      }}
                    >
                      {m.timestamp}
                    </div>
                  </div>
                </div>

                {/* Followup suggested prompts from assistant */}
                {m.suggestedPrompts && m.suggestedPrompts.length > 0 && (
                  <div
                    style={{
                      display: "flex",
                      gap: "6px",
                      flexWrap: "wrap",
                      marginTop: "8px",
                      marginRight: "44px",
                    }}
                  >
                    {m.suggestedPrompts.map((sp, spi) => (
                      <button
                        key={spi}
                        onClick={() => void handleSendMessage(sp)}
                        disabled={sending}
                        style={{
                          fontSize: "0.75rem",
                          padding: "4px 10px",
                          borderRadius: "9999px",
                          border: "1px solid var(--lapis-border)",
                          background: "var(--lapis-soft)",
                          color: "var(--lapis)",
                          cursor: sending ? "wait" : "pointer",
                        }}
                      >
                        {sp}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ))}

            {sending && (
              <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                <div
                  style={{
                    width: "34px",
                    height: "34px",
                    borderRadius: "50%",
                    background: "var(--surface)",
                    border: "1px solid var(--border)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    color: "var(--lapis)",
                  }}
                >
                  <Bot size={18} />
                </div>
                <div
                  style={{
                    background: "var(--surface)",
                    padding: "10px 16px",
                    borderRadius: "var(--radius-lg)",
                    border: "1px solid var(--border)",
                    fontSize: "0.85rem",
                    color: "var(--muted)",
                    display: "inline-flex",
                    alignItems: "center",
                    gap: "8px",
                  }}
                >
                  <RefreshCw size={14} className="spin" />
                  در حال استخراج تله‌متری خطوط و تولید پاسخ صنعتی هوشمند...
                </div>
              </div>
            )}
            <div ref={chatBottomRef} />
          </div>

          {/* Input Box */}
          <div
            style={{
              padding: "12px 18px",
              background: "var(--surface)",
              borderTop: "1px solid var(--border)",
              display: "flex",
              gap: "10px",
              alignItems: "center",
            }}
          >
            <input
              type="text"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void handleSendMessage();
                }
              }}
              placeholder="سوال صنعتی خود را بنویسید (مثال: کدام رول‌ها ته‌مانده هستند؟ یا علل توقف چاپ...)"
              disabled={sending}
              style={{
                flex: 1,
                padding: "11px 16px",
                borderRadius: "var(--radius-md)",
                border: "1px solid var(--border)",
                fontSize: "0.9rem",
                outline: "none",
                background: "var(--surface-subtle)",
              }}
            />
            <button
              onClick={() => void handleSendMessage()}
              disabled={sending || !inputText.trim()}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "8px",
                padding: "11px 22px",
                borderRadius: "var(--radius-md)",
                background: "var(--lapis)",
                color: "#ffffff",
                border: "none",
                fontWeight: 700,
                fontSize: "0.9rem",
                cursor: sending || !inputText.trim() ? "not-allowed" : "pointer",
                opacity: sending || !inputText.trim() ? 0.6 : 1,
                boxShadow: "0 4px 12px rgba(29, 78, 216, 0.25)",
              }}
            >
              <Send size={15} />
              ارسال
            </button>
          </div>
        </div>
      )}

      {/* TAB 2: Factory Anomaly Center */}
      {activeTab === "anomalies" && (
        <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          {/* Filter Bar */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              flexWrap: "wrap",
              gap: "12px",
              padding: "14px 18px",
              background: "var(--surface)",
              borderRadius: "var(--radius-lg)",
              border: "1px solid var(--border)",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
              <span style={{ fontSize: "0.82rem", fontWeight: 700, color: "var(--muted)" }}>
                دسته‌بندی:
              </span>
              {["ALL", "MAINTENANCE", "QUALITY", "FINANCIAL", "INVENTORY", "SCHEDULE"].map((cat) => (
                <button
                  key={cat}
                  onClick={() => setAnomalyFilter(cat)}
                  style={{
                    padding: "4px 12px",
                    borderRadius: "9999px",
                    border: "1px solid var(--border)",
                    background: anomalyFilter === cat ? "var(--ink)" : "var(--surface)",
                    color: anomalyFilter === cat ? "#ffffff" : "var(--ink-2)",
                    fontSize: "0.78rem",
                    fontWeight: 600,
                    cursor: "pointer",
                  }}
                >
                  {cat === "ALL" ? "همه دسته‌ها" : getCategoryLabel(cat)}
                </button>
              ))}
            </div>

            <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
              <span style={{ fontSize: "0.82rem", fontWeight: 700, color: "var(--muted)" }}>
                شدت:
              </span>
              {["ALL", "CRITICAL", "WARNING", "INFO"].map((sev) => (
                <button
                  key={sev}
                  onClick={() => setSeverityFilter(sev)}
                  style={{
                    padding: "4px 12px",
                    borderRadius: "9999px",
                    border: "1px solid var(--border)",
                    background: severityFilter === sev ? "var(--ink)" : "var(--surface)",
                    color: severityFilter === sev ? "#ffffff" : "var(--ink-2)",
                    fontSize: "0.78rem",
                    fontWeight: 600,
                    cursor: "pointer",
                  }}
                >
                  {sev === "ALL" ? "همه" : sev === "CRITICAL" ? "بحرانی" : sev === "WARNING" ? "هشدار" : "اطلاع"}
                </button>
              ))}
            </div>
          </div>

          {/* Anomaly Cards List */}
          {filteredAnomalies.length === 0 ? (
            <div
              style={{
                padding: "48px 24px",
                textAlign: "center",
                background: "var(--surface)",
                borderRadius: "var(--radius-lg)",
                border: "1px solid var(--border)",
              }}
            >
              <CheckCircle2 size={44} color="var(--success)" style={{ margin: "0 auto 12px auto" }} />
              <h4 style={{ margin: 0, fontSize: "1.1rem", fontWeight: 800, color: "var(--ink)" }}>
                هیچ ناهنجاری با فیلترهای انتخابی یافت نشد
              </h4>
              <p style={{ margin: "6px 0 0 0", fontSize: "0.85rem", color: "var(--muted)" }}>
                کلیه شاخص‌های این دسته در محدوده تلورانس استاندارد قرار دارند.
              </p>
            </div>
          ) : (
            filteredAnomalies.map((anom) => {
              const sev = getSeverityColor(anom.severity);
              return (
                <div
                  key={anom.id}
                  style={{
                    background: "var(--surface)",
                    border: `1px solid ${sev.border}`,
                    borderRadius: "var(--radius-lg)",
                    padding: "18px 22px",
                    boxShadow: "var(--shadow-card)",
                    position: "relative",
                  }}
                >
                  <div
                    style={{
                      position: "absolute",
                      top: 0,
                      right: 0,
                      width: "4px",
                      height: "100%",
                      background: sev.text,
                      borderTopRightRadius: "var(--radius-lg)",
                      borderBottomRightRadius: "var(--radius-lg)",
                    }}
                  />

                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      flexWrap: "wrap",
                      gap: "10px",
                      marginBottom: "10px",
                    }}
                  >
                    <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                      <span
                        style={{
                          padding: "3px 10px",
                          borderRadius: "9999px",
                          fontSize: "0.72rem",
                          fontWeight: 800,
                          background: sev.bg,
                          color: sev.text,
                          border: `1px solid ${sev.border}`,
                        }}
                      >
                        {sev.label}
                      </span>
                      <span
                        style={{
                          padding: "3px 10px",
                          borderRadius: "9999px",
                          fontSize: "0.72rem",
                          fontWeight: 700,
                          background: "var(--surface-muted)",
                          color: "var(--ink-2)",
                        }}
                      >
                        {getCategoryLabel(anom.category)}
                      </span>
                      {anom.related_entity && (
                        <span
                          style={{
                            fontSize: "0.72rem",
                            fontFamily: "monospace",
                            padding: "2px 8px",
                            borderRadius: "4px",
                            background: "rgba(15,23,42,0.04)",
                            color: "var(--lapis)",
                          }}
                        >
                          کد مرجع: {anom.related_entity}
                        </span>
                      )}
                    </div>
                  </div>

                  <h3
                    style={{
                      margin: "0 0 8px 0",
                      fontSize: "1.05rem",
                      fontWeight: 800,
                      color: "var(--ink)",
                    }}
                  >
                    {anom.title}
                  </h3>

                  <p
                    style={{
                      margin: "0 0 12px 0",
                      fontSize: "0.88rem",
                      color: "var(--ink-2)",
                      lineHeight: 1.6,
                    }}
                  >
                    {anom.description}
                  </p>

                  <div
                    style={{
                      display: "grid",
                      gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))",
                      gap: "12px",
                      background: "var(--surface-subtle)",
                      padding: "12px 16px",
                      borderRadius: "var(--radius-md)",
                    }}
                  >
                    <div>
                      <div
                        style={{
                          fontSize: "0.75rem",
                          fontWeight: 700,
                          color: "var(--danger)",
                          display: "flex",
                          alignItems: "center",
                          gap: "4px",
                          marginBottom: "4px",
                        }}
                      >
                        <AlertTriangle size={13} />
                        علت ریشه‌ای مهندسی (Root Cause):
                      </div>
                      <div style={{ fontSize: "0.82rem", color: "var(--ink-2)", lineHeight: 1.5 }}>
                        {anom.root_cause_fa}
                      </div>
                    </div>

                    <div>
                      <div
                        style={{
                          fontSize: "0.75rem",
                          fontWeight: 700,
                          color: "var(--success)",
                          display: "flex",
                          alignItems: "center",
                          gap: "4px",
                          marginBottom: "4px",
                        }}
                      >
                        <CheckCircle2 size={13} />
                        اقدام پیشنهادی هوش مصنوعی (Actionable AI):
                      </div>
                      <div style={{ fontSize: "0.82rem", color: "var(--ink)", lineHeight: 1.5 }}>
                        {anom.recommended_action_fa}
                      </div>
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>
      )}

      {/* TAB 3: Executive Strategic Roadmap */}
      {activeTab === "roadmap" && (
        <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
          {/* Strategic Actions */}
          <div
            style={{
              background: "var(--surface)",
              border: "1px solid var(--border)",
              borderRadius: "var(--radius-lg)",
              padding: "20px 24px",
              boxShadow: "var(--shadow-card)",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "14px" }}>
              <Lightbulb size={20} color="var(--turquoise)" />
              <h3 style={{ margin: 0, fontSize: "1.1rem", fontWeight: 800, color: "var(--ink)" }}>
                نقشه راه استراتژیک و اولویت‌های مداخله مدیریتی
              </h3>
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
              {(brief?.strategic_recommendations_fa ?? []).map((rec, ri) => (
                <div
                  key={ri}
                  style={{
                    display: "flex",
                    alignItems: "flex-start",
                    gap: "12px",
                    padding: "12px 16px",
                    background: "var(--surface-subtle)",
                    borderRadius: "var(--radius-md)",
                    border: "1px solid var(--border)",
                  }}
                >
                  <div
                    style={{
                      width: "24px",
                      height: "24px",
                      borderRadius: "50%",
                      background: "var(--turquoise)",
                      color: "#ffffff",
                      fontSize: "0.75rem",
                      fontWeight: 800,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      flexShrink: 0,
                    }}
                  >
                    {formatNumberFa(ri + 1)}
                  </div>
                  <div style={{ fontSize: "0.88rem", fontWeight: 600, color: "var(--ink)", lineHeight: 1.6 }}>
                    {rec}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Financial & Operational Breakdown Grid */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))",
              gap: "18px",
            }}
          >
            <div
              style={{
                background: "var(--surface)",
                border: "1px solid var(--border)",
                borderRadius: "var(--radius-lg)",
                padding: "20px",
                boxShadow: "var(--shadow-card)",
              }}
            >
              <h4
                style={{
                  margin: "0 0 12px 0",
                  fontSize: "0.95rem",
                  fontWeight: 800,
                  color: "var(--ink)",
                }}
              >
                📊 تله‌متری کارگاه و شاخص راندمان (OEE)
              </h4>
              <div style={{ display: "flex", flexDirection: "column", gap: "8px", fontSize: "0.85rem" }}>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span style={{ color: "var(--muted)" }}>متراژ مفید تولیدی:</span>
                  <span style={{ fontWeight: 700, color: "var(--ink)" }}>
                    {formatNumberFa(brief?.oee_summary?.total_produced_meters ?? "0")} متر
                  </span>
                </div>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span style={{ color: "var(--muted)" }}>متراژ کل ضایعات ثبت‌شده:</span>
                  <span style={{ fontWeight: 700, color: "var(--warn)" }}>
                    {formatNumberFa(brief?.oee_summary?.total_scrap_meters ?? "0")} متر
                  </span>
                </div>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span style={{ color: "var(--muted)" }}>درصد ضایعات خطوط (Scrap Rate):</span>
                  <span style={{ fontWeight: 700, color: "var(--warn)" }}>
                    {formatNumberFa(brief?.oee_summary?.scrap_rate_pct ?? "0")}٪
                  </span>
                </div>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span style={{ color: "var(--muted)" }}>مجموع دقایق توقف کارگاهی:</span>
                  <span style={{ fontWeight: 700, color: "var(--ink)" }}>
                    {formatNumberFa(brief?.oee_summary?.total_downtime_minutes ?? 0)} دقیقه
                  </span>
                </div>
              </div>
            </div>

            <div
              style={{
                background: "var(--surface)",
                border: "1px solid var(--border)",
                borderRadius: "var(--radius-lg)",
                padding: "20px",
                boxShadow: "var(--shadow-card)",
              }}
            >
              <h4
                style={{
                  margin: "0 0 12px 0",
                  fontSize: "0.95rem",
                  fontWeight: 800,
                  color: "var(--ink)",
                }}
              >
                💰 مواجهه مالی و جریان نقدینگی
              </h4>
              <div style={{ display: "flex", flexDirection: "column", gap: "8px", fontSize: "0.85rem" }}>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span style={{ color: "var(--muted)" }}>فروش کل فاکتورها:</span>
                  <span style={{ fontWeight: 700, color: "var(--ink)" }}>
                    {formatNumberFa(brief?.financial_impact_summary?.total_invoiced_subtotal_irr ?? "0")} ریال
                  </span>
                </div>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span style={{ color: "var(--muted)" }}>مطالبات باز وصول‌نشده:</span>
                  <span style={{ fontWeight: 700, color: "var(--danger)" }}>
                    {formatNumberFa(brief?.financial_impact_summary?.open_receivables_irr ?? "0")} ریال
                  </span>
                </div>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span style={{ color: "var(--muted)" }}>ناهنجاری‌های بحرانی مالی:</span>
                  <span style={{ fontWeight: 700, color: "var(--danger)" }}>
                    {formatNumberFa(brief?.financial_impact_summary?.critical_anomalies_count ?? 0)} مورد
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

export default function IndustrialAIPage() {
  return (
    <ErpShell
      title="دستیار هوش مصنوعی صنعتی و مرکز پایش ناهنجاری (AI Copilot)"
      subtitle="استنتاج برخط از تله‌متری کف کارگاه، رادار OEE، رول‌های ته‌مانده، انحراف بهای تمام‌شده و کنترل اعتبار"
    >
      {() => <IndustrialAICopilotHub />}
    </ErpShell>
  );
}

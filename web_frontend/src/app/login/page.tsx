"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import {
  CheckCircle2,
  Factory,
  Layers,
  Lock,
  LogIn,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { PersianBrandEmblem, PersianCornerPattern } from "@/components/PersianMotif";
import { apiFetch } from "@/lib/api";
import type { UserSummary } from "@/lib/types";

const ACCOUNT_GROUPS = [
  {
    title: "مدیریت، فروش و مالی",
    accounts: [
      { email: "ceo@alborz.ir", label: "مدیرعامل (CEO)", badge: "دسترسی کامل" },
      { email: "sales@alborz.ir", label: "کارشناس فروش", badge: "CRM + قیمت" },
      { email: "finance@alborz.ir", label: "حسابدار رسمی", badge: "گیت مالی" },
      { email: "finmanager@alborz.ir", label: "مدیر مالی", badge: "مجوز خروج" },
    ],
  },
  {
    title: "مهندسی، تولید، QC و انبار (فاز ۲ و ۳)",
    accounts: [
      { email: "prepress@alborz.ir", label: "لیتوگرافی", badge: "Pre-Press" },
      { email: "planner@alborz.ir", label: "برنامه‌ریزی APS", badge: "کارت تولید" },
      { email: "operator@alborz.ir", label: "اپراتور چاپ/برش", badge: "تبلت کارگاه" },
      { email: "qc@alborz.ir", label: "بازرس کیفیت QC", badge: "FAI/پخت/COA" },
      { email: "warehouse@alborz.ir", label: "انباردار رول و باسکول", badge: "MRP/بارنامه" },
    ],
  },
  {
    title: "پورتال ایزوله مشتری",
    accounts: [{ email: "buyer@kalleh.ir", label: "لبنیات کاله (B2B)", badge: "پورتال مشتری" }],
  },
];

export default function LoginPage() {
  const router = useRouter();
  const [tenantSlug, setTenantSlug] = useState("alborz-pack");
  const [email, setEmail] = useState("ceo@alborz.ir");
  const [password, setPassword] = useState("DemoPass123!");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function doLogin(targetEmail: string, targetPass: string) {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<{ user: UserSummary }>("/api/v1/auth/login", {
        method: "POST",
        json: {
          tenant_slug: tenantSlug.trim(),
          email: targetEmail.trim(),
          password: targetPass,
          device_type: "WEB_NEXTJS",
          set_cookies: true,
        },
      });
      router.push(res.user.role_code === "CUSTOMER_B2B" ? "/portal" : "/erp");
    } catch (err) {
      setError(err instanceof Error ? err.message : "خطا در ورود");
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    void doLogin(email, password);
  }

  return (
    <main className="login-shell">
      <section className="card featured" style={{ padding: 28 }}>
        <div className="row" style={{ gap: 12, marginBottom: 14 }}>
          <PersianBrandEmblem size={42} />
          <div>
            <h1 style={{ margin: 0, fontSize: 18, fontWeight: 800, color: "var(--ink)" }}>
              ورود به سامانه یکپارچه چاپ و بسته‌بندی
            </h1>
            <div style={{ fontSize: 12, color: "var(--lapis)", fontWeight: 600 }}>
              معماری SaaS چندکارخانه‌ای • نسخه لایت ۱۴۰۵
            </div>
          </div>
        </div>

        <p style={{ margin: "0 0 18px", color: "var(--muted)", fontSize: 12.5 }}>
          ورود امن با کوکی HttpOnly و تفکیک خودکار دسترسی ۱۰ نقش سازمانی کارخانه از پورتال مشتریان B2B.
        </p>

        {error && <div className="alert-banner err">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div style={{ marginBottom: 12 }}>
            <label>شناسه کارخانه (Tenant Slug)</label>
            <input
              value={tenantSlug}
              onChange={(e) => setTenantSlug(e.target.value)}
              style={{ direction: "ltr", textAlign: "left" }}
              required
            />
          </div>
          <div style={{ marginBottom: 12 }}>
            <label>ایمیل سازمانی یا پورتال مشتری</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              style={{ direction: "ltr", textAlign: "left" }}
              required
            />
          </div>
          <div style={{ marginBottom: 16 }}>
            <label>رمز عبور</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              style={{ direction: "ltr", textAlign: "left" }}
              required
            />
          </div>
          <button
            className="btn"
            type="submit"
            disabled={loading}
            style={{ width: "100%", paddingBlock: 11 }}
          >
            <LogIn size={16} />
            {loading ? "در حال بررسی اعتبار..." : "ورود امن به پنل کاربری"}
          </button>
        </form>

        <div
          style={{
            marginTop: 22,
            paddingTop: 16,
            borderTop: "1px solid var(--border)",
            display: "grid",
            gap: 12,
          }}
        >
          <div className="row" style={{ justifyContent: "space-between" }}>
            <span style={{ fontSize: 11.5, fontWeight: 700, color: "var(--ink-2)" }}>
              ورود سریع نقش‌های دمو
            </span>
            <span className="badge neutral">
              <Lock size={11} /> رمز: <code style={{ border: "none", background: "transparent", padding: 0 }}>DemoPass123!</code>
            </span>
          </div>

          {ACCOUNT_GROUPS.map((grp) => (
            <div key={grp.title}>
              <div style={{ fontSize: 11, color: "var(--muted)", fontWeight: 600, marginBottom: 6 }}>
                {grp.title}
              </div>
              <div className="row" style={{ gap: 6 }}>
                {grp.accounts.map((acc) => (
                  <button
                    key={acc.email}
                    type="button"
                    className="btn outline sm"
                    disabled={loading}
                    onClick={() => {
                      setEmail(acc.email);
                      setPassword("DemoPass123!");
                      void doLogin(acc.email, "DemoPass123!");
                    }}
                  >
                    <span>{acc.label}</span>
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="login-hero">
        <PersianCornerPattern />
        <span className="badge turquoise" style={{ marginBottom: 14 }}>
          <Sparkles size={12} /> پلتفرم بومی صنعت چاپ فلکسو، هلیوگراور و لیبل
        </span>
        <h2
          style={{
            margin: "0 0 12px",
            fontSize: 25,
            fontWeight: 900,
            lineHeight: 1.45,
            color: "var(--ink)",
          }}
        >
          چرخه بدون گسست اطلاعاتی از <span style={{ color: "var(--lapis)" }}>استعلام و پیش‌چاپ</span>{" "}
          تا <span style={{ color: "var(--turquoise)" }}>اتاق پخت، باسکول و COA</span>
        </h2>
        <p style={{ color: "var(--ink-2)", fontSize: 13.5, margin: "0 0 22px", maxWidth: 560 }}>
          تمامی گلوگاه‌های واقعی خط تولید — از محرمانگی فرمول قیمت و نام مشتری در کف کارگاه تا
          پیشنهاد هوشمند رول نیمه‌مصرف، مجوز FAI نمونه اول، قفل ۲۴ ساعته اتاق پخت لمینت، کنترل
          جهت باز شدن رول (۱ تا ۸) و مجوز خروج مالی — در یک سامانه واحد کنترل می‌شوند.
        </p>

        <div className="grid-2" style={{ gap: 12 }}>
          <div className="sub-panel">
            <div className="row" style={{ marginBottom: 4 }}>
              <Layers size={15} color="#1d4ed8" />
              <b style={{ fontSize: 13 }}>فاز ۱ و ۲: فروش و دروازه‌ها</b>
            </div>
            <div style={{ fontSize: 12, color: "var(--muted)" }}>
              محاسبه چیدمان رول، ضایعات راه‌اندازی، گیت مالی، پری‌فلایت PDF، امضای دیجیتال مشتری و پورتال ایزوله B2B.
            </div>
          </div>
          <div className="sub-panel">
            <div className="row" style={{ marginBottom: 4 }}>
              <Factory size={15} color="#0d9488" />
              <b style={{ fontSize: 13 }}>فاز ۳: انبار، MES و باسکول</b>
            </div>
            <div style={{ fontSize: 12, color: "var(--muted)" }}>
              بارکد رول مادر و نیمه‌مصرف، APS ماشین‌آلات، آشپزخانه مرکب، قفل اتاق پخت و صدور گواهی COA.
            </div>
          </div>
          <div className="sub-panel">
            <div className="row" style={{ marginBottom: 4 }}>
              <ShieldCheck size={15} color="#059669" />
              <b style={{ fontSize: 13 }}>امنیت ۱۰ نقش RBAC</b>
            </div>
            <div style={{ fontSize: 12, color: "var(--muted)" }}>
              تفکیک دقیق دسترسی‌ها؛ عدم نمایش نام مشتری به اپراتور دستگاه و عدم دسترسی مالی برای انباردار.
            </div>
          </div>
          <div className="sub-panel">
            <div className="row" style={{ marginBottom: 4 }}>
              <CheckCircle2 size={15} color="#d97706" />
              <b style={{ fontSize: 13 }}>شاخص زنده OEE و عمر سیلندر</b>
            </div>
            <div style={{ fontSize: 12, color: "var(--muted)" }}>
              پایش متراژ تولید، علل توقف، پرت واقعی شیفت و کسر خودکار متراژ از عمر ۸۰۰ هزار متری سیلندر.
            </div>
          </div>
        </div>
      </section>
    </main>
  );
}

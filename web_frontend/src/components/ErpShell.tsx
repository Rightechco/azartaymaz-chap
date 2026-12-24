"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useEffect, useState } from "react";
import {
  BarChart3,
  Calculator,
  Calendar,
  ClipboardCheck,
  ClipboardList,
  Landmark,
  Layers,
  LogOut,
  Menu,
  PackageCheck,
  Printer,
  ShieldCheck,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import { PersianBrandEmblem, PersianCornerPattern } from "@/components/PersianMotif";
import { apiFetch, formatJalaliDate, hasAnyPerm, hasPerm } from "@/lib/api";
import type { UserSummary } from "@/lib/types";

interface ErpShellProps {
  title: string;
  subtitle?: string;
  children: (user: UserSummary) => ReactNode;
}

export function ErpShell({ title, subtitle, children }: ErpShellProps) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<UserSummary | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    let active = true;
    apiFetch<UserSummary>("/api/v1/auth/me")
      .then((me) => {
        if (!active) return;
        if (me.role_code === "CUSTOMER_B2B") {
          router.replace("/portal");
          return;
        }
        setUser(me);
      })
      .catch(() => {
        if (active) {
          router.replace("/login");
          setTimeout(() => {
            if (active && !user) {
              window.location.href = "/login";
            }
          }, 800);
        }
      });
    return () => {
      active = false;
    };
  }, [router, user]);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  async function handleLogout() {
    await apiFetch("/api/v1/auth/logout", { method: "POST" }).catch(() => undefined);
    router.replace("/login");
  }

  if (!user) {
    return (
      <div
        style={{
          minHeight: "100vh",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          gap: "16px",
          color: "var(--ink-2)",
          fontWeight: 600,
          background: "var(--bg)",
          padding: "24px",
          textAlign: "center",
        }}
      >
        <div
          style={{
            width: "36px",
            height: "36px",
            border: "3px solid var(--border)",
            borderTopColor: "var(--lapis)",
            borderRadius: "50%",
            animation: "spin 0.8s linear infinite",
          }}
        />
        <div style={{ fontSize: "0.95rem" }}>
          در حال بررسی نشست امنیتی و بارگذاری میز کار...
        </div>
        <button
          onClick={() => {
            window.location.href = "/login";
          }}
          style={{
            marginTop: "8px",
            padding: "8px 18px",
            borderRadius: "var(--radius-md)",
            border: "1px solid var(--border)",
            background: "var(--surface)",
            color: "var(--lapis)",
            fontWeight: 700,
            fontSize: "0.85rem",
            cursor: "pointer",
            boxShadow: "var(--shadow-xs)",
          }}
        >
          انتقال به صفحه ورود به سامانه
        </button>
      </div>
    );
  }

  const navGroups = [
    {
      section: "مدیریت و سفارش‌ها",
      items: [
        { href: "/erp", label: "داشبورد مدیریتی", icon: BarChart3, show: true },
        {
          href: "/erp/pricing",
          label: "ثبت سفارش",
          icon: Calculator,
          show: hasAnyPerm(user.permissions, ["pricing:calculate", "pricing:proforma:read_all"]),
        },
        { href: "/erp/orders", label: "سفارشات و وضعیت‌ها", icon: ClipboardList, show: true },
      ],
    },
    {
      section: "تولید، طراحی و انبار",
      items: [
        {
          href: "/erp/machines",
          label: "دستگاه‌ها",
          icon: Printer,
          show: hasAnyPerm(user.permissions, ["master_data:read", "planning:read", "mes:operate_station"]),
        },
        {
          href: "/erp/warehouse",
          label: "انبار کاغذ",
          icon: PackageCheck,
          show: hasAnyPerm(user.permissions, [
            "warehouse:roll_in",
            "planning:read",
            "mes:operate_station",
            "master_data:read",
          ]),
        },
        {
          href: "/erp/prepress",
          label: "فایل‌های طراحی و وضعیت‌ها",
          icon: Layers,
          show: hasAnyPerm(user.permissions, ["prepress:read", "master_data:read"]),
        },
      ],
    },
    {
      section: "مشتریان و امور مالی",
      items: [
        {
          href: "/erp/finance",
          label: "مالی و حسابداری",
          icon: Landmark,
          show: hasAnyPerm(user.permissions, [
            "finance:tax_book:read",
            "finance:management_book:read",
            "finance:approve_prepayment",
          ]),
        },
        {
          href: "/erp/crm",
          label: "مشتریان و تماس‌ها",
          icon: Users,
          show: hasAnyPerm(user.permissions, [
            "crm:lead:read_own",
            "crm:customer:read_all",
            "master_data:read",
          ]),
        },
      ],
    },
    {
      section: "سیستم و هوش مصنوعی",
      items: [
        {
          href: "/erp/users",
          label: "کاربران و اتوماسیون داخلی",
          icon: ShieldCheck,
          show: hasAnyPerm(user.permissions, ["admin:audit:read", "master_data:read"]),
        },
        {
          href: "/erp/ai",
          label: "دستیار هوشمند",
          icon: Sparkles,
          show: hasPerm(user.permissions, "ai:copilot"),
        },
      ],
    },
  ]
    .map((g) => ({ ...g, items: g.items.filter((i) => i.show) }))
    .filter((g) => g.items.length > 0);

  return (
    <div className="shell">
      {mobileOpen && (
        <div className="mobile-backdrop" onClick={() => setMobileOpen(false)} />
      )}

      <aside className={`sidebar${mobileOpen ? " open" : ""}`}>
        <div className="brand-box">
          <PersianCornerPattern />
          <PersianBrandEmblem size={38} />
          <div style={{ flex: 1, minWidth: 0 }}>
            <h1>آذر تایماز</h1>
            <small>تولید تخصصی لیبل رول</small>
          </div>
          {mobileOpen && (
            <button
              type="button"
              className="btn outline sm"
              onClick={() => setMobileOpen(false)}
              aria-label="بستن منو"
            >
              <X size={14} />
            </button>
          )}
        </div>

        <nav style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {navGroups.map((group) => (
            <div key={group.section}>
              <div className="nav-section-title">{group.section}</div>
              <div className="nav-list">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const active = pathname === item.href;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={`nav-item${active ? " active" : ""}`}
                    >
                      <Icon size={16} />
                      <span>{item.label}</span>
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="user-footer-card">
          <div style={{ fontSize: 12.5, fontWeight: 700, color: "var(--ink)" }}>
            {user.full_name}
          </div>
          <div
            style={{
              fontSize: 11,
              color: "var(--lapis)",
              fontWeight: 600,
              margin: "3px 0 10px",
              display: "flex",
              alignItems: "center",
              gap: 5,
            }}
          >
            <ClipboardCheck size={13} />
            <span>{user.role_label_fa}</span>
          </div>
          <button
            type="button"
            className="btn outline sm"
            onClick={() => void handleLogout()}
            style={{ width: "100%" }}
          >
            <LogOut size={13} /> خروج یا تغییر کاربر
          </button>
        </div>
      </aside>

      <div className="content">
        <header className="topbar">
          <div className="row" style={{ gap: 10 }}>
            <button
              type="button"
              className="btn outline sm mobile-menu-btn"
              onClick={() => setMobileOpen(true)}
            >
              <Menu size={16} /> منو
            </button>
            <div>
              <h2 className="topbar-title">{title}</h2>
              {subtitle && <div className="topbar-sub">{subtitle}</div>}
            </div>
          </div>

          <div className="row" style={{ gap: 8 }}>
            <span className="badge neutral">
              <Calendar size={12} /> {formatJalaliDate(new Date())}
            </span>
            <span className="badge turquoise">RBAC: {user.role_code}</span>
          </div>
        </header>
        {children(user)}
      </div>
    </div>
  );
}

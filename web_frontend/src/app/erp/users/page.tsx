"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  BellRing,
  CheckCircle2,
  KeyRound,
  Layers,
  Lock,
  Plus,
  ShieldCheck,
  Unlock,
  UserCheck,
  UserCog,
  UserPlus,
  Users,
  X,
  Zap,
} from "lucide-react";
import Link from "next/link";
import { ErpShell } from "@/components/ErpShell";
import { apiFetch, formatNumberFa, hasPerm } from "@/lib/api";
import type { RbacCatalogResponse, RoleCode, UserSummary } from "@/lib/types";

interface AutomationRule {
  id: string;
  title: string;
  trigger: string;
  action: string;
  enabled: boolean;
}

type UsersTab = "USERS" | "ROLES_MODULES" | "AUTOMATION";

function UsersAndAutomationBoard({ user }: { user: UserSummary }) {
  const canManageUsers = hasPerm(user.permissions, "admin:users:manage");

  const [activeTab, setActiveTab] = useState<UsersTab>("USERS");
  const [usersList, setUsersList] = useState<UserSummary[]>([]);
  const [catalog, setCatalog] = useState<RbacCatalogResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<{ text: string; err?: boolean } | null>(null);

  // مودال ساخت کاربر جدید
  const [createOpen, setCreateOpen] = useState(false);
  const [newFullName, setNewFullName] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [newPhone, setNewPhone] = useState("");
  const [newPassword, setNewPassword] = useState("DemoPass123!");
  const [newRoleCode, setNewRoleCode] = useState<RoleCode>("SALES_EXPERT");
  const [savingUser, setSavingUser] = useState(false);

  // مودال ویرایش کاربر / تغییر نقش / رمز
  const [editTarget, setEditTarget] = useState<UserSummary | null>(null);
  const [editFullName, setEditFullName] = useState("");
  const [editPhone, setEditPhone] = useState("");
  const [editRoleCode, setEditRoleCode] = useState<RoleCode>("SALES_EXPERT");
  const [editIsActive, setEditIsActive] = useState(true);
  const [editPassword, setEditPassword] = useState("");

  // مودال ماتریس دسترسی ماژول‌ها برای کاربر
  const [permTarget, setPermTarget] = useState<UserSummary | null>(null);
  const [selectedExtraPerms, setSelectedExtraPerms] = useState<string[]>([]);
  const [savingPerms, setSavingPerms] = useState(false);

  const [rules, setRules] = useState<AutomationRule[]>([
    {
      id: "chk-due",
      title: "هشدار پیامکی سررسید چک‌های صیادی",
      trigger: "۳ روز و ۱ روز قبل از سررسید چک دریافتی/پرداختی",
      action: "ارسال پیامک به مدیر مالی و خریدار + نمایش در داشبورد",
      enabled: true,
    },
    {
      id: "ceo-ok",
      title: "ارجاع خودکار به طراحی پس از تایید مدیرعامل",
      trigger: "ثبت تایید مبلغ توسط مدیرعامل در کارتابل سفارشات",
      action: "ارسال خودکار فرم سفارش بدون قیمت به پنل طراحی",
      enabled: true,
    },
    {
      id: "stock-low",
      title: "هشدار کسری رول کاغذ و سلفون",
      trigger: "کمتر شدن متراژ رول مادر در انبار از نیاز سفارش جدید",
      action: "ثبت هشدار خرید فوری برای انباردار و مدیر کارخانه",
      enabled: true,
    },
    {
      id: "kpi-design",
      title: "هشدار زمان طراحی (KPI ۴۵ دقیقه‌ای)",
      trigger: "گذشت بیش از ۴۵ دقیقه از شروع طراحی یک سفارش",
      action: "نمایش نشان زرد رنگ در کارتابل طراحی و گزارش راندمان",
      enabled: true,
    },
  ]);

  const loadData = useCallback(async () => {
    if (!canManageUsers) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const [uList, cat] = await Promise.all([
        apiFetch<UserSummary[]>("/api/v1/internal/users"),
        apiFetch<RbacCatalogResponse>("/api/v1/internal/users/rbac/catalog"),
      ]);
      setUsersList(uList);
      setCatalog(cat);
    } catch (e) {
      setMsg({
        text: e instanceof Error ? e.message : "خطا در دریافت لیست کاربران و دسترسی‌ها",
        err: true,
      });
    } finally {
      setLoading(false);
    }
  }, [canManageUsers]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const totalPermissionsCount = useMemo(() => {
    if (!catalog) return 0;
    return catalog.modules.reduce((acc, m) => acc + m.permissions.length, 0);
  }, [catalog]);

  const roleMap = useMemo(() => {
    const map = new Map<string, string[]>();
    if (catalog) {
      for (const r of catalog.roles) {
        map.set(r.role_code, r.default_permissions);
      }
    }
    return map;
  }, [catalog]);

  async function handleCreateUser() {
    if (!newFullName.trim() || !newEmail.trim() || newPassword.length < 8) {
      setMsg({
        text: "لطفاً نام کامل، ایمیل معتبر و رمز عبور حداقل ۸ کاراکتری وارد نمایید.",
        err: true,
      });
      return;
    }
    setSavingUser(true);
    setMsg(null);
    try {
      const created = await apiFetch<UserSummary>("/api/v1/internal/users", {
        method: "POST",
        json: {
          full_name: newFullName.trim(),
          email: newEmail.trim().toLowerCase(),
          phone: newPhone.trim() || null,
          password: newPassword,
          role_code: newRoleCode,
        },
      });
      setCreateOpen(false);
      setNewFullName("");
      setNewEmail("");
      setNewPhone("");
      setNewPassword("DemoPass123!");
      setMsg({ text: `کاربر «${created.full_name}» با دسترسی ورود (${created.role_label_fa}) ایجاد شد.` });
      await loadData();
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا در ایجاد کاربر", err: true });
    } finally {
      setSavingUser(false);
    }
  }

  function openEditModal(u: UserSummary) {
    setEditTarget(u);
    setEditFullName(u.full_name);
    setEditPhone(u.phone || "");
    setEditRoleCode(u.role_code);
    setEditIsActive(u.is_active);
    setEditPassword("");
  }

  async function handleUpdateUser() {
    if (!editTarget) return;
    if (editPassword && editPassword.length < 8) {
      setMsg({ text: "رمز عبور جدید باید حداقل ۸ کاراکتر باشد.", err: true });
      return;
    }
    setSavingUser(true);
    setMsg(null);
    try {
      await apiFetch<UserSummary>(`/api/v1/internal/users/${editTarget.id}`, {
        method: "PATCH",
        json: {
          full_name: editFullName.trim(),
          phone: editPhone.trim() || null,
          role_code: editRoleCode,
          is_active: editIsActive,
          ...(editPassword ? { password: editPassword } : {}),
        },
      });
      setEditTarget(null);
      setMsg({ text: "مشخصات و نقش کاربر با موفقیت به‌روزرسانی شد." });
      await loadData();
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا در ویرایش کاربر", err: true });
    } finally {
      setSavingUser(false);
    }
  }

  async function toggleUserLoginAccess(u: UserSummary) {
    setMsg(null);
    try {
      await apiFetch<UserSummary>(`/api/v1/internal/users/${u.id}`, {
        method: "PATCH",
        json: { is_active: !u.is_active },
      });
      setMsg({
        text: !u.is_active
          ? `دسترسی ورود به پنل برای «${u.full_name}» فعال شد.`
          : `دسترسی ورود به پنل برای «${u.full_name}» مسدود شد.`,
      });
      await loadData();
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا در تغییر وضعیت ورود", err: true });
    }
  }

  function openPermissionsModal(u: UserSummary) {
    const roleDefaults = new Set(roleMap.get(u.role_code) || []);
    const extras = u.permissions.filter((p) => !roleDefaults.has(p));
    setPermTarget(u);
    setSelectedExtraPerms(extras);
  }

  function toggleExtraPerm(code: string) {
    setSelectedExtraPerms((prev) =>
      prev.includes(code) ? prev.filter((p) => p !== code) : [...prev, code]
    );
  }

  async function handleSavePermissions() {
    if (!permTarget) return;
    setSavingPerms(true);
    setMsg(null);
    try {
      await apiFetch<UserSummary>(`/api/v1/internal/users/${permTarget.id}/delegation`, {
        method: "PATCH",
        json: { delegated_permissions: selectedExtraPerms },
      });
      setPermTarget(null);
      setMsg({ text: `دسترسی‌های ماژول برای «${permTarget.full_name}» ذخیره شد.` });
      await loadData();
    } catch (e) {
      setMsg({ text: e instanceof Error ? e.message : "خطا در ذخیره دسترسی‌ها", err: true });
    } finally {
      setSavingPerms(false);
    }
  }

  function toggleRule(id: string) {
    setRules((prev) => prev.map((r) => (r.id === id ? { ...r, enabled: !r.enabled } : r)));
    setMsg({ text: "تنظیمات اتوماسیون داخلی به‌روزرسانی شد." });
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      {msg && (
        <div className={`alert-banner ${msg.err ? "err" : "ok"}`}>
          {msg.err ? <AlertTriangle size={18} /> : <CheckCircle2 size={18} />}
          <span>{msg.text}</span>
        </div>
      )}

      <div className="kpi-grid">
        <div className="kpi-card">
          <div>
            <div className="kpi-label">کاربران دارای دسترسی ورود</div>
            <div className="kpi-value">
              {formatNumberFa(usersList.filter((u) => u.is_active).length)} / {formatNumberFa(usersList.length)}
            </div>
          </div>
          <div className="kpi-icon success">
            <Users size={20} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">نقش‌های اولیه سامانه</div>
            <div className="kpi-value">{formatNumberFa(catalog?.roles.length || 10)}</div>
          </div>
          <div className="kpi-icon turquoise">
            <UserCog size={20} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">ماژول‌ها و مجوزهای دسترسی</div>
            <div className="kpi-value">
              {formatNumberFa(catalog?.modules.length || 0)} ماژول ({formatNumberFa(totalPermissionsCount)} مجوز)
            </div>
          </div>
          <div className="kpi-icon">
            <Lock size={20} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">قوانین اتوماسیون فعال</div>
            <div className="kpi-value">{formatNumberFa(rules.filter((r) => r.enabled).length)}</div>
          </div>
          <div className="kpi-icon warn">
            <Zap size={20} />
          </div>
        </div>
      </div>

      {/* نوار تب‌ها */}
      <div className="card" style={{ padding: 14 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
          <div className="tab-strip" style={{ marginBottom: 0 }}>
            <button
              type="button"
              className={`tab-btn ${activeTab === "USERS" ? "active" : ""}`}
              onClick={() => setActiveTab("USERS")}
            >
              <Users size={15} /> کاربران سیستم و دسترسی ورود
            </button>
            <button
              type="button"
              className={`tab-btn ${activeTab === "ROLES_MODULES" ? "active" : ""}`}
              onClick={() => setActiveTab("ROLES_MODULES")}
            >
              <Layers size={15} /> نقش‌های اولیه و ماتریس ماژول‌ها
            </button>
            <button
              type="button"
              className={`tab-btn ${activeTab === "AUTOMATION" ? "active" : ""}`}
              onClick={() => setActiveTab("AUTOMATION")}
            >
              <BellRing size={15} /> اتوماسیون داخلی
            </button>
          </div>

          <div className="row" style={{ gap: 8 }}>
            <Link href="/erp/audit" className="btn outline sm" style={{ textDecoration: "none" }}>
              گزارش ورود و تغییرات
            </Link>
            {canManageUsers && (
              <button type="button" className="btn sm success" onClick={() => setCreateOpen(true)}>
                <UserPlus size={15} /> افزودن کاربر جدید (دسترسی ورود)
              </button>
            )}
          </div>
        </div>
      </div>

      {!canManageUsers && activeTab !== "AUTOMATION" && (
        <div className="alert-banner warn">
          <Lock size={18} />
          <span>شما مجوز مدیریت کاربران (`admin:users:manage`) را ندارید. برای ایجاد یا ویرایش دسترسی ورود کاربران با مدیرعامل هماهنگ کنید.</span>
        </div>
      )}

      {/* تب ۱: کاربران واقعی سیستم */}
      {activeTab === "USERS" && canManageUsers && (
        <div className="card featured">
          <div className="card-header">
            <h3>
              <ShieldCheck size={17} color="var(--lapis)" /> لیست کاربران سیستم و کنترل دسترسی ورود به پنل
            </h3>
            <span className="badge info">ورود با ایمیل و رمز عبور در صفحه /login</span>
          </div>

          {loading ? (
            <p style={{ color: "var(--muted)" }}>در حال بارگذاری لیست کاربران...</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>نام و نام خانوادگی</th>
                    <th>ایمیل ورود به پنل</th>
                    <th>نقش اولیه</th>
                    <th>وضعیت دسترسی ورود</th>
                    <th>تعداد مجوزها</th>
                    <th>عملیات و دسترسی‌ها</th>
                  </tr>
                </thead>
                <tbody>
                  {usersList.map((u) => {
                    const isFullAdmin = u.permissions.includes("*");
                    return (
                      <tr key={u.id}>
                        <td>
                          <strong>{u.full_name}</strong>
                          {u.phone && <div style={{ fontSize: 11, color: "var(--muted)" }} dir="ltr">{u.phone}</div>}
                        </td>
                        <td>
                          <code dir="ltr">{u.email}</code>
                        </td>
                        <td>
                          <span className="badge neutral">{u.role_label_fa}</span>
                        </td>
                        <td>
                          <span className={`badge ${u.is_active ? "ok" : "err"}`}>
                            {u.is_active ? "مجاز به ورود" : "مسدود / غیرفعال"}
                          </span>
                        </td>
                        <td className="num">
                          {isFullAdmin ? "دسترسی کامل (*)" : `${formatNumberFa(u.permissions.length)} مجوز`}
                        </td>
                        <td>
                          <div className="row" style={{ gap: 6, flexWrap: "wrap" }}>
                            <button
                              type="button"
                              className="btn outline sm"
                              onClick={() => openPermissionsModal(u)}
                              disabled={isFullAdmin}
                              title={isFullAdmin ? "مدیرعامل دسترسی کامل به همه ماژول‌ها دارد" : "تخصیص دسترسی ماژول‌های جدید"}
                            >
                              <KeyRound size={13} /> دسترسی ماژول‌ها
                            </button>
                            <button type="button" className="btn outline sm" onClick={() => openEditModal(u)}>
                              <UserCog size={13} /> ویرایش / رمز
                            </button>
                            {u.id !== user.id && (
                              <button
                                type="button"
                                className={`btn sm ${u.is_active ? "danger" : "success"}`}
                                onClick={() => void toggleUserLoginAccess(u)}
                              >
                                {u.is_active ? (
                                  <>
                                    <Lock size={13} /> مسدود کردن ورود
                                  </>
                                ) : (
                                  <>
                                    <Unlock size={13} /> فعال‌سازی ورود
                                  </>
                                )}
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* تب ۲: نقش‌های اولیه و کاتالوگ ماژول‌ها */}
      {activeTab === "ROLES_MODULES" && catalog && (
        <div className="grid-2">
          <div className="card featured">
            <div className="card-header">
              <h3>
                <UserCheck size={17} color="var(--lapis)" /> نقش‌های اولیه سامانه ({formatNumberFa(catalog.roles.length)} نقش)
              </h3>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>کد نقش</th>
                    <th>عنوان نقش</th>
                    <th>نوع</th>
                    <th>تعداد مجوز پیش‌فرض</th>
                  </tr>
                </thead>
                <tbody>
                  {catalog.roles.map((r) => (
                    <tr key={r.role_code}>
                      <td><code>{r.role_code}</code></td>
                      <td><strong>{r.role_label_fa}</strong></td>
                      <td>
                        <span className={`badge ${r.user_type === "INTERNAL" ? "info" : "neutral"}`}>
                          {r.user_type === "INTERNAL" ? "کاربر داخلی" : "مشتری B2B"}
                        </span>
                      </td>
                      <td className="num">
                        {r.default_permissions.includes("*")
                          ? "کامل (همه ماژول‌ها)"
                          : `${formatNumberFa(r.default_permissions.length)} مجوز`}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <h3>
                <Layers size={17} color="var(--turquoise)" /> ماژول‌های قابل تخصیص ({formatNumberFa(catalog.modules.length)} ماژول)
              </h3>
            </div>
            <p style={{ fontSize: 12.5, color: "var(--muted)", marginTop: 0 }}>
              هر ماژول جدیدی که به سامانه اضافه شود، به‌صورت خودکار در این لیست و در پنجره «دسترسی ماژول‌ها» برای همه کاربران قابل تخصیص خواهد بود.
            </p>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {catalog.modules.map((m) => (
                <div key={m.key} className="sub-panel">
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
                    <strong style={{ fontSize: 13.5 }}>{m.title_fa}</strong>
                    <span className="badge info num">{formatNumberFa(m.permissions.length)} مجوز</span>
                  </div>
                  <div style={{ fontSize: 11.5, color: "var(--muted)", marginBottom: 6 }}>{m.description_fa}</div>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
                    {m.permissions.map((p) => (
                      <span key={p.code} className="badge neutral" style={{ fontSize: 10.5 }}>
                        {p.label_fa}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* تب ۳: اتوماسیون داخلی */}
      {activeTab === "AUTOMATION" && (
        <div className="card">
          <div className="card-header">
            <h3>
              <BellRing size={17} color="var(--turquoise)" /> اتوماسیون داخلی و قوانین هوشمند کارخانه
            </h3>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {rules.map((r) => (
              <div key={r.id} className="sub-panel" style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                  <strong style={{ fontSize: 13.5 }}>{r.title}</strong>
                  <button
                    type="button"
                    className={`btn sm ${r.enabled ? "success" : "outline"}`}
                    onClick={() => toggleRule(r.id)}
                  >
                    {r.enabled ? "فعال" : "غیرفعال"}
                  </button>
                </div>
                <div style={{ fontSize: 12, color: "var(--ink-2)" }}>
                  <b>شرط اجرا:</b> {r.trigger}
                </div>
                <div style={{ fontSize: 12, color: "var(--lapis)" }}>
                  <b>عملیات خودکار:</b> {r.action}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* مودال ایجاد کاربر جدید */}
      {createOpen && (
        <div className="modal-backdrop" onClick={() => setCreateOpen(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 520 }}>
            <div className="modal-header">
              <div>
                <h3 style={{ margin: 0, display: "flex", alignItems: "center", gap: 8 }}>
                  <UserPlus size={18} /> ایجاد کاربر جدید و اعطای دسترسی ورود به پنل
                </h3>
                <p style={{ margin: "4px 0 0", fontSize: "0.82rem", color: "var(--muted)" }}>
                  کاربر با ایمیل و رمز عبور تعریف‌شده می‌تواند وارد پنل خود شود.
                </p>
              </div>
              <button type="button" className="btn ghost" onClick={() => setCreateOpen(false)}>
                <X size={16} />
              </button>
            </div>
            <div className="modal-body" style={{ display: "grid", gap: 12 }}>
              <div>
                <label>نام و نام خانوادگی: *</label>
                <input
                  value={newFullName}
                  onChange={(e) => setNewFullName(e.target.value)}
                  placeholder="مثلاً: علی محمدی"
                />
              </div>
              <div className="form-grid-2">
                <div>
                  <label>ایمیل ورود به پنل: *</label>
                  <input
                    type="email"
                    dir="ltr"
                    value={newEmail}
                    onChange={(e) => setNewEmail(e.target.value)}
                    placeholder="user@alborz.ir"
                  />
                </div>
                <div>
                  <label>شماره تماس:</label>
                  <input
                    dir="ltr"
                    value={newPhone}
                    onChange={(e) => setNewPhone(e.target.value)}
                    placeholder="0912..."
                  />
                </div>
              </div>
              <div className="form-grid-2">
                <div>
                  <label>نقش اولیه در سیستم: *</label>
                  <select value={newRoleCode} onChange={(e) => setNewRoleCode(e.target.value as RoleCode)}>
                    {(catalog?.roles || [])
                      .filter((r) => r.role_code !== "CUSTOMER_B2B")
                      .map((r) => (
                        <option key={r.role_code} value={r.role_code}>
                          {r.role_label_fa}
                        </option>
                      ))}
                  </select>
                </div>
                <div>
                  <label>رمز عبور اولیه (حداقل ۸ کاراکتر): *</label>
                  <input
                    type="text"
                    dir="ltr"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                  />
                </div>
              </div>
            </div>
            <div className="modal-footer">
              <button type="button" className="btn ghost" onClick={() => setCreateOpen(false)}>
                انصراف
              </button>
              <button type="button" className="btn success" disabled={savingUser} onClick={() => void handleCreateUser()}>
                <Plus size={15} /> {savingUser ? "در حال ایجاد..." : "ایجاد حساب و فعال‌سازی ورود"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* مودال ویرایش مشخصات / نقش / رمز کاربر */}
      {editTarget && (
        <div className="modal-backdrop" onClick={() => setEditTarget(null)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 520 }}>
            <div className="modal-header">
              <div>
                <h3 style={{ margin: 0 }}>ویرایش کاربر — {editTarget.full_name}</h3>
                <p style={{ margin: "4px 0 0", fontSize: "0.82rem", color: "var(--muted)" }} dir="ltr">
                  {editTarget.email}
                </p>
              </div>
              <button type="button" className="btn ghost" onClick={() => setEditTarget(null)}>
                <X size={16} />
              </button>
            </div>
            <div className="modal-body" style={{ display: "grid", gap: 12 }}>
              <div className="form-grid-2">
                <div>
                  <label>نام و نام خانوادگی:</label>
                  <input value={editFullName} onChange={(e) => setEditFullName(e.target.value)} />
                </div>
                <div>
                  <label>شماره تماس:</label>
                  <input dir="ltr" value={editPhone} onChange={(e) => setEditPhone(e.target.value)} />
                </div>
              </div>
              <div className="form-grid-2">
                <div>
                  <label>نقش اولیه:</label>
                  <select value={editRoleCode} onChange={(e) => setEditRoleCode(e.target.value as RoleCode)}>
                    {(catalog?.roles || []).map((r) => (
                      <option key={r.role_code} value={r.role_code}>
                        {r.role_label_fa}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label>وضعیت دسترسی ورود به پنل:</label>
                  <select
                    value={editIsActive ? "ACTIVE" : "BLOCKED"}
                    onChange={(e) => setEditIsActive(e.target.value === "ACTIVE")}
                  >
                    <option value="ACTIVE">فعال (مجاز به ورود)</option>
                    <option value="BLOCKED">مسدود (عدم اجازه ورود)</option>
                  </select>
                </div>
              </div>
              <div>
                <label>تغییر رمز عبور (اختیاری — در صورت نیاز وارد کنید):</label>
                <input
                  type="text"
                  dir="ltr"
                  value={editPassword}
                  onChange={(e) => setEditPassword(e.target.value)}
                  placeholder="حداقل ۸ کاراکتر..."
                />
              </div>
            </div>
            <div className="modal-footer">
              <button type="button" className="btn ghost" onClick={() => setEditTarget(null)}>
                انصراف
              </button>
              <button type="button" className="btn success" disabled={savingUser} onClick={() => void handleUpdateUser()}>
                <CheckCircle2 size={15} /> {savingUser ? "در حال ذخیره..." : "ذخیره تغییرات"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* مودال ماتریس دسترسی ماژول‌ها */}
      {permTarget && catalog && (
        <div className="modal-backdrop" onClick={() => setPermTarget(null)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 760 }}>
            <div className="modal-header">
              <div>
                <h3 style={{ margin: 0, display: "flex", alignItems: "center", gap: 8 }}>
                  <KeyRound size={18} /> مدیریت دسترسی ماژول‌ها — {permTarget.full_name}
                </h3>
                <p style={{ margin: "4px 0 0", fontSize: "0.82rem", color: "var(--muted)" }}>
                  نقش پایه: <b>{permTarget.role_label_fa}</b> • مجوزهای نقش پایه به صورت پیش‌فرض فعال هستند و می‌توانید دسترسی به هر ماژول دیگر را اضافه کنید.
                </p>
              </div>
              <button type="button" className="btn ghost" onClick={() => setPermTarget(null)}>
                <X size={16} />
              </button>
            </div>
            <div className="modal-body" style={{ display: "grid", gap: 12, maxHeight: "65vh", overflowY: "auto" }}>
              {catalog.modules.map((m) => {
                const roleDefaults = new Set(roleMap.get(permTarget.role_code) || []);
                return (
                  <div key={m.key} className="sub-panel">
                    <div style={{ fontWeight: 800, fontSize: 13.5, marginBottom: 4 }}>{m.title_fa}</div>
                    <div style={{ fontSize: 11.5, color: "var(--muted)", marginBottom: 8 }}>{m.description_fa}</div>
                    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))", gap: 6 }}>
                      {m.permissions.map((p) => {
                        const fromRole = roleDefaults.has(p.code);
                        const isExtra = selectedExtraPerms.includes(p.code);
                        const checked = fromRole || isExtra;
                        return (
                          <label
                            key={p.code}
                            style={{
                              display: "flex",
                              alignItems: "center",
                              gap: 8,
                              padding: "6px 8px",
                              borderRadius: 8,
                              background: checked ? "#eff6ff" : "#fff",
                              border: checked ? "1px solid #93c5fd" : "1px solid #e2e8f0",
                              cursor: fromRole ? "default" : "pointer",
                              fontSize: 12,
                              margin: 0,
                            }}
                          >
                            <input
                              type="checkbox"
                              checked={checked}
                              disabled={fromRole}
                              onChange={() => toggleExtraPerm(p.code)}
                              style={{ width: 15, height: 15, minHeight: 15 }}
                            />
                            <span style={{ flex: 1 }}>{p.label_fa}</span>
                            {fromRole && (
                              <span className="badge ok" style={{ fontSize: 10 }}>
                                نقش پایه
                              </span>
                            )}
                          </label>
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </div>
            <div className="modal-footer">
              <button type="button" className="btn ghost" onClick={() => setPermTarget(null)}>
                انصراف
              </button>
              <button
                type="button"
                className="btn success"
                disabled={savingPerms}
                onClick={() => void handleSavePermissions()}
              >
                <CheckCircle2 size={15} /> {savingPerms ? "در حال ذخیره..." : "ذخیره دسترسی‌های کاربر"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function UsersPage() {
  return (
    <ErpShell
      title="کاربران، دسترسی‌های ورود و اتوماسیون داخلی"
      subtitle="مدیریت حساب‌های کاربری ورود به پنل، نقش‌های اولیه و ماتریس دسترسی ماژول‌ها"
    >
      {(user) => <UsersAndAutomationBoard user={user} />}
    </ErpShell>
  );
}

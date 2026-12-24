"use client";

import { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { ErpShell } from "@/components/ErpShell";
import { apiFetch, formatJalaliDateTime } from "@/lib/api";
import type { AuditLogItem } from "@/lib/types";

function AuditBoard() {
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<AuditLogItem[]>("/api/v1/internal/audit-logs?limit=60")
      .then(setLogs)
      .catch((e) => setErr(e instanceof Error ? e.message : "خطا"));
  }, []);

  return (
    <div className="card featured">
      <h3>
        <ShieldCheck size={16} color="var(--lapis)" /> گزارش وقایع امنیتی تغییرناپذیر (فقط مدیرعامل)
      </h3>
      {err ? (
        <div className="alert-banner err">{err}</div>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>عملیات</th>
                <th>نقش کاربر</th>
                <th>نوع موجودیت</th>
                <th>زمان (شمسی)</th>
                <th>جزئیات تغییر</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((l) => (
                <tr key={l.id}>
                  <td>
                    <span className="badge info">{l.action}</span>
                  </td>
                  <td>
                    <code>{l.actor_role}</code>
                  </td>
                  <td>{l.resource_type}</td>
                  <td>{formatJalaliDateTime(l.created_at)}</td>
                  <td>
                    <code>{JSON.stringify(l.after_state || {})}</code>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default function AuditPage() {
  return (
    <ErpShell
      title="ثبت وقایع امنیتی (Audit Log)"
      subtitle="ممیزی تغییرناپذیر تمامی عملیات حساس مالی، لیتوگرافی، تولید و خروج بار"
    >
      {() => <AuditBoard />}
    </ErpShell>
  );
}

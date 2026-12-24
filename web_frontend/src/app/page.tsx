"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { PersianBrandEmblem } from "@/components/PersianMotif";
import { apiFetch } from "@/lib/api";
import type { UserSummary } from "@/lib/types";

export default function HomePage() {
  const router = useRouter();

  useEffect(() => {
    let active = true;
    apiFetch<UserSummary>("/api/v1/auth/me")
      .then((user) => {
        if (!active) return;
        router.replace(user.role_code === "CUSTOMER_B2B" ? "/portal" : "/erp");
      })
      .catch(() => {
        if (active) router.replace("/login");
      });
    return () => {
      active = false;
    };
  }, [router]);

  return (
    <main
      style={{
        minHeight: "100vh",
        display: "grid",
        placeItems: "center",
        padding: 24,
      }}
    >
      <div className="card" style={{ textAlign: "center", padding: "28px 36px" }}>
        <div style={{ display: "inline-flex", marginBottom: 12 }}>
          <PersianBrandEmblem size={44} />
        </div>
        <div style={{ fontWeight: 800, fontSize: 15, color: "var(--ink)" }}>
          سامانه جامع PrintPack SaaS
        </div>
        <div style={{ color: "var(--muted)", fontSize: 12.5, marginTop: 4 }}>
          در حال بررسی اعتبار نشست و سطح دسترسی...
        </div>
      </div>
    </main>
  );
}

import type { Metadata } from "next";
import "@fontsource-variable/vazirmatn";
import "./globals.css";

export const metadata: Metadata = {
  title: "سامانه جامع PrintPack 2026 | ERP، پیش‌چاپ و MES کارخانه چاپ و سلفون",
  description:
    "پلتفرم یکپارچه مدیریت کارخانه چاپ لیبل و بسته‌بندی سلفون (CRM، مهندسی فروش، لیتوگرافی، انبار رول، MES کف کارگاه و باسکول COA)",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="fa" dir="rtl">
      <body>{children}</body>
    </html>
  );
}

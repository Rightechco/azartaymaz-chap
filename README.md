# PrintPack ERP SaaS — هسته یکپارچه کارخانه چاپ لیبل و بسته‌بندی سلفون

پیاده‌سازی فاز اول معماری جامع (**Multi-Tenant SaaS**) با **Python FastAPI**، آماده اتصال به **Next.js (Web)**، **Flutter (Mobile & Workshop Tablet)** و لایه **AI**.

## قابلیت‌های پیاده‌سازی‌شده در فاز ۱
- **Multi-Tenant SaaS Onboarding (`/api/v1/saas/tenants/onboard`):** ثبت کارخانه جدید به همراه تنظیمات مستقل و مدیرعامل اولیه.
- **Dual Auth (`/api/v1/auth/*`):** پشتیبانی هم‌زمان از **HttpOnly Cookie** برای وب (Next.js) و **JWT Bearer + Refresh Token Rotation** برای موبایل/تبلت (Flutter).
- **ماتریس RBAC (گام ۹) و Audit Log:** پیاده‌سازی دقیق ۱۰ نقش سازمانی (از جمله تفکیک `ACCOUNTANT_OFFICIAL` و `FINANCE_MANAGER`، محدودیت `own_customers_only` برای `SALES_EXPERT`، و تفکیک کامل `CUSTOMER_B2B`).
- **کدینگ پایه و مهندسی مواد (`/api/v1/internal/master-data/*`):** فیلم، مرکب، حلال، چسب، کلیشه، سیلندر (با پایش عمر مفید ۸۰۰ هزار متر)، قالب دایکات و ماشین‌آلات.
- **CRM و هشدار Re-order (`/api/v1/internal/crm/*`):** ثبت و امتیازدهی سرنخ‌ها، پیگیری سمپل‌کیت، تبدیل به مشتری و هشدار خودکار چرخه مصرف.
- **موتور فرمولاسیون قیمت و پیش‌فاکتور (`/api/v1/internal/pricing/*`):** چیدمان بهینه Across/Around، محاسبه پرت راه‌اندازی و تولید با `Decimal`، تبدیل واحد دوگانه (`Area × μm × Density ÷ 1000`)، قیمت ریال/کیلوگرم + ریال/لیبل + ریال/متر طول و مخفی‌سازی خودکار بهای تمام‌شده و حاشیه سود از فروشنده و مشتری.
- **درگاه ایزوله مشتریان B2B (`/api/v1/portal/*`):** دسترسی مستقل مشتری فقط به پیش‌فاکتورها (بدون ضایعات و بهای داخلی) و ابزارهای فعال خودش.
- **لایه AI (`/api/v1/internal/ai/*`):** تحلیل اولویت خرید مجدد و مشاور چیدمان کم‌ضایعات.

## اجرای سریع با Docker
```bash
docker compose up --build
```
مستندات تعاملی API (Swagger): `http://localhost:8000/docs`

from __future__ import annotations

import uuid
from dataclasses import dataclass
from enum import StrEnum


class RoleCode(StrEnum):
    """Organizational roles defined in Step 9 of the factory architecture document."""

    CEO_ADMIN = "CEO_ADMIN"
    SALES_EXPERT = "SALES_EXPERT"
    PREPRESS_DESIGNER = "PREPRESS_DESIGNER"
    PRODUCTION_PLANNER = "PRODUCTION_PLANNER"
    MACHINE_OPERATOR = "MACHINE_OPERATOR"
    QC_INSPECTOR = "QC_INSPECTOR"
    WAREHOUSE_KEEPER = "WAREHOUSE_KEEPER"
    ACCOUNTANT_OFFICIAL = "ACCOUNTANT_OFFICIAL"
    FINANCE_MANAGER = "FINANCE_MANAGER"
    CUSTOMER_B2B = "CUSTOMER_B2B"


class UserType(StrEnum):
    INTERNAL = "INTERNAL"
    EXTERNAL_B2B = "EXTERNAL_B2B"


ROLE_LABELS_FA: dict[RoleCode, str] = {
    RoleCode.CEO_ADMIN: "مدیرعامل / مدیر سیستم",
    RoleCode.SALES_EXPERT: "کارشناس بازاریابی و فروش",
    RoleCode.PREPRESS_DESIGNER: "مسئول لیتوگرافی و طراحی",
    RoleCode.PRODUCTION_PLANNER: "مدیر برنامه‌ریزی و تولید",
    RoleCode.MACHINE_OPERATOR: "اپراتور دستگاه (چاپ / لمینت / برش)",
    RoleCode.QC_INSPECTOR: "بازرس کنترل کیفیت (QC)",
    RoleCode.WAREHOUSE_KEEPER: "انباردار (مواد و محصول)",
    RoleCode.ACCOUNTANT_OFFICIAL: "حسابدار رسمی",
    RoleCode.FINANCE_MANAGER: "مدیر مالی (رسمی و مدیریتی)",
    RoleCode.CUSTOMER_B2B: "مشتری (کاربر پنل B2B)",
}


ROLE_PERMISSIONS: dict[RoleCode, set[str]] = {
    RoleCode.CEO_ADMIN: {"*"},
    RoleCode.SALES_EXPERT: {
        "master_data:read",
        "crm:lead:read_own",
        "crm:lead:write",
        "crm:sample:manage",
        "crm:customer:read_own",
        "crm:customer:write",
        "pricing:calculate",
        "pricing:proforma:create",
        "pricing:proforma:read_own",
        "pricing:submit_spec_approval",
        "ai:view_forecasts",
        "ai:copilot",
    },
    RoleCode.PREPRESS_DESIGNER: {
        "master_data:read",
        "master_data:tooling:write",
        "prepress:read",
        "prepress:approve_technical",
        "tooling:manage",
        "ai:copilot",
    },
    RoleCode.PRODUCTION_PLANNER: {
        "master_data:read",
        "master_data:write",
        "planning:read",
        "planning:issue_job_card",
        "mrp:read",
        "ai:view_forecasts",
        "ai:copilot",
    },
    RoleCode.MACHINE_OPERATOR: {
        "master_data:read",
        "mes:operate_station",
    },
    RoleCode.QC_INSPECTOR: {
        "master_data:read",
        "qc:inspect",
        "qc:approve_fai",
        "qc:approve_curing",
        "qc:approve_coa",
        "ai:copilot",
    },
    RoleCode.WAREHOUSE_KEEPER: {
        "master_data:read",
        "master_data:write",
        "warehouse:roll_in",
        "warehouse:weigh_final",
        "warehouse:dispatch",
        "ai:copilot",
    },
    RoleCode.ACCOUNTANT_OFFICIAL: {
        "finance:tax_book:read",
        "finance:tax_book:write",
        "finance:moadian:send",
        "finance:approve_prepayment",
        "ai:copilot",
    },
    RoleCode.FINANCE_MANAGER: {
        "crm:customer:read_all",
        "pricing:proforma:read_all",
        "pricing:view_cost_formula",
        "finance:tax_book:read",
        "finance:tax_book:write",
        "finance:management_book:read",
        "finance:management_book:write",
        "finance:moadian:send",
        "finance:approve_prepayment",
        "finance:approve_dispatch_release",
        "ai:view_forecasts",
        "ai:copilot",
    },
    RoleCode.CUSTOMER_B2B: {
        "portal:order:read_own",
        "portal:proforma:read_own",
        "portal:reorder",
        "portal:proof:sign",
    },
}


# Modular permission catalog: add new ERP modules here so they automatically appear
# in the Users & Permissions management panel.
PERMISSION_MODULES: list[dict[str, object]] = [
    {
        "key": "orders",
        "title_fa": "ثبت سفارش و قیمت‌گذاری",
        "description_fa": "محاسبه متراژ و پرت، ثبت فرم سفارش، مشاهده پیش‌فاکتورها و فرمول بها",
        "permissions": [
            {"code": "pricing:calculate", "label_fa": "محاسبه هوشمند قیمت و پیشنهاد دستگاه"},
            {"code": "pricing:proforma:create", "label_fa": "صدور پیش‌فاکتور"},
            {"code": "pricing:proforma:read_own", "label_fa": "مشاهده پیش‌فاکتورهای خود"},
            {"code": "pricing:proforma:read_all", "label_fa": "مشاهده همه پیش‌فاکتورها"},
            {"code": "pricing:submit_spec_approval", "label_fa": "ارسال سفارش برای تایید"},
            {"code": "pricing:view_cost_formula", "label_fa": "مشاهده فرمول بهای تمام‌شده"},
        ],
    },
    {
        "key": "prepress",
        "title_fa": "طراحی، پیش‌ازچاپ و لیتوگرافی",
        "description_fa": "دریافت فرم سفارش بدون قیمت، آپلود فایل، پری‌فلایت و مدیریت کلیشه/قالب",
        "permissions": [
            {"code": "prepress:read", "label_fa": "مشاهده کارتابل طراحی و لیتوگرافی"},
            {"code": "prepress:approve_technical", "label_fa": "تایید فنی فایل و انتشار شیت تاییدیه"},
            {"code": "tooling:manage", "label_fa": "مدیریت آماده بودن قالب و کلیشه"},
            {"code": "master_data:tooling:write", "label_fa": "ثبت و ویرایش سیلندر و قالب جدید"},
        ],
    },
    {
        "key": "machines_planning",
        "title_fa": "دستگاه‌ها و برنامه‌ریزی تولید",
        "description_fa": "مدیریت اطلاعات پایه دستگاه‌ها و متریال، صدور برگه کارگاه و MRP",
        "permissions": [
            {"code": "master_data:read", "label_fa": "مشاهده دستگاه‌ها و اطلاعات پایه"},
            {"code": "master_data:write", "label_fa": "ویرایش دستگاه‌ها و متریال"},
            {"code": "planning:read", "label_fa": "مشاهده برنامه تولید و برگه‌های کارگاه"},
            {"code": "planning:issue_job_card", "label_fa": "صدور برگه کارگاه تولید"},
            {"code": "mrp:read", "label_fa": "مشاهده نیاز مواد اولیه (MRP)"},
        ],
    },
    {
        "key": "mes_qc",
        "title_fa": "تولید کارگاهی (MES) و کنترل کیفیت (QC)",
        "description_fa": "ثبت عملیات اپراتور دستگاه، تایید اولین نمونه، خشک‌کن و گواهی کیفیت",
        "permissions": [
            {"code": "mes:operate_station", "label_fa": "ثبت عملیات ایستگاه چاپ و برش"},
            {"code": "qc:inspect", "label_fa": "بازرسی کنترل کیفیت"},
            {"code": "qc:approve_fai", "label_fa": "تایید نمونه اولیه (FAI)"},
            {"code": "qc:approve_curing", "label_fa": "تایید اتاق خشک‌کن (Curing)"},
            {"code": "qc:approve_coa", "label_fa": "صدور گواهی کیفیت نهایی (COA)"},
        ],
    },
    {
        "key": "warehouse",
        "title_fa": "انبار کاغذ، رول و ارسال",
        "description_fa": "ورود رول مادر، توزین نهایی محصول و ترخیص و ارسال",
        "permissions": [
            {"code": "warehouse:roll_in", "label_fa": "ثبت ورود و مصرف رول انبار"},
            {"code": "warehouse:weigh_final", "label_fa": "توزین و بسته‌بندی محصول نهایی"},
            {"code": "warehouse:dispatch", "label_fa": "ارسال و خروج کالا از انبار"},
        ],
    },
    {
        "key": "finance",
        "title_fa": "مالی، حسابداری و سامانه مودیان",
        "description_fa": "دفتر رسمی و مدیریتی، چک‌های صیادی، تایید پیش‌پرداخت و مودیان",
        "permissions": [
            {"code": "finance:tax_book:read", "label_fa": "مشاهده دفتر رسمی و مالیاتی"},
            {"code": "finance:tax_book:write", "label_fa": "ثبت سند در دفتر رسمی"},
            {"code": "finance:management_book:read", "label_fa": "مشاهده دفتر مدیریتی (غیررسمی)"},
            {"code": "finance:management_book:write", "label_fa": "ثبت سند در دفتر مدیریتی"},
            {"code": "finance:moadian:send", "label_fa": "ارسال فاکتور به سامانه مودیان"},
            {"code": "finance:approve_prepayment", "label_fa": "تایید گیت مالی و پیش‌پرداخت"},
            {"code": "finance:approve_dispatch_release", "label_fa": "مجوز مالی ترخیص و ارسال"},
        ],
    },
    {
        "key": "crm",
        "title_fa": "مشتریان و تماس‌ها (CRM)",
        "description_fa": "مدیریت سرنخ‌ها، مشتریان، نمونه‌گیری و تماس‌ها",
        "permissions": [
            {"code": "crm:lead:read_own", "label_fa": "مشاهده سرنخ‌های خود"},
            {"code": "crm:lead:write", "label_fa": "ثبت و ویرایش سرنخ"},
            {"code": "crm:sample:manage", "label_fa": "مدیریت درخواست نمونه"},
            {"code": "crm:customer:read_own", "label_fa": "مشاهده مشتریان خود"},
            {"code": "crm:customer:read_all", "label_fa": "مشاهده همه مشتریان"},
            {"code": "crm:customer:write", "label_fa": "ثبت و ویرایش مشتری"},
        ],
    },
    {
        "key": "ai",
        "title_fa": "دستیار هوشمند و تحلیل‌ها",
        "description_fa": "چت و تحلیل هوشمند سفارش‌ها، فروش و پیش‌بینی مصرف",
        "permissions": [
            {"code": "ai:copilot", "label_fa": "استفاده از دستیار هوشمند"},
            {"code": "ai:view_forecasts", "label_fa": "مشاهده پیش‌بینی‌ها و آنومالی‌ها"},
        ],
    },
    {
        "key": "admin",
        "title_fa": "کاربران، دسترسی‌ها و گزارش ممیزی",
        "description_fa": "ایجاد حساب کاربری ورود به پنل، تخصیص نقش و مجوزها، گزارش تغییرات",
        "permissions": [
            {"code": "admin:users:manage", "label_fa": "مدیریت کاربران و دسترسی‌های ورود"},
            {"code": "admin:audit:read", "label_fa": "مشاهده گزارش ممیزی و رویدادها"},
            {"code": "admin:settings:write", "label_fa": "تغییر تنظیمات کلان سامانه"},
        ],
    },
    {
        "key": "portal",
        "title_fa": "پورتال مشتریان (B2B)",
        "description_fa": "دسترسی‌های پنل اختصاصی مشتریان بیرونی",
        "permissions": [
            {"code": "portal:order:read_own", "label_fa": "مشاهده سفارش‌های خود در پورتال"},
            {"code": "portal:proforma:read_own", "label_fa": "مشاهده پیش‌فاکتورهای خود"},
            {"code": "portal:reorder", "label_fa": "ثبت سفارش تکراری"},
            {"code": "portal:proof:sign", "label_fa": "امضای دیجیتال نمونه چاپی"},
        ],
    },
]


@dataclass(frozen=True)
class ActorContext:
    """Authenticated user context extracted from JWT/Cookie and validated against DB."""

    user_id: uuid.UUID
    tenant_id: uuid.UUID
    role: RoleCode
    user_type: UserType
    email: str
    full_name: str
    customer_id: uuid.UUID | None = None
    extra_permissions: frozenset[str] = frozenset()

    @property
    def permissions(self) -> set[str]:
        return ROLE_PERMISSIONS.get(self.role, set()) | set(self.extra_permissions)

    def has_permission(self, permission: str) -> bool:
        perms = self.permissions
        return "*" in perms or permission in perms

    @property
    def is_internal(self) -> bool:
        return self.user_type == UserType.INTERNAL and self.role != RoleCode.CUSTOMER_B2B

    @property
    def can_view_cost_formula(self) -> bool:
        return self.has_permission("pricing:view_cost_formula")

    @property
    def own_customers_only(self) -> bool:
        return self.role == RoleCode.SALES_EXPERT

    @property
    def hide_customer_identity(self) -> bool:
        return self.role == RoleCode.MACHINE_OPERATOR

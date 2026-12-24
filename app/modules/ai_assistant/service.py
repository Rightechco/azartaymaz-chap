from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.ai_assistant.schemas import (
    AIChatRequest,
    AIChatResponse,
    AnomalyCategory,
    AnomalySeverity,
    ExecutiveBriefResponse,
    FactoryAnomalyItem,
)
from app.modules.crm.models import Customer
from app.modules.finance.models import (
    FinancialInvoice,
    JobCostingSnapshot,
    SayadiCheck,
)
from app.modules.master_data.models import ToolingAsset
from app.modules.mes.models import InkDispenseLog, ProductionStationLog
from app.modules.orders.models import JobCard, SalesOrder
from app.modules.warehouse.models import InventoryRoll
from app.security.rbac import ActorContext


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


async def analyze_factory_anomalies(
    db: AsyncSession, tenant_id: uuid.UUID
) -> list[FactoryAnomalyItem]:
    """Scans live factory operational data across all 4 phases and returns active anomalies."""
    anomalies: list[FactoryAnomalyItem] = []
    today = date.today()

    # 1. Tooling & Cylinder Lifecycles
    toolings = (
        await db.scalars(
            select(ToolingAsset).where(ToolingAsset.tenant_id == tenant_id)
        )
    ).all()
    for t in toolings:
        rated = Decimal(t.rated_life_meters or 800_000)
        used = Decimal(t.used_meters or 0)
        usage_pct = (used / rated) * Decimal("100") if rated > 0 else Decimal("0")
        if t.health_status in {"NEEDS_RECHROME", "NEEDS_REPLACEMENT", "DAMAGED"}:
            anomalies.append(
                FactoryAnomalyItem(
                    id=f"tool-{t.id}",
                    title=f"هشدار بحرانی ابزار: {t.name} ({t.code})",
                    severity=AnomalySeverity.CRITICAL,
                    category=AnomalyCategory.MAINTENANCE,
                    description=f"ابزار در وضعیت '{t.health_status}' قرار دارد و کارکرد آن به {usage_pct:.1f}٪ رسیده است.",
                    root_cause_fa="رسیدن به انتهای عمر استاندارد سیلندر هلیو / استهلاک کلیشه فتوپلیمر در اثر تیراژ بالا.",
                    recommended_action_fa="توقف استفاده در سفارش‌های جدید، ارسال فوری جهت تجدید روکش کروم سخت یا ساخت کلیشه جدید.",
                    related_entity=t.code,
                )
            )
        elif usage_pct >= Decimal(str(t.lifecycle_alert_threshold_pct or "85")):
            anomalies.append(
                FactoryAnomalyItem(
                    id=f"tool-warn-{t.id}",
                    title=f"نزدیک به آستانه استهلاک: {t.name} ({t.code})",
                    severity=AnomalySeverity.WARNING,
                    category=AnomalyCategory.MAINTENANCE,
                    description=f"کارکرد ابزار به {usage_pct:.1f}٪ ({used:,.0f} از {rated:,.0f} متر) رسیده است.",
                    root_cause_fa="مصرف مداوم در سفارش‌های تکراری بدون عملیات پیشگیرانه پولیش یا بازسازی.",
                    recommended_action_fa="برنامه‌ریزی رزرو زمان پولیش در شیفت تعمیرات و آماده‌سازی سفارش ساخت سیلندر یدک.",
                    related_entity=t.code,
                )
            )

    # 2. Warehouse Inventory & Corona Shelf Life
    rolls = (
        await db.scalars(
            select(InventoryRoll).where(
                InventoryRoll.tenant_id == tenant_id,
                InventoryRoll.status.in_(["IN_STOCK", "REMNANT"]),
            )
        )
    ).all()
    for r in rolls:
        if r.corona_expiry_date:
            days_to_expiry = (r.corona_expiry_date - today).days
            if days_to_expiry < 0:
                anomalies.append(
                    FactoryAnomalyItem(
                        id=f"corona-exp-{r.id}",
                        title=f"انقضای جرقه کرونا (Corona Treatment): رول {r.roll_barcode}",
                        severity=AnomalySeverity.CRITICAL,
                        category=AnomalyCategory.QUALITY,
                        description=f"تاریخ درمان کرونای رول {abs(days_to_expiry)} روز پیش منقضی شده است.",
                        root_cause_fa="ماندن طولانی‌مدت فیلم BOPP/CPP در انبار و کاهش انرژی سطحی (Dyne level < 38).",
                        recommended_action_fa="تست دین با قلم تستر قبل از بارگذاری روی ماشین، در صورت افت کشش سطحی انجام جرقه مجدد (Re-corona) پای دستگاه.",
                        related_entity=r.roll_barcode,
                    )
                )
            elif days_to_expiry <= 30:
                anomalies.append(
                    FactoryAnomalyItem(
                        id=f"corona-warn-{r.id}",
                        title=f"نزدیک به انقضای کرونا: رول {r.roll_barcode}",
                        severity=AnomalySeverity.WARNING,
                        category=AnomalyCategory.INVENTORY,
                        description=f"تنها {days_to_expiry} روز تا انقضای اثر جرقه کرونای این رول باقی مانده است.",
                        root_cause_fa="راکد ماندن رول در انبار مواد اولیه.",
                        recommended_action_fa="اولویت‌دهی در برنامه هفتگی APS جهت مصرف سریع‌تر در سفارش‌های سازگار.",
                        related_entity=r.roll_barcode,
                    )
                )

    # 3. MES Production & Scrap Anomaly
    st_logs = (
        await db.scalars(
            select(ProductionStationLog).where(
                ProductionStationLog.tenant_id == tenant_id
            )
        )
    ).all()
    for log in st_logs:
        prod_m = Decimal(log.produced_meters or 0)
        scrap_m = Decimal(log.scrap_meters or 0)
        total_m = prod_m + scrap_m
        scrap_pct = (scrap_m / total_m * Decimal("100")) if total_m > 0 else Decimal("0")
        if scrap_pct > Decimal("4.5") and total_m > 200:
            anomalies.append(
                FactoryAnomalyItem(
                    id=f"scrap-{log.id}",
                    title=f"ضایعات غیرعادی تولید در ایستگاه {log.station_type}",
                    severity=AnomalySeverity.WARNING,
                    category=AnomalyCategory.QUALITY,
                    description=f"درصد ضایعات ثبت‌شده {scrap_pct:.1f}٪ ({scrap_m:,.0f} متر ضایعات) بیش از حد مجاز استاندارد است.",
                    root_cause_fa="عدم انطباق رجیستر رنگ در سرعت بالا، کشش نامتعادل وب یا نوسان دمای خشک‌کن.",
                    recommended_action_fa="کالیبراسیون سنسورهای فتوسل رجیستر و کنترل ویسکوزیته مرکب‌های چاپ.",
                    related_entity=f"LOG-{log.id}",
                )
            )
        if (log.downtime_minutes or 0) >= 30:
            anomalies.append(
                FactoryAnomalyItem(
                    id=f"downtime-{log.id}",
                    title=f"توقف طولانی در ایستگاه {log.station_type}: {log.downtime_reason or 'نامشخص'}",
                    severity=AnomalySeverity.INFO,
                    category=AnomalyCategory.SCHEDULE,
                    description=f"توقف به مدت {log.downtime_minutes} دقیقه ثبت شده است: {log.downtime_notes or '-'}",
                    root_cause_fa=f"طولانی شدن زمان تعویض کار یا نقص فنی ({log.downtime_reason}).",
                    recommended_action_fa="بهینه‌سازی توالی کارها با ماژول APS بر اساس طیف رنگی یکسان جهت حذف شستشوی تشتک مرکب.",
                    related_entity=f"LOG-{log.id}",
                )
            )

    # 4. Treasury, Sayadi Checks & Credit Control
    bounced_checks = (
        await db.scalars(
            select(SayadiCheck, Customer)
            .join(Customer, Customer.id == SayadiCheck.customer_id)
            .where(
                SayadiCheck.tenant_id == tenant_id,
                SayadiCheck.status == "BOUNCED",
            )
        )
    ).all()
    for chk in bounced_checks:
        anomalies.append(
            FactoryAnomalyItem(
                id=f"chk-bounced-{chk.id}",
                title=f"چک صیادی برگشتی: {chk.bank_name} ({chk.sayadi_id_16})",
                severity=AnomalySeverity.CRITICAL,
                category=AnomalyCategory.FINANCIAL,
                description=f"چک مشتری به مبلغ {Decimal(chk.amount_irr):,.0f} ریال برگشت خورده و اعتبار مشتری قفل است.",
                root_cause_fa="عدم کفایت موجودی در سامانه صیاد بانک مرکزی.",
                recommended_action_fa="توقف کامل صدور کارت تولید و خروج هرگونه بارنامه انبار تا تسویه نقدی یا رفع مسدودی توسط مدیرعامل.",
                related_entity=chk.sayadi_id_16,
            )
        )

    # 5. Job Costing Over-runs
    costings = (
        await db.scalars(
            select(JobCostingSnapshot).where(
                JobCostingSnapshot.tenant_id == tenant_id,
                JobCostingSnapshot.cost_variance_irr > 0,
            )
        )
    ).all()
    for c in costings:
        anomalies.append(
            FactoryAnomalyItem(
                id=f"cost-overrun-{c.id}",
                title=f"انحراف نامساعد بهای تمام‌شده کارت تولید",
                severity=AnomalySeverity.WARNING,
                category=AnomalyCategory.FINANCIAL,
                description=f"بهای تمام‌شده واقعی مبلغ {Decimal(c.cost_variance_irr):,.0f} ریال از برآورد اولیه پیش‌فاکتور فراتر رفته است.",
                root_cause_fa="افزایش مصرف فیلم یا مرکب واقعی و ساعت توقف بالاتر از استاندارد فرمولاسیون قیمت.",
                recommended_action_fa="بازنگری در درصد پرت راه‌اندازی دستگاه و اصلاح پارامترهای موتور محاسبه‌گر برای سفارش‌های آتی.",
                related_entity=str(c.job_card_id),
            )
        )

    # Sort: CRITICAL first, then WARNING, then INFO
    order_map = {AnomalySeverity.CRITICAL: 0, AnomalySeverity.WARNING: 1, AnomalySeverity.INFO: 2}
    anomalies.sort(key=lambda a: order_map.get(a.severity, 99))
    return anomalies


async def generate_executive_brief(
    db: AsyncSession, tenant_id: uuid.UUID
) -> ExecutiveBriefResponse:
    """Computes full 360° factory health score and strategic summary for management."""
    anomalies = await analyze_factory_anomalies(db, tenant_id)

    # Score calculation
    crit_count = sum(1 for a in anomalies if a.severity == AnomalySeverity.CRITICAL)
    warn_count = sum(1 for a in anomalies if a.severity == AnomalySeverity.WARNING)
    score = max(20, min(100, 100 - (crit_count * 15) - (warn_count * 5)))

    # Station telemetry
    st_logs = (
        await db.scalars(
            select(ProductionStationLog).where(ProductionStationLog.tenant_id == tenant_id)
        )
    ).all()
    tot_prod = sum((Decimal(l.produced_meters or 0) for l in st_logs), Decimal("0"))
    tot_scrap = sum((Decimal(l.scrap_meters or 0) for l in st_logs), Decimal("0"))
    tot_m = tot_prod + tot_scrap
    scrap_rate = (tot_scrap / tot_m * Decimal("100")) if tot_m > 0 else Decimal("0")
    tot_downtime = sum((l.downtime_minutes or 0 for l in st_logs), 0)

    # Financial telemetry
    invs = (
        await db.scalars(
            select(FinancialInvoice).where(
                FinancialInvoice.tenant_id == tenant_id,
                FinancialInvoice.status != "CANCELLED",
            )
        )
    ).all()
    tot_sales = sum((Decimal(i.subtotal_irr) for i in invs), Decimal("0"))
    tot_receivables = sum((Decimal(i.remaining_balance_irr) for i in invs), Decimal("0"))

    # Headline & Strategic actions
    if score >= 85:
        headline = "وضعیت کارخانه پایدار و در شاخص‌های بهره‌وری مطلوب است."
    elif score >= 65:
        headline = f"عملیات جاری کارخانه نیازمند توجه به {crit_count} موضوع بحرانی و {warn_count} هشدار است."
    else:
        headline = f"وضعیت کارخانه نیازمند مداخله فوری مدیریتی به دلیل وجود {crit_count} گلوگاه بحرانی است."

    recommendations: list[str] = []
    if crit_count > 0:
        recommendations.append("بررسی فوری وضعیت چک‌های صیادی برگشتی و توقف ارسال بار به مشتریان مسدود.")
    if any(a.category == AnomalyCategory.QUALITY for a in anomalies):
        recommendations.append("تست مجدد دین رول‌های دارای انقضای کرونا و کالیبراسیون چسبندگی مرکب پای دستگاه.")
    if scrap_rate > Decimal("3.0"):
        recommendations.append(f"نرخ ضایعات ({scrap_rate:.1f}٪) بالاتر از حد مجاز است؛ توالی کارهای هم‌عرض در APS فعال شود.")
    if tot_receivables > Decimal("500000000"):
        recommendations.append("پیگیری وصول مطالبات باز فاکتورهای رسمی پیش از تایید سفارش‌های تیراژ جدید.")
    if not recommendations:
        recommendations.append("روند تولید، کیفیت و جریان نقدینگی در تطابق کامل با استانداردهای فاز ۱ تا ۴ قرار دارد.")

    return ExecutiveBriefResponse(
        factory_health_score=score,
        status_headline_fa=headline,
        oee_summary={
            "total_produced_meters": f"{tot_prod:,.0f}",
            "total_scrap_meters": f"{tot_scrap:,.0f}",
            "scrap_rate_pct": f"{scrap_rate:.2f}",
            "total_downtime_minutes": tot_downtime,
        },
        production_volume_summary={
            "active_station_logs": len(st_logs),
            "jumbo_remnant_rolls": len(
                (
                    await db.scalars(
                        select(InventoryRoll.id).where(InventoryRoll.tenant_id == tenant_id)
                    )
                ).all()
            ),
        },
        financial_impact_summary={
            "total_invoiced_subtotal_irr": f"{tot_sales:,.0f}",
            "open_receivables_irr": f"{tot_receivables:,.0f}",
            "critical_anomalies_count": crit_count,
        },
        top_anomalies=anomalies[:5],
        strategic_recommendations_fa=recommendations,
    )


async def process_ai_copilot_chat(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    actor: ActorContext,
    request: AIChatRequest,
) -> AIChatResponse:
    """Answers industrial questions in Persian by inspecting real factory DB state and generating deep analytical responses."""
    msg = request.message.strip().lower()
    now_utc = datetime.now(timezone.utc)

    # Real telemetry data extraction
    anomalies = await analyze_factory_anomalies(db, tenant_id)
    crit_count = sum(1 for a in anomalies if a.severity == AnomalySeverity.CRITICAL)

    st_logs = (
        await db.scalars(
            select(ProductionStationLog).where(ProductionStationLog.tenant_id == tenant_id)
        )
    ).all()
    tot_prod_m = sum((Decimal(l.produced_meters or 0) for l in st_logs), Decimal("0"))
    tot_scrap_m = sum((Decimal(l.scrap_meters or 0) for l in st_logs), Decimal("0"))
    tot_downtime_min = sum((l.downtime_minutes or 0 for l in st_logs), 0)
    scrap_pct = (
        (tot_scrap_m / (tot_prod_m + tot_scrap_m) * Decimal("100"))
        if (tot_prod_m + tot_scrap_m) > 0
        else Decimal("0")
    )

    remnant_rolls = (
        await db.scalars(
            select(InventoryRoll).where(
                InventoryRoll.tenant_id == tenant_id,
                InventoryRoll.roll_kind == "REMNANT",
                InventoryRoll.remaining_length_m > 0,
            )
        )
    ).all()

    toolings = (
        await db.scalars(select(ToolingAsset).where(ToolingAsset.tenant_id == tenant_id))
    ).all()
    orders = (
        await db.scalars(select(SalesOrder).where(SalesOrder.tenant_id == tenant_id))
    ).all()
    costings = (
        await db.scalars(select(JobCostingSnapshot).where(JobCostingSnapshot.tenant_id == tenant_id))
    ).all()
    customers = (
        await db.scalars(select(Customer).where(Customer.tenant_id == tenant_id))
    ).all()
    bounced_checks = (
        await db.scalars(
            select(SayadiCheck).where(
                SayadiCheck.tenant_id == tenant_id,
                SayadiCheck.status == "BOUNCED",
            )
        )
    ).all()

    # Intent classification
    is_oee = any(w in msg for w in ["oee", "راندمان", "توقف", "ضایعات", "پرت", "خرابی"])
    is_warehouse = any(w in msg for w in ["انبار", "رول", "ته‌مانده", "کرونا", "جامبو", "موجودی"])
    is_finance = any(w in msg for w in ["سود", "بهای تمام", "هزینه", "قیمت", "زیان", "درآمد", "فاکتور"])
    is_credit = any(w in msg for w in ["چک", "صیاد", "اعتبار", "مسدود", "بدهی", "تسویه"])
    is_tooling = any(w in msg for w in ["سیلندر", "کلیشه", "ابزار", "روکش", "کروم", "لیتوگرافی"])

    metrics_snap: dict[str, Any] = {
        "produced_meters": float(tot_prod_m),
        "scrap_meters": float(tot_scrap_m),
        "scrap_rate_pct": float(scrap_pct),
        "downtime_minutes": tot_downtime_min,
        "oee_estimate_pct": round(float(100 - scrap_pct), 1),
        "remnant_count": len(remnant_rolls),
        "remnant_rolls_available": len(remnant_rolls),
        "anomalies_count": len(anomalies),
        "bounced_checks": len(bounced_checks),
    }

    # Synthesize specialized response
    if is_oee:
        intent = "OEE_ANALYSIS"
        reply = (
            f"### گزارش و تحلیل هوشمند راندمان (OEE) و ضایعات خط تولید\n\n"
            f"- **کل متراژ تولیدی مفید:** `{tot_prod_m:,.0f} متر`\n"
            f"- **متراژ ضایعات ثبت‌شده:** `{tot_scrap_m:,.0f} متر`\n"
            f"- **نرخ میانگین ضایعات (Scrap Rate):** `{scrap_pct:.2f}٪` (حد مجاز استاندارد: کمتر از ۳.۵٪)\n"
            f"- **مجموع دقایق توقفات ثبت‌شده:** `{tot_downtime_min} دقیقه`\n\n"
            f"#### 🔍 ریشه‌یابی علل توقفات و توصیه‌های هوش مصنوعی:\n"
            f"1. **تعویض کار و شستشوی تشتک رنگ:** با اجرای زمان‌بندی هوشمند APS و چیدمان کارها بر اساس طیف رنگی یکسان (Color Spectrum Sequence)، تا **۴۰٪ از زمان توقف شستشو** کاسته خواهد شد.\n"
            f"2. **تنظیم رجیستر در شروع تیراژ:** ثبت سریع گیت FAI توسط بازرس QC و ممانعت از ادامه کار تا تایید چسبندگی (Scotch tape) از هدررفت متراژ در مرحله چاپ جلوگیری کرده است.\n"
        )
        prompts = [
            "پیش‌بینی نیاز به رول‌های ته‌مانده در انبار",
            "تحلیل سودآوری و بهای تمام‌شده واقعی سفارش‌ها",
            "وضعیت چک‌های صیادی و قفل اعتبار مشتریان",
        ]

    elif is_warehouse:
        intent = "WAREHOUSE_MRP_ANALYSIS"
        remnant_table = "\n".join(
            [
                f"| `{r.roll_barcode}` | عرض `{r.width_mm} mm` | باقیمانده `{Decimal(r.remaining_length_m):,.0f} m` | انقضای کرونا: `{r.corona_expiry_date or '-'}` |"
                for r in remnant_rolls[:5]
            ]
        )
        reply = (
            f"### تحلیل هوشمند موجودی انبار و رول‌های نیمه‌مصرف (MRP)\n\n"
            f"در حال حاضر **{len(remnant_rolls)} رول ته‌مانده (Remnant)** با متراژ معتبر در انبار موجود است که طبق الگوریتم هوشمند سیستم، در سفارش‌های جدید اولویت تخصیص دارند:\n\n"
            f"| بارکد رول | عرض رول | متراژ باقیمانده | وضعیت کرونا |\n"
            f"| :--- | :--- | :--- | :--- |\n"
            f"{remnant_table if remnant_table else '| موردی یافت نشد | - | - | - |'}\n\n"
            f"💡 **توصیه سیستم انبارداری هوشمند:** رول‌های دارای عرض ۸۰۰ و ۱۰۰۰ میلی‌متر بلافاصله با سفارش‌های فعال در ماژول برنامه‌ریزی مطابقت داده شوند تا از خواب سرمایه در انبار جلوگیری شود."
        )
        prompts = [
            "تحلیل راندمان OEE و ضایعات ماشین‌آلات",
            "استهلاک سیلندرها و هشدارهای تجدید کروم",
            "خلاصه ۳۶۰ درجه وضعیت کلی کارخانه",
        ]

    elif is_finance:
        intent = "FINANCIAL_JOB_COSTING_ANALYSIS"
        overruns = [c for c in costings if c.cost_variance_irr > 0]
        reply = (
            f"### تحلیل مالی، بهای تمام‌شده واقعی (Job Costing) و سودآوری\n\n"
            f"- **تعداد کارت‌های تولید با بهای تمام‌شده محاسبه‌شده:** `{len(costings)} سفارش`\n"
            f"- **تعداد سفارش‌ها با انحراف هزینه نامساعد:** `{len(overruns)} سفارش`\n\n"
            f"#### 📊 فرمولاسیون بهای تمام‌شده واقعی:\n"
            f"سیستم هزینه واقعی هر کارت را بر اساس چهار مولفه اصلی محاسبه کرده است:\n"
            f"1. **فیلم مصرفی واقعی:** کسر وزن از رول‌های انبار فاز ۳\n"
            f"2. **ضایعات واقعی:** متراژ پرت ثبت‌شده در لاگ ایستگاه‌ها\n"
            f"3. **مرکب و حلال خالص:** وزن تحویلی منهای برگشتی شیفت در آشپزخانه مرکب\n"
            f"4. **سربار ساعت کارکرد ماشین:** ساعت کارکرد دستگاه ضربدر نرخ سربار ساعتی منهای توقفات\n\n"
            f"✅ **نتیجه:** شفافیت کامل بین فاکتورهای رسمی و حاشیه سود پنهان مدیریتی بدون درز اطلاعات تجاری به اپراتورها."
        )
        prompts = [
            "وضعیت چک‌های صیادی و کنترل اعتبار مشتریان",
            "تحلیل OEE و علل ضایعات چاپ",
            "پیش‌بینی انقضای درمان کرونای رول‌ها",
        ]

    elif is_credit:
        intent = "CREDIT_AND_SAYADI_CHECKS"
        reply = (
            f"### پایش هوشمند اعتبار مشتریان و سامانه چک‌های صیادی\n\n"
            f"- **چک‌های صیادی برگشتی فعال:** `{len(bounced_checks)} فقره`\n"
            f"- **تعداد مشتریان مسدود اعتبار:** `{sum(1 for c in customers if c.credit_blocked)} مشتری`\n\n"
            f"🔒 **منطق گیت امنیتی سیستم:** به محض ثبت وضعیت 'برگشتی' برای یک چک یا فراتر رفتن بدهی باز از سقف اعتبار مصوب:\n"
            f"- صدور کارت تولید جدید (`Job Card`) به صورت خودکار قفل می‌شود.\n"
            f"- صدور حواله خروج انبار (`Dispatch Note`) متوقف می‌گردد.\n"
            f"- **رفع مسدودی فقط و فقط با کلید دسترسی مدیرعامل (CEO_ADMIN) امکان‌پذیر است.**"
        )
        prompts = [
            "خلاصه وضعیت کارخانه و امتیاز سلامت",
            "تحلیل سودآوری سفارش‌های اخیر",
            "پیش‌بینی دوره سفارش مجدد مشتریان",
        ]

    elif is_tooling:
        intent = "TOOLING_LIFECYCLE_RADAR"
        tooling_alerts = [
            t
            for t in toolings
            if (Decimal(t.used_meters or 0) / Decimal(t.rated_life_meters or 800000)) >= Decimal("0.85")
        ]
        reply = (
            f"### رادار پایش عمر مفید سیلندرها و کلیشه‌ها (Tooling Radar)\n\n"
            f"- **کل ابزارهای فعال در آرشیو کارخانه:** `{len(toolings)} عدد`\n"
            f"- **ابزارهای نیازمند تجدید کروم یا تعویض (>85% عمر):** `{len(tooling_alerts)} عدد`\n\n"
            f"⚙️ **موتور استهلاک فاز ۳:** با هر بار مصرف رول در ایستگاه‌های چاپ یا کات رول ته‌مانده، متراژ تولیدی از عمر مفید ابزار کسر می‌گردد تا از خرابی غیرمنتظره ترام‌های چاپ در حین تیراژ جلوگیری شود."
        )
        prompts = [
            "تحلیل راندمان OEE ماشین‌آلات",
            "بررسی موجودی رول‌های ته‌مانده",
            "خلاصه وضعیت اجرایی ۳۶۰ درجه کارخانه",
        ]

    else:
        intent = "EXECUTIVE_OVERVIEW"
        brief = await generate_executive_brief(db, tenant_id)
        reply = (
            f"### دستیار هوش مصنوعی صنعتی کارخانه چاپ و بسته‌بندی البرز\n\n"
            f"**امتیاز سلامت عملیاتی کارخانه:** `{brief.factory_health_score} از ۱۰۰`\n\n"
            f"> {brief.status_headline_fa}\n\n"
            f"#### 📈 شاخص‌های کلیدی لحظه‌ای:\n"
            f"- **متراژ کل تولید:** `{brief.oee_summary.get('total_produced_meters', '0')} متر`\n"
            f"- **نرخ ضایعات کارگاه:** `{brief.oee_summary.get('scrap_rate_pct', '0')}٪`\n"
            f"- **توقفات کارگاهی:** `{brief.oee_summary.get('total_downtime_minutes', 0)} دقیقه`\n"
            f"- **ناهنجاری‌های فعال نیازمند توجه:** `{len(anomalies)} مورد`\n\n"
            f"💡 برای بررسی دقیق‌تر هر بخش، می‌توانید سوالاتی مانند *«تحلیل راندمان OEE»*، *«رول‌های ته‌مانده»* یا *«کنترل اعتبار مشتریان»* را انتخاب فرمایید."
        )
        prompts = [
            "تحلیل راندمان OEE و بیشترین علل توقفات",
            "پیش‌بینی نیاز به رول‌های ته‌مانده در انبار",
            "تحلیل سودآوری و بهای تمام‌شده واقعی سفارش‌ها",
            "وضعیت چک‌های صیادی و قفل اعتبار مشتریان",
        ]

    return AIChatResponse(
        reply_fa=reply,
        intent=intent,
        suggested_prompts=prompts,
        metrics_snapshot=metrics_snap,
        severity="CRITICAL" if crit_count > 0 else "INFO",
        created_at=now_utc,
    )

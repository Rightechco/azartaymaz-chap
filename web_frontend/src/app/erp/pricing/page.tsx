"use client";

import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Building2,
  Calculator,
  CheckCircle2,
  Coins,
  FileCheck2,
  Layers,
  Printer,
  RefreshCw,
  Ruler,
  Search,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  UserPlus,
  X,
  Zap,
} from "lucide-react";
import Link from "next/link";
import { ErpShell } from "@/components/ErpShell";
import { apiFetch, formatIrr, formatNumberFa } from "@/lib/api";
import type {
  AzarTaimazOrderFormRequest,
  CustomerItem,
  MachineCutOption,
  MachineSelectionResponse,
  SalesOrder,
  UserSummary,
} from "@/lib/types";

export default function PricingPage() {
  return (
    <ErpShell
      title="فرم ثبت سفارش آذر تایماز و محاسبه هوشمند"
      subtitle="مطابق فرم رسمی کارخانه با پیشنهاد خودکار بهترین دستگاه و سیلندر، محاسبه متراژ رول، پیش‌نمایش چاپ و مودال قیمت‌گذاری"
    >
      {(user) => <AzarTaimazOrderFormView user={user} />}
    </ErpShell>
  );
}

const MACHINE_CYLINDERS: Record<string, { teeth: number; qty: number; circ: number; dist: number }[]> = {
  "دستگاه نیل‌پتر (NILPETER-FA4) ۹ رنگ": [
    { teeth: 104, qty: 9, circ: 330.2, dist: -8.75 },
    { teeth: 112, qty: 9, circ: 355.6, dist: -8.75 },
    { teeth: 116, qty: 9, circ: 368.3, dist: -8.75 },
    { teeth: 120, qty: 9, circ: 381.0, dist: -8.75 },
    { teeth: 126, qty: 9, circ: 400.5, dist: -5.5 },
    { teeth: 132, qty: 9, circ: 419.1, dist: -8.75 },
    { teeth: 140, qty: 9, circ: 444.5, dist: -8.75 },
    { teeth: 149, qty: 9, circ: 473.075, dist: -8.75 },
    { teeth: 158, qty: 9, circ: 501.65, dist: -8.75 },
    { teeth: 178, qty: 9, circ: 565.15, dist: -8.75 },
  ],
  "دستگاه زد بی اس (ZBS-PERPENDICULAR-10UNIT) ۱۰ یونیت": [
    { teeth: 60, qty: 10, circ: 190.5, dist: -5.9817 },
    { teeth: 62, qty: 7, circ: 196.85, dist: -5.98424 },
    { teeth: 68, qty: 9, circ: 215.9, dist: -5.98043 },
    { teeth: 70, qty: 7, circ: 222.25, dist: -5.978525 },
    { teeth: 75, qty: 8, circ: 238.125, dist: -5.9769375 },
    { teeth: 78, qty: 10, circ: 247.65, dist: -5.99313 },
    { teeth: 80, qty: 10, circ: 254.0, dist: -5.9944 },
    { teeth: 88, qty: 10, circ: 279.4, dist: -5.97916 },
    { teeth: 90, qty: 10, circ: 285.75, dist: -6.00075 },
    { teeth: 98, qty: 10, circ: 311.15, dist: -5.97408 },
    { teeth: 104, qty: 10, circ: 330.2, dist: -5.97662 },
  ],
  "دستگاه تس‌فلکس (TESFLEX-LATERAL-6UNIT) ۶ یونیت": [
    { teeth: 60, qty: 1, circ: 190.5, dist: 3.5 },
    { teeth: 68, qty: 6, circ: 215.9, dist: -5.4 },
    { teeth: 79, qty: 6, circ: 251.0, dist: -4.6 },
    { teeth: 94, qty: 6, circ: 349.25, dist: -6.07 },
    { teeth: 98, qty: 6, circ: 311.15, dist: -6.4 },
    { teeth: 110, qty: 6, circ: 349.25, dist: -6.5 },
  ],
  "دستگاه هانتک (HONTEC-460-10UNIT) ۱۰ رنگ": [
    { teeth: 64, qty: 10, circ: 203.2, dist: -5.98 },
    { teeth: 71, qty: 10, circ: 225.425, dist: -5.98 },
    { teeth: 78, qty: 10, circ: 247.65, dist: -5.98 },
    { teeth: 84, qty: 10, circ: 266.7, dist: -5.98 },
    { teeth: 90, qty: 10, circ: 285.75, dist: -5.98 },
    { teeth: 93, qty: 10, circ: 295.275, dist: -5.98 },
    { teeth: 98, qty: 10, circ: 311.15, dist: -5.98 },
    { teeth: 104, qty: 10, circ: 330.2, dist: -5.98 },
    { teeth: 109, qty: 10, circ: 346.075, dist: -5.98 },
    { teeth: 116, qty: 10, circ: 368.3, dist: -5.98 },
    { teeth: 120, qty: 10, circ: 381.0, dist: -5.98 },
    { teeth: 122, qty: 10, circ: 387.35, dist: -5.98 },
    { teeth: 140, qty: 10, circ: 444.5, dist: -5.98 },
  ],
};

interface PricingModelPreset {
  id: string;
  name: string;
  desc: string;
  materialPerM2Irr: number;
  printPerColorPerM2Irr: number;
  finishingPerM2Irr: number;
  profitMarginPct: number;
  volumeDiscountPct: number;
}

const PRICING_MODELS: PricingModelPreset[] = [
  {
    id: "ECONOMIC",
    name: "مدل اقتصادی (گلاسه استاندارد)",
    desc: "مناسب لیبل‌های کاغذی پرتیراژ با حاشیه سود رقابتی",
    materialPerM2Irr: 650_000,
    printPerColorPerM2Irr: 90_000,
    finishingPerM2Irr: 0,
    profitMarginPct: 15,
    volumeDiscountPct: 5,
  },
  {
    id: "PHARMA",
    name: "مدل دارویی و بهداشتی",
    desc: "دقت رنگ بالا، متریال صدفی/گلاسه + سلفون محافظ",
    materialPerM2Irr: 920_000,
    printPerColorPerM2Irr: 120_000,
    finishingPerM2Irr: 180_000,
    profitMarginPct: 20,
    volumeDiscountPct: 0,
  },
  {
    id: "LUXURY",
    name: "مدل لوکس و صادراتی (طلاکوب + یووی)",
    desc: "مناسب بسته‌بندی‌های ویژه با فویل و یووی برجسته",
    materialPerM2Irr: 1_250_000,
    printPerColorPerM2Irr: 150_000,
    finishingPerM2Irr: 420_000,
    profitMarginPct: 25,
    volumeDiscountPct: 0,
  },
  {
    id: "HIGH_VOLUME",
    name: "مدل تیراژ بالا (تخفیف حجمی)",
    desc: "سفارش‌های بالای ۱۰۰ هزار عدد با تخفیف پلکانی ۱۲٪",
    materialPerM2Irr: 620_000,
    printPerColorPerM2Irr: 75_000,
    finishingPerM2Irr: 100_000,
    profitMarginPct: 14,
    volumeDiscountPct: 12,
  },
];

function AzarTaimazOrderFormView({ user }: { user: UserSummary }) {
  // ۱. مشخصات عمومی فرم سفارش آذر تایماز
  const [orderTaker, setOrderTaker] = useState(user.full_name || "واحد فروش");
  const [orderDate, setOrderDate] = useState(new Date().toLocaleDateString("fa-IR"));
  const [customers, setCustomers] = useState<CustomerItem[]>([]);
  const [selectedCustomerId, setSelectedCustomerId] = useState<string | null>(null);
  const [customerSearchOpen, setCustomerSearchOpen] = useState(false);
  const [customerName, setCustomerName] = useState("");
  const [customerModalOpen, setCustomerModalOpen] = useState(false);
  const [newCustCompany, setNewCustCompany] = useState("");
  const [newCustContact, setNewCustContact] = useState("");
  const [newCustPhone, setNewCustPhone] = useState("");
  const [newCustIndustry, setNewCustIndustry] = useState("FOOD");
  const [newCustCreditLimit, setNewCustCreditLimit] = useState("0");
  const [creatingCustomer, setCreatingCustomer] = useState(false);
  const [productTitle, setProductTitle] = useState("");
  const [productCategory, setProductCategory] = useState("رول چاپدار");
  const [orderMode, setOrderMode] = useState("جدید");
  const [customerItemCode, setCustomerItemCode] = useState("");
  const [artworkSent, setArtworkSent] = useState(false);
  const [dieType, setDieType] = useState("روتاری");
  const [printSides, setPrintSides] = useState("طرح تک‌رو");
  const [bobbinSizeMm, setBobbinSizeMm] = useState(76);

  // ۲. متریال، زیره، چسب، تیراژ، معیار تطابق رنگ
  const [materialType, setMaterialType] = useState("کاغذ گلاسه چسب‌دار");
  const [linerType, setLinerType] = useState("گلاسین زرد");
  const [adhesiveType, setAdhesiveType] = useState("اکریلیک پایه آب (آکرونال)");
  const [quantityLabels, setQuantityLabels] = useState(50000);
  const [colorMatch, setColorMatch] = useState("نمونه");

  // ۳. ابعاد در طول سیلندر و عرض کاغذ + فواصل مابین (حداقل ۳ میل)
  const [cylinderLengthMm, setCylinderLengthMm] = useState(100);
  const [paperWidthMm, setPaperWidthMm] = useState(40);
  const [webWidthMode, setWebWidthMode] = useState<string>("AUTO");
  const [customWebWidthMm, setCustomWebWidthMm] = useState(320);
  const [gapCylinderMm, setGapCylinderMm] = useState(3);
  const [gapPaperMm, setGapPaperMm] = useState(3);
  const [labelsPerRoll, setLabelsPerRoll] = useState(1000);
  const [colorCount, setColorCount] = useState(4);
  const [rawRollLengthMeters, setRawRollLengthMeters] = useState(1000);

  // ۴. خدمات تکمیلی (سلفون، فویل، یووی) + سوابق آخرین قیمت
  const [laminationType, setLaminationType] = useState("ندارد");
  const [foilType, setFoilType] = useState("ندارد");
  const [foilColor, setFoilColor] = useState("طلایی");
  const [foilWidthMm, setFoilWidthMm] = useState(0);
  const [uvType, setUvType] = useState("ندارد");
  const [lastPriceIrr, setLastPriceIrr] = useState<number | "">("");
  const [lastPriceDate, setLastPriceDate] = useState("");

  // ۵. کادر مدیریت (دقیقاً مطابق فرم کاغذی آذر تایماز)
  const [assignedMachine, setAssignedMachine] = useState("دستگاه تس‌فلکس (TESFLEX-LATERAL-6UNIT) ۶ یونیت");
  const [selectedCylinder, setSelectedCylinder] = useState("سیلندر ۹۸ دنده (311.15mm | ارتجاعی -6.4٪)");
  const [allocatedPaperWidthMm, setAllocatedPaperWidthMm] = useState(320);
  const [impositionAround, setImpositionAround] = useState(3);
  const [impositionAcross, setImpositionAcross] = useState(7);

  // ۶. شرایط مالی و قیمت‌گذاری (همراه با مودال عوامل موثر)
  const [invoiceType, setInvoiceType] = useState<"OFFICIAL" | "UNOFFICIAL">("OFFICIAL");
  const [deliveryTimeText, setDeliveryTimeText] = useState("۷ روز کاری");
  const [plateToolingCostIrr, setPlateToolingCostIrr] = useState(25000000);
  const [paymentTermsText, setPaymentTermsText] = useState("۳۰٪ نقد، مابقی چک صیادی ۳۰ روزه");
  const [managementNotes, setManagementNotes] = useState("");
  const [manualUnitPriceIrr, setManualUnitPriceIrr] = useState<number | "">("");

  // وضعیت مودال قیمت‌گذاری
  const [pricingModalOpen, setPricingModalOpen] = useState(false);
  const [selectedPricingModel, setSelectedPricingModel] = useState<string>("ECONOMIC");
  const [factorMaterialM2Irr, setFactorMaterialM2Irr] = useState(650_000);
  const [factorPrintColorM2Irr, setFactorPrintColorM2Irr] = useState(90_000);
  const [factorFinishingM2Irr, setFactorFinishingM2Irr] = useState(0);
  const [factorProfitPct, setFactorProfitPct] = useState(15);
  const [factorDiscountPct, setFactorDiscountPct] = useState(5);

  // وضعیت محاسبه خودکار دستگاه و ارسال فرم
  const [recommending, setRecommending] = useState(false);
  const [machineRec, setMachineRec] = useState<MachineSelectionResponse | null>(null);
  const [activeCut, setActiveCut] = useState<MachineCutOption | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [rejectedOrders, setRejectedOrders] = useState<SalesOrder[]>([]);
  const [editingOrder, setEditingOrder] = useState<SalesOrder | null>(null);

  const loadOrderForRevision = useCallback((ord: SalesOrder) => {
    const f = (ord.order_form_details as Record<string, any>) || {};
    setEditingOrder(ord);
    setSelectedCustomerId(ord.customer_id);
    setCustomerName(ord.customer_name || String(f.customer_name || ""));
    setProductTitle(ord.product_title || String(f.product_title || ""));
    if (f.order_taker) setOrderTaker(String(f.order_taker));
    if (f.order_date) setOrderDate(String(f.order_date));
    if (f.product_category) setProductCategory(String(f.product_category));
    if (f.order_mode) setOrderMode(String(f.order_mode));
    if (f.customer_item_code !== undefined) setCustomerItemCode(String(f.customer_item_code || ""));
    if (f.artwork_sent_by_customer !== undefined) setArtworkSent(Boolean(f.artwork_sent_by_customer));
    if (f.die_type) setDieType(String(f.die_type));
    if (f.print_sides) setPrintSides(String(f.print_sides));
    if (f.bobbin_size_mm) setBobbinSizeMm(Number(f.bobbin_size_mm));
    if (f.material_type) setMaterialType(String(f.material_type));
    if (f.liner_type) setLinerType(String(f.liner_type));
    if (f.adhesive_type) setAdhesiveType(String(f.adhesive_type));
    setQuantityLabels(ord.quantity_labels || Number(f.quantity_labels || 50000));
    if (f.color_match_reference) setColorMatch(String(f.color_match_reference));
    if (f.cylinder_length_mm) setCylinderLengthMm(Number(f.cylinder_length_mm));
    if (f.paper_width_mm) setPaperWidthMm(Number(f.paper_width_mm));
    if (f.gap_cylinder_length_mm !== undefined) setGapCylinderMm(Number(f.gap_cylinder_length_mm));
    if (f.gap_paper_width_mm !== undefined) setGapPaperMm(Number(f.gap_paper_width_mm));
    if (f.labels_per_roll) setLabelsPerRoll(Number(f.labels_per_roll));
    if (f.lamination_type) setLaminationType(String(f.lamination_type));
    if (f.foil_type) setFoilType(String(f.foil_type));
    if (f.foil_color !== undefined) setFoilColor(String(f.foil_color || ""));
    if (f.foil_width_mm !== undefined) setFoilWidthMm(Number(f.foil_width_mm));
    if (f.uv_type) setUvType(String(f.uv_type));
    if (f.selected_cylinder) setSelectedCylinder(String(f.selected_cylinder));
    if (f.allocated_paper_width_mm) setAllocatedPaperWidthMm(Number(f.allocated_paper_width_mm));
    if (f.imposition_around) setImpositionAround(Number(f.imposition_around));
    if (f.imposition_across) setImpositionAcross(Number(f.imposition_across));
    if (f.assigned_machine) setAssignedMachine(String(f.assigned_machine));
    if (ord.invoice_type) setInvoiceType(ord.invoice_type);
    if (ord.delivery_time_text) setDeliveryTimeText(ord.delivery_time_text);
    if (ord.plate_and_tooling_cost_irr) setPlateToolingCostIrr(Number(ord.plate_and_tooling_cost_irr));
    if (ord.payment_terms_text) setPaymentTermsText(ord.payment_terms_text);
    if (ord.management_notes !== undefined) setManagementNotes(ord.management_notes || "");
    if (f.manual_unit_price_irr !== undefined && f.manual_unit_price_irr !== null) {
      setManualUnitPriceIrr(Number(f.manual_unit_price_irr));
    }
    setSuccessMsg(null);
    setError(null);
  }, []);

  const refreshRejectedOrders = useCallback(async () => {
    try {
      const allOrders = await apiFetch<SalesOrder[]>("/api/v1/internal/orders");
      const rejected = allOrders.filter(
        (o) =>
          o.station_status === "NEEDS_REVISION" ||
          Boolean((o.order_form_details as Record<string, any>)?.is_rejected)
      );
      setRejectedOrders(rejected);

      if (typeof window !== "undefined") {
        const params = new URLSearchParams(window.location.search);
        const editId = params.get("editOrderId");
        if (editId) {
          const found = allOrders.find((o) => o.id === editId);
          if (found) loadOrderForRevision(found);
        }
      }
    } catch {
      // ignore if user lacks orders list access
    }
  }, [loadOrderForRevision]);

  useEffect(() => {
    apiFetch<CustomerItem[]>("/api/v1/internal/crm/customers")
      .then(setCustomers)
      .catch(() => undefined);
    void refreshRejectedOrders();
  }, [refreshRejectedOrders]);

  const matchedCustomers =
    customerName.trim().length >= 3
      ? customers.filter((c) => {
          const q = customerName.trim().toLowerCase();
          return (
            c.company_name.toLowerCase().includes(q) ||
            (c.contact_name || "").toLowerCase().includes(q) ||
            (c.phone || "").includes(q)
          );
        })
      : [];

  async function handleCreateCustomerModal() {
    if (!newCustCompany.trim() || !newCustContact.trim() || !newCustPhone.trim()) {
      setError("لطفاً نام شرکت، نام رابط و شماره تماس مشتری را وارد نمایید.");
      return;
    }
    setCreatingCustomer(true);
    setError(null);
    try {
      const created = await apiFetch<CustomerItem>("/api/v1/internal/crm/customers", {
        method: "POST",
        json: {
          company_name: newCustCompany.trim(),
          contact_name: newCustContact.trim(),
          phone: newCustPhone.trim(),
          industry: newCustIndustry,
          credit_limit_irr: newCustCreditLimit || "0",
        },
      });
      setCustomers((prev) => [created, ...prev]);
      setSelectedCustomerId(created.id);
      setCustomerName(created.company_name);
      setCustomerModalOpen(false);
      setNewCustCompany("");
      setNewCustContact("");
      setNewCustPhone("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "خطا در ثبت مشتری جدید");
    } finally {
      setCreatingCustomer(false);
    }
  }

  function applyMachineOption(opt: MachineCutOption) {
    setActiveCut(opt);
    setAssignedMachine(opt.machine_name);
    setSelectedCylinder(
      `سیلندر ${opt.cylinder_teeth} دنده (${opt.cylinder_circumference_mm}mm | ارتجاعی ${opt.distortion_pct}٪)`
    );
    setAllocatedPaperWidthMm(opt.chosen_web_width_mm);
    setImpositionAround(opt.around_count);
    setImpositionAcross(opt.across_count);
  }

  const handleRecommendMachine = useCallback(async () => {
    if (paperWidthMm < 5 || cylinderLengthMm < 5 || quantityLabels < 1) return;
    setError(null);
    setRecommending(true);
    try {
      const candidateWidths =
        webWidthMode === "AUTO"
          ? null
          : webWidthMode === "CUSTOM"
          ? [Math.max(50, customWebWidthMm)]
          : [Number(webWidthMode)];

      const res = await apiFetch<MachineSelectionResponse>(
        "/api/v1/internal/pricing/recommend-machine",
        {
          method: "POST",
          json: {
            label_width_mm: paperWidthMm,
            label_length_mm: cylinderLengthMm,
            quantity_labels: quantityLabels,
            gap_across_mm: Math.max(3, gapPaperMm),
            gap_around_mm: Math.max(3, gapCylinderMm),
            color_count: colorCount,
            labels_per_roll: labelsPerRoll,
            raw_roll_length_meters: rawRollLengthMeters,
            candidate_web_widths_mm: candidateWidths,
          },
        }
      );
      setMachineRec(res);
      applyMachineOption(res.best_option);
    } catch (e) {
      setError(e instanceof Error ? e.message : "خطا در محاسبه بهترین دستگاه و برش");
    } finally {
      setRecommending(false);
    }
  }, [
    paperWidthMm,
    cylinderLengthMm,
    quantityLabels,
    gapPaperMm,
    gapCylinderMm,
    colorCount,
    labelsPerRoll,
    rawRollLengthMeters,
    webWidthMode,
    customWebWidthMm,
  ]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void handleRecommendMachine();
    }, 450);
    return () => clearTimeout(timer);
  }, [handleRecommendMachine]);

  const consumedAreaM2 = activeCut
    ? Number(activeCut.gross_area_m2)
    : Number((((cylinderLengthMm + gapCylinderMm) * (paperWidthMm + gapPaperMm) * quantityLabels) / 1_000_000).toFixed(2));

  function computeModalUnitPrice(): number {
    const rawM2Cost =
      factorMaterialM2Irr +
      factorPrintColorM2Irr * colorCount +
      factorFinishingM2Irr;
    const afterProfit = rawM2Cost * (1 + factorProfitPct / 100);
    const afterDiscount = afterProfit * (1 - factorDiscountPct / 100);
    const totalProductionIrr = consumedAreaM2 * afterDiscount;
    return Math.max(100, Math.round(totalProductionIrr / Math.max(1, quantityLabels)));
  }

  function getEstimatedUnitCost(): number {
    if (manualUnitPriceIrr) return Number(manualUnitPriceIrr);
    let substrateBase = 350;
    if (materialType.includes("صدفی")) substrateBase = 480;
    else if (materialType.includes("متالایز")) substrateBase = 620;
    else if (materialType.includes("شفاف")) substrateBase = 520;
    else if (materialType.includes("پی وی سی")) substrateBase = 550;
    else if (materialType.includes("حرارتی")) substrateBase = 380;

    let extraFinish = 0;
    if (laminationType.includes("براق")) extraFinish += 45;
    if (laminationType.includes("مات")) extraFinish += 55;
    if (foilType.includes("سرد")) extraFinish += 70;
    if (foilType.includes("گرم")) extraFinish += 95;
    if (uvType.includes("براق")) extraFinish += 35;
    if (uvType.includes("برجسته")) extraFinish += 65;
    if (uvType.includes("موضعی")) extraFinish += 50;

    let volumeFactor = 1.0;
    if (quantityLabels < 20000) volumeFactor = 1.25;
    else if (quantityLabels < 50000) volumeFactor = 1.1;
    else if (quantityLabels >= 100000) volumeFactor = 0.9;

    return Math.round((substrateBase + extraFinish) * volumeFactor * 10);
  }

  const estimatedUnit = getEstimatedUnitCost();
  const estimatedSubtotal = estimatedUnit * quantityLabels;
  const estimatedVat = invoiceType === "OFFICIAL" ? Math.round(estimatedSubtotal * 0.1) : 0;
  const estimatedGrandTotal = estimatedSubtotal + estimatedVat + (plateToolingCostIrr || 0);

  function selectPresetModel(preset: PricingModelPreset) {
    setSelectedPricingModel(preset.id);
    setFactorMaterialM2Irr(preset.materialPerM2Irr);
    setFactorPrintColorM2Irr(preset.printPerColorPerM2Irr);
    setFactorFinishingM2Irr(preset.finishingPerM2Irr);
    setFactorProfitPct(preset.profitMarginPct);
    setFactorDiscountPct(preset.volumeDiscountPct);
  }

  function applyModalPricingToOrder() {
    const calculatedUnit = computeModalUnitPrice();
    setManualUnitPriceIrr(calculatedUnit);
    setPricingModalOpen(false);
  }

  async function handleSubmitOrder() {
    if (!customerName.trim() || !productTitle.trim()) {
      setError("لطفاً نام شرکت و نام محصول را وارد نمایید.");
      return;
    }
    setError(null);
    setSuccessMsg(null);
    setSubmitting(true);

    const payload: AzarTaimazOrderFormRequest = {
      order_taker: orderTaker,
      order_date: orderDate,
      customer_id: selectedCustomerId,
      customer_name: customerName.trim(),
      product_title: productTitle.trim(),
      product_category: productCategory,
      order_mode: orderMode,
      customer_item_code: customerItemCode,
      artwork_sent_by_customer: artworkSent,
      die_type: dieType,
      print_sides: printSides,
      bobbin_size_mm: bobbinSizeMm,
      material_type: materialType,
      liner_type: linerType,
      adhesive_type: adhesiveType,
      quantity_labels: quantityLabels,
      color_match_reference: colorMatch,
      cylinder_length_mm: cylinderLengthMm,
      paper_width_mm: paperWidthMm,
      gap_cylinder_length_mm: activeCut ? Number(activeCut.actual_gap_around_mm) : gapCylinderMm,
      gap_paper_width_mm: gapPaperMm,
      labels_per_roll: labelsPerRoll,
      lamination_type: laminationType,
      foil_type: foilType,
      foil_color: foilColor,
      foil_width_mm: foilWidthMm,
      uv_type: uvType,
      last_price_irr: lastPriceIrr ? Number(lastPriceIrr) : null,
      last_price_date: lastPriceDate || null,
      selected_cylinder: selectedCylinder,
      allocated_paper_width_mm: allocatedPaperWidthMm,
      imposition_around: impositionAround,
      imposition_across: impositionAcross,
      assigned_machine: assignedMachine,
      invoice_type: invoiceType,
      delivery_time_text: deliveryTimeText,
      plate_and_tooling_cost_irr: plateToolingCostIrr || 0,
      payment_terms_text: paymentTermsText,
      management_notes: managementNotes || null,
      manual_unit_price_irr: manualUnitPriceIrr ? Number(manualUnitPriceIrr) : null,
    };

    try {
      if (editingOrder) {
        const order = await apiFetch<SalesOrder>(`/api/v1/internal/orders/${editingOrder.id}/form-order`, {
          method: "PUT",
          json: payload,
        });
        setSuccessMsg(
          `اصلاحات سفارش ${order.order_number} ثبت شد و مجدداً جهت تایید مبلغ به پنل مدیرعامل ارسال گردید.`
        );
        setEditingOrder(null);
        await refreshRejectedOrders();
      } else {
        const order = await apiFetch<SalesOrder>("/api/v1/internal/orders/form-order", {
          method: "POST",
          json: payload,
        });
        setSuccessMsg(`سفارش ${order.order_number} با موفقیت ثبت شد و جهت تایید مبلغ به پنل مدیرعامل ارسال گردید.`);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "خطا در ثبت فرم سفارش");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16, paddingBottom: 48 }}>
      {editingOrder && (
        <div
          className="alert-banner warn"
          style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 10 }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            <AlertTriangle size={18} />
            <div>
              <b>در حال اصلاح سفارش برگشتی {editingOrder.order_number}</b>
              <div style={{ fontSize: 12.5 }}>
                تغییرات اعلامی مدیرعامل:{" "}
                <b>
                  {editingOrder.ceo_approval_notes ||
                    (editingOrder.order_form_details as any)?.rejected_reason ||
                    "نیاز به بازبینی سفارش"}
                </b>
              </div>
            </div>
          </div>
          <button
            type="button"
            className="btn ghost sm"
            onClick={() => setEditingOrder(null)}
          >
            انصراف از ویرایش
          </button>
        </div>
      )}

      {!editingOrder && rejectedOrders.length > 0 && (
        <div className="card" style={{ borderRight: "4px solid var(--danger)", padding: 14 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8, marginBottom: 8 }}>
            <strong style={{ color: "var(--danger)", fontSize: 13.5, display: "flex", alignItems: "center", gap: 6 }}>
              <AlertTriangle size={16} /> سفارش‌های برگشتی از پنل مدیرعامل جهت اصلاح ({formatNumberFa(rejectedOrders.length)})
            </strong>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {rejectedOrders.map((ro) => (
              <div
                key={ro.id}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: 8,
                  background: "#fff5f5",
                  border: "1px solid #fecaca",
                  borderRadius: 8,
                  padding: "8px 12px",
                  fontSize: 12.5,
                }}
              >
                <div>
                  <code>{ro.order_number}</code> — <b>{ro.product_title}</b> ({ro.customer_name || "-"})
                  <div style={{ color: "#991b1b", fontSize: 11.5, marginTop: 2 }}>
                    نظر مدیرعامل: {ro.ceo_approval_notes || (ro.order_form_details as any)?.rejected_reason || "-"}
                  </div>
                </div>
                <button
                  type="button"
                  className="btn sm"
                  style={{ background: "#d97706", color: "#fff" }}
                  onClick={() => loadOrderForRevision(ro)}
                >
                  باز کردن جهت اصلاح
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {error && (
        <div className="alert-banner err">
          <AlertTriangle size={18} /> <span>{error}</span>
        </div>
      )}
      {successMsg && (
        <div className="alert-banner ok" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
          <div className="row">
            <CheckCircle2 size={20} color="var(--success)" />
            <span>{successMsg}</span>
          </div>
          <Link href="/erp/orders" className="btn sm success" style={{ textDecoration: "none" }}>
            مشاهده در کارتابل سفارشات
          </Link>
        </div>
      )}

      {/* چیدمان دو ستونه: فرم دقیق آذر تایماز در راست + پیش‌نمایش زنده و خلاصه مالی در چپ */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(360px, 1fr))",
          gap: 20,
          alignItems: "start",
        }}
      >
        {/* ستون راست: فرم رسمی سفارش آذر تایماز */}
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          {/* ۱. مشخصات سفارش و مشتری */}
          <div className="card featured">
            <div className="card-header">
              <h3>
                <Building2 size={17} color="var(--lapis)" /> ۱. فرم سفارش — مشخصات مشتری و محصول
              </h3>
              <input
                value={orderDate}
                onChange={(e) => setOrderDate(e.target.value)}
                style={{ width: 110, minHeight: 32, textAlign: "center", fontWeight: 700, fontSize: 12 }}
              />
            </div>

            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                flexWrap: "wrap",
                gap: 10,
                padding: "10px 12px",
                marginBottom: 12,
                borderRadius: 10,
                background: invoiceType === "OFFICIAL" ? "#eff6ff" : "#fefce8",
                border: invoiceType === "OFFICIAL" ? "1px solid #bfdbfe" : "1px solid #fde68a",
              }}
            >
              <div style={{ fontSize: 12.5, fontWeight: 800, color: "var(--ink)" }}>
                نوع ثبت فاکتور سفارش:
              </div>
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                <button
                  type="button"
                  className={`btn sm ${invoiceType === "OFFICIAL" ? "" : "outline"}`}
                  style={
                    invoiceType === "OFFICIAL"
                      ? { background: "var(--lapis)", color: "#fff", fontWeight: 700 }
                      : { background: "#fff" }
                  }
                  onClick={() => setInvoiceType("OFFICIAL")}
                >
                  فاکتور رسمی (+۱۰٪ ارزش افزوده)
                </button>
                <button
                  type="button"
                  className={`btn sm ${invoiceType === "UNOFFICIAL" ? "" : "outline"}`}
                  style={
                    invoiceType === "UNOFFICIAL"
                      ? { background: "#d97706", color: "#fff", fontWeight: 700 }
                      : { background: "#fff" }
                  }
                  onClick={() => setInvoiceType("UNOFFICIAL")}
                >
                  فاکتور غیر رسمی (مدیریتی — ۰٪)
                </button>
              </div>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 14, alignItems: "end" }}>
              <div>
                <label>سفارش گیرنده:</label>
                <input value={orderTaker} onChange={(e) => setOrderTaker(e.target.value)} style={{ fontSize: 12.5 }} />
              </div>
              <div style={{ position: "relative" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, marginBottom: 6 }}>
                  <label style={{ marginBottom: 0 }}>نام شرکت: *</label>
                  <button
                    type="button"
                    onClick={() => {
                      setNewCustCompany(customerName.trim());
                      setCustomerModalOpen(true);
                    }}
                    style={{
                      border: "none",
                      background: "transparent",
                      color: "var(--lapis)",
                      fontSize: "0.75rem",
                      fontWeight: 700,
                      cursor: "pointer",
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 3,
                      padding: 0,
                    }}
                  >
                    <UserPlus size={12} /> مشتری جدید
                  </button>
                </div>
                <div style={{ position: "relative" }}>
                  <input
                    value={customerName}
                    onFocus={() => setCustomerSearchOpen(true)}
                    onBlur={() => setTimeout(() => setCustomerSearchOpen(false), 180)}
                    onChange={(e) => {
                      setCustomerName(e.target.value);
                      setSelectedCustomerId(null);
                      setCustomerSearchOpen(true);
                    }}
                    placeholder="نام شرکت مشتری..."
                    style={{
                      paddingLeft: 28,
                      borderColor: selectedCustomerId ? "#16a34a" : undefined,
                    }}
                  />
                  <Search
                    size={14}
                    style={{
                      position: "absolute",
                      left: 10,
                      top: "50%",
                      transform: "translateY(-50%)",
                      color: "var(--muted)",
                      pointerEvents: "none",
                    }}
                  />
                </div>
                {customerSearchOpen && customerName.trim().length >= 3 && (
                  <div
                    style={{
                      position: "absolute",
                      top: "100%",
                      right: 0,
                      left: 0,
                      zIndex: 30,
                      marginTop: 4,
                      background: "var(--card-bg, #ffffff)",
                      border: "1px solid var(--border, #e2e8f0)",
                      borderRadius: 10,
                      boxShadow: "0 12px 28px rgba(15, 23, 42, 0.14)",
                      maxHeight: 220,
                      overflowY: "auto",
                    }}
                  >
                    {matchedCustomers.length === 0 ? (
                      <div style={{ padding: "10px 12px", fontSize: "0.8rem", color: "var(--muted)", display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                        <span>مشتری با «{customerName.trim()}» پیدا نشد</span>
                        <button
                          type="button"
                          className="btn ghost"
                          style={{ padding: "4px 8px", fontSize: "0.75rem" }}
                          onMouseDown={(e) => {
                            e.preventDefault();
                            setNewCustCompany(customerName.trim());
                            setCustomerSearchOpen(false);
                            setCustomerModalOpen(true);
                          }}
                        >
                          <UserPlus size={12} /> ثبت جدید
                        </button>
                      </div>
                    ) : (
                      matchedCustomers.map((c) => (
                        <button
                          key={c.id}
                          type="button"
                          onMouseDown={(e) => {
                            e.preventDefault();
                            setCustomerName(c.company_name);
                            setSelectedCustomerId(c.id);
                            setCustomerSearchOpen(false);
                          }}
                          style={{
                            width: "100%",
                            textAlign: "right",
                            border: "none",
                            background: selectedCustomerId === c.id ? "rgba(59,130,246,0.08)" : "transparent",
                            padding: "8px 12px",
                            cursor: "pointer",
                            borderBottom: "1px solid rgba(148,163,184,0.18)",
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                            gap: 8,
                          }}
                        >
                          <div>
                            <div style={{ fontWeight: 700, fontSize: "0.84rem", color: "var(--text)" }}>
                              {c.company_name}
                            </div>
                            <div style={{ fontSize: "0.74rem", color: "var(--muted)" }}>
                              {c.contact_name} — {c.phone}
                            </div>
                          </div>
                          <span style={{ fontSize: "0.72rem", color: "var(--accent)", fontWeight: 600 }}>
                            انتخاب
                          </span>
                        </button>
                      ))
                    )}
                  </div>
                )}
              </div>
              <div>
                <label>نوع محصول:</label>
                <select value={productCategory} onChange={(e) => setProductCategory(e.target.value)}>
                  <option value="رول چاپدار">رول - چاپدار</option>
                  <option value="رول ساده">رول - ساده</option>
                  <option value="لیبل خام (نمونه)">لیبل خام (نمونه)</option>
                  <option value="شیت چاپدار">شیت - چاپدار</option>
                  <option value="شیت ساده">شیت - ساده</option>
                  <option value="لیبل حرارتی">لیبل - حرارتی</option>
                </select>
              </div>
              <div style={{ gridColumn: "1 / -1" }}>
                <label>نام محصول: *</label>
                <input
                  value={productTitle}
                  onChange={(e) => setProductTitle(e.target.value)}
                  placeholder="نام لیبل / محصول..."
                  style={{ fontWeight: 700 }}
                />
              </div>
              <div>
                <label>کد کالا مشتری:</label>
                <input
                  value={customerItemCode}
                  onChange={(e) => setCustomerItemCode(e.target.value)}
                  placeholder="کد کالا در سیستم مشتری"
                  style={{ fontWeight: 700 }}
                />
              </div>
              <div>
                <label>وضعیت سفارش:</label>
                <select value={orderMode} onChange={(e) => setOrderMode(e.target.value)}>
                  <option value="جدید">جدید</option>
                  <option value="تکراری بدون تغییر">تکراری بدون تغییر</option>
                  <option value="تکراری با تغییر">تکراری با تغییر</option>
                </select>
              </div>
              <div>
                <label>طراحی توسط مشتری:</label>
                <select value={artworkSent ? "sent" : "not"} onChange={(e) => setArtworkSent(e.target.value === "sent")}>
                  <option value="not">ارسال نشده (طراحی آذر تایماز)</option>
                  <option value="sent">ارسال شده توسط مشتری</option>
                </select>
              </div>
            </div>
          </div>

          {/* ۲. متریال، تیراژ، ابعاد (طول سیلندر و عرض کاغذ) و فواصل مابین */}
          <div className="card">
            <div className="card-header">
              <h3>
                <Ruler size={17} color="var(--turquoise)" /> ۲. متریال، تیراژ و ابعاد (طول سیلندر / عرض کاغذ)
              </h3>
              <span className="badge turquoise">محاسبه خودکار دستگاه</span>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(185px, 1fr))", gap: 12, alignItems: "end" }}>
              <div>
                <label>نوع متریال:</label>
                <select value={materialType} onChange={(e) => setMaterialType(e.target.value)}>
                  <option value="کاغذ گلاسه چسب‌دار">کاغذ گلاسه چسب‌دار</option>
                  <option value="کاغذ گلاسه خام">کاغذ گلاسه خام</option>
                  <option value="فیلم صدفی">فیلم صدفی</option>
                  <option value="فیلم شفاف (ترنسپرنت)">فیلم شفاف (ترنسپرنت)</option>
                  <option value="فیلم متالایز">فیلم متالایز</option>
                  <option value="کاغذ حرارتی">کاغذ حرارتی</option>
                </select>
              </div>
              <div>
                <label>نوع زیره:</label>
                <select value={linerType} onChange={(e) => setLinerType(e.target.value)}>
                  <option value="گلاسین زرد">گلاسین زرد</option>
                  <option value="گلاسین سفید">گلاسین سفید</option>
                  <option value="فیلم شفاف PET">فیلم شفاف PET</option>
                </select>
              </div>
              <div>
                <label>نوع چسب:</label>
                <select value={adhesiveType} onChange={(e) => setAdhesiveType(e.target.value)}>
                  <option value="اکریلیک پایه آب (آکرونال)">اکریلیک پایه آب (آکرونال)</option>
                  <option value="هات‌ملت">هات‌ملت</option>
                  <option value="مخصوص (روغن موتور)">مخصوص (روغن موتور)</option>
                </select>
              </div>
              <div>
                <label>تیراژ: *</label>
                <input
                  type="number"
                  min={1}
                  value={quantityLabels}
                  onChange={(e) => setQuantityLabels(Math.max(1, Number(e.target.value)))}
                  style={{ fontWeight: 800, color: "var(--lapis)" }}
                />
              </div>
              <div>
                <label>معیار مطابقت رنگ:</label>
                <select value={colorMatch} onChange={(e) => setColorMatch(e.target.value)}>
                  <option value="نمونه">نمونه</option>
                  <option value="نظارت چاپ">نظارت چاپ</option>
                  <option value="مانیتور">مانیتور</option>
                </select>
              </div>
              <div>
                <label>تعداد رنگ چاپ:</label>
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={colorCount}
                  onChange={(e) => setColorCount(Math.max(1, Number(e.target.value)))}
                />
              </div>

              {/* ابعاد دقیقاً با عنوان فرم اصلی: طول سیلندر و عرض کاغذ */}
              <div>
                <label style={{ color: "var(--lapis)" }}>طول سیلندر (mm): *</label>
                <input
                  type="number"
                  min={5}
                  value={cylinderLengthMm}
                  onChange={(e) => setCylinderLengthMm(Number(e.target.value))}
                  style={{ fontWeight: 800, borderColor: "var(--lapis)" }}
                />
              </div>
              <div>
                <label style={{ color: "var(--lapis)" }}>عرض کاغذ (mm): *</label>
                <input
                  type="number"
                  min={5}
                  value={paperWidthMm}
                  onChange={(e) => setPaperWidthMm(Number(e.target.value))}
                  style={{ fontWeight: 800, borderColor: "var(--lapis)" }}
                />
              </div>
              <div>
                <label>فاصله در طول سیلندر (خودکار):</label>
                <div
                  style={{
                    height: 42,
                    padding: "0 12px",
                    borderRadius: 10,
                    border: "1.5px solid var(--turquoise-border)",
                    background: "linear-gradient(135deg, #f0fdfa 0%, #ecfeff 100%)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 8,
                    whiteSpace: "nowrap",
                  }}
                  title="(اندازه سیلندر ÷ عدد چیدمان) - ابعاد واقعی"
                >
                  <span className="num" dir="ltr" style={{ fontWeight: 900, fontSize: 13.5, color: "#0f766e" }}>
                    {activeCut ? activeCut.actual_gap_around_mm : gapCylinderMm} mm
                  </span>
                  <span style={{ fontSize: 11, color: "#0d9488", fontWeight: 700 }}>
                    حداقل ۳mm
                  </span>
                </div>
              </div>
              <div>
                <label>فاصله در عرض کاغذ (mm):</label>
                <input
                  type="number"
                  min={3}
                  step={0.5}
                  value={gapPaperMm}
                  onChange={(e) => setGapPaperMm(Math.max(3, Number(e.target.value)))}
                />
              </div>
              <div style={{ gridColumn: "span 2" }}>
                <label>خلاصه چیدمان محاسبه‌شده:</label>
                <div
                  style={{
                    height: 42,
                    padding: "0 14px",
                    borderRadius: 10,
                    border: "1px solid #cbd5e1",
                    background: "#f8fafc",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 10,
                    fontSize: 12.5,
                    fontWeight: 700,
                    color: "var(--ink)",
                    whiteSpace: "nowrap",
                  }}
                >
                  <span>
                    چیدمان: <b style={{ color: "var(--lapis)" }}>{impositionAround} در طول × {impositionAcross} در عرض</b>
                  </span>
                  <span>
                    عرض رول: <b style={{ color: "#0f766e" }}>{allocatedPaperWidthMm} mm</b>
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* ۳. سلفون، فویل، یووی، قالب و سوابق قیمت */}
          <div className="card">
            <h3>
              <Sparkles size={17} color="#d97706" /> ۳. سلفون، فویل، یووی و سوابق قیمت
            </h3>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: 12 }}>
              <div>
                <label>سلفون:</label>
                <select value={laminationType} onChange={(e) => setLaminationType(e.target.value)}>
                  <option value="ندارد">خاموش (ندارد)</option>
                  <option value="سلفون براق">سلفون براق</option>
                  <option value="سلفون مات">سلفون مات</option>
                </select>
              </div>
              <div>
                <label>فویل (نوع / رنگ / عرض):</label>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
                  <select value={foilType} onChange={(e) => setFoilType(e.target.value)}>
                    <option value="ندارد">خاموش</option>
                    <option value="فویل سرد">سرد</option>
                    <option value="فویل گرم">گرم</option>
                  </select>
                  <select value={foilColor} onChange={(e) => setFoilColor(e.target.value)} disabled={foilType === "ندارد"}>
                    <option value="طلایی">طلایی</option>
                    <option value="نقره ای">نقره‌ای</option>
                  </select>
                </div>
                {foilType !== "ندارد" && (
                  <input
                    type="number"
                    value={foilWidthMm}
                    onChange={(e) => setFoilWidthMm(Number(e.target.value))}
                    placeholder="عرض فویل (mm)"
                    style={{ marginTop: 6 }}
                  />
                )}
              </div>
              <div style={{ gridColumn: "1 / -1" }}>
                <label>یووی و نوع یووی (امکان انتخاب همزمان براق و مات):</label>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                  {[
                    "ندارد",
                    "یووی براق موضعی",
                    "یووی براق تمپلات",
                    "یووی براق برجسته",
                    "یووی مات برجسته",
                    "یووی مات موضعی",
                    "یووی مات تمپلات",
                  ].map((opt) => {
                    const selectedList = uvType === "ندارد" ? [] : uvType.split(" + ").filter(Boolean);
                    const isActive = opt === "ندارد" ? uvType === "ندارد" : selectedList.includes(opt);
                    return (
                      <button
                        key={opt}
                        type="button"
                        className={`btn sm ${isActive ? "" : "outline"}`}
                        style={
                          isActive
                            ? { background: "var(--lapis)", color: "#fff", fontSize: 11.5 }
                            : { background: "#fff", fontSize: 11.5 }
                        }
                        onClick={() => {
                          if (opt === "ندارد") {
                            setUvType("ندارد");
                            return;
                          }
                          const next = selectedList.includes(opt)
                            ? selectedList.filter((x) => x !== opt)
                            : [...selectedList, opt];
                          setUvType(next.length === 0 ? "ندارد" : next.join(" + "));
                        }}
                      >
                        {opt}
                      </button>
                    );
                  })}
                </div>
              </div>
              <div>
                <label>قالب و بوبین:</label>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
                  <select value={dieType} onChange={(e) => setDieType(e.target.value)}>
                    <option value="روتاری">قالب روتاری</option>
                    <option value="تخت">قالب تخت</option>
                  </select>
                  <select value={bobbinSizeMm} onChange={(e) => setBobbinSizeMm(Number(e.target.value))}>
                    <option value={76}>بوبین ۷۶</option>
                    <option value={40}>بوبین ۴۰</option>
                  </select>
                </div>
              </div>
              <div>
                <label>آخرین قیمت (ریال):</label>
                <input
                  type="number"
                  value={lastPriceIrr}
                  onChange={(e) => setLastPriceIrr(e.target.value ? Number(e.target.value) : "")}
                  placeholder="اختیاری"
                />
              </div>
              <div>
                <label>تاریخ آخرین قیمت:</label>
                <input
                  value={lastPriceDate}
                  onChange={(e) => setLastPriceDate(e.target.value)}
                  placeholder="مثلاً ۱۴۰۵/۰۵/۱۲"
                />
              </div>
            </div>
          </div>

          {/* ۴. کادر مدیریت (همیشه قابل مشاهده دقیقاً مطابق فرم کاغذی) */}
          <div
            className="card"
            style={{
              background: "linear-gradient(145deg, #f8fafc 0%, #f1f5f9 100%)",
              border: "1.5px solid #cbd5e1",
            }}
          >
            <div className="card-header" style={{ borderBottom: "1px solid #cbd5e1", paddingBottom: 10 }}>
              <h3>
                <ShieldCheck size={17} color="var(--lapis)" /> ۴. بخش مدیریت (سیلندر، عرض کاغذ، مونتاژ و دستگاه)
              </h3>
              <span className="badge info">پرشده توسط سیستم</span>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(185px, 1fr))", gap: 12 }}>
              <div>
                <label>دستگاه:</label>
                <select
                  value={assignedMachine}
                  onChange={(e) => {
                    const mName = e.target.value;
                    setAssignedMachine(mName);
                    const cyls = MACHINE_CYLINDERS[mName] || [];
                    if (cyls.length > 0) {
                      const c = cyls[0];
                      setSelectedCylinder(`سیلندر ${c.teeth} دنده (${c.circ}mm | ارتجاعی ${c.dist}٪)`);
                    }
                  }}
                  style={{ background: "#ffffff" }}
                >
                  {Object.keys(MACHINE_CYLINDERS).map((m) => (
                    <option key={m} value={m}>{m}</option>
                  ))}
                </select>
              </div>
              <div>
                <label>سیلندر:</label>
                <select
                  value={selectedCylinder}
                  onChange={(e) => setSelectedCylinder(e.target.value)}
                  style={{ background: "#ffffff" }}
                >
                  {(MACHINE_CYLINDERS[assignedMachine] || []).map((c) => {
                    const lbl = `سیلندر ${c.teeth} دنده (${c.circ}mm | ارتجاعی ${c.dist}٪)`;
                    return (
                      <option key={`${c.teeth}-${c.circ}`} value={lbl}>
                        {lbl} — {c.qty} عدد
                      </option>
                    );
                  })}
                  {!(MACHINE_CYLINDERS[assignedMachine] || []).some(
                    (c) => `سیلندر ${c.teeth} دنده (${c.circ}mm | ارتجاعی ${c.dist}٪)` === selectedCylinder
                  ) && <option value={selectedCylinder}>{selectedCylinder}</option>}
                </select>
              </div>
              <div>
                <label>عرض کاغذ (محاسبه خودکار / استاندارد):</label>
                <select value={webWidthMode} onChange={(e) => setWebWidthMode(e.target.value)} style={{ background: "#ffffff" }}>
                  <option value="AUTO">خودکار محاسبه‌شده ({allocatedPaperWidthMm} mm)</option>
                  {[170, 204, 255, 285, 340].map((w) => (
                    <option key={w} value={String(w)}>
                      عرض {w} میلی‌متر {w === 285 ? "(حداکثر ۶ و ۱۰ رنگ)" : "(برش استاندارد)"}
                    </option>
                  ))}
                  <option value="CUSTOM">عرض دلخواه...</option>
                </select>
                {webWidthMode === "CUSTOM" && (
                  <input
                    type="number"
                    min={50}
                    value={customWebWidthMm}
                    onChange={(e) => setCustomWebWidthMm(Number(e.target.value))}
                    style={{ marginTop: 6, background: "#ffffff" }}
                  />
                )}
              </div>
              <div>
                <label>متر مربع مورد نیاز:</label>
                <div className="sub-panel" style={{ fontWeight: 800, minHeight: 42, display: "flex", alignItems: "center" }}>
                  {consumedAreaM2} متر مربع
                </div>
              </div>
              <div>
                <label>مونتاژ (طول سیلندر × عرض کاغذ):</label>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
                  <input
                    type="number"
                    value={impositionAround}
                    onChange={(e) => setImpositionAround(Number(e.target.value))}
                    style={{ background: "#ffffff" }}
                    title="تعداد در طول سیلندر"
                  />
                  <input
                    type="number"
                    value={impositionAcross}
                    onChange={(e) => setImpositionAcross(Number(e.target.value))}
                    style={{ background: "#ffffff" }}
                    title="تعداد در عرض کاغذ"
                  />
                </div>
              </div>
              <div>
                <label>نوع فاکتور (قیمت):</label>
                <select
                  value={invoiceType}
                  onChange={(e) => setInvoiceType(e.target.value as "OFFICIAL" | "UNOFFICIAL")}
                  style={{ background: "#ffffff" }}
                >
                  <option value="OFFICIAL">رسمی (+۱۰٪ مالیات)</option>
                  <option value="UNOFFICIAL">غیر رسمی (۰٪ مالیات)</option>
                </select>
              </div>
              <div>
                <label>زمان تحویل:</label>
                <input value={deliveryTimeText} onChange={(e) => setDeliveryTimeText(e.target.value)} style={{ background: "#ffffff" }} />
              </div>
              <div>
                <label>هزینه کلیشه و قالب (ریال):</label>
                <input
                  type="number"
                  value={plateToolingCostIrr}
                  onChange={(e) => setPlateToolingCostIrr(Number(e.target.value))}
                  style={{ background: "#ffffff" }}
                />
              </div>
              <div>
                <label>تعداد در هر رول بدون ضایعات:</label>
                <input
                  type="number"
                  value={labelsPerRoll}
                  onChange={(e) => setLabelsPerRoll(Math.max(1, Number(e.target.value)))}
                  style={{ background: "#ffffff" }}
                />
              </div>
              <div>
                <label>طول هر رول خام مواد اولیه (متر):</label>
                <input
                  type="number"
                  min={100}
                  value={rawRollLengthMeters}
                  onChange={(e) => setRawRollLengthMeters(Math.max(100, Number(e.target.value)))}
                  style={{ background: "#ffffff" }}
                />
              </div>
              <div style={{ gridColumn: "1 / -1" }}>
                <label>شرایط پرداخت:</label>
                <input value={paymentTermsText} onChange={(e) => setPaymentTermsText(e.target.value)} style={{ background: "#ffffff" }} />
              </div>
              <div style={{ gridColumn: "1 / -1" }}>
                <label>توضیحات مدیریت:</label>
                <textarea rows={2} value={managementNotes} onChange={(e) => setManagementNotes(e.target.value)} style={{ background: "#ffffff" }} />
              </div>
            </div>
          </div>
        </div>

        {/* ستون چپ: پیشنهاد خودکار دستگاه + پیش‌نمایش چاپ + مودال قیمت‌گذاری */}
        <div style={{ display: "flex", flexDirection: "column", gap: 16, position: "sticky", top: 16 }}>
          {/* کارت دستگاه منتخب و محاسبه مصرف رول */}
          <div
            className="card"
            style={{
              background: "linear-gradient(135deg, #f0fdfa 0%, #eff6ff 100%)",
              border: "1.5px solid var(--turquoise-border)",
            }}
          >
            <div className="card-header">
              <h3 style={{ color: "var(--turquoise)" }}>
                <Zap size={17} /> پیشنهاد هوشمند دستگاه و رول
              </h3>
              <button
                type="button"
                className="btn outline sm"
                disabled={recommending}
                onClick={() => void handleRecommendMachine()}
              >
                {recommending ? "در حال محاسبه..." : "محاسبه مجدد"}
              </button>
            </div>

            {activeCut ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                <div style={{ fontWeight: 900, fontSize: 14.5, color: "var(--ink)" }}>
                  {activeCut.machine_name}
                </div>
                <div style={{ fontSize: 12, color: "var(--ink-2)" }}>
                  {activeCut.selection_reason_fa}
                </div>

                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
                  <div className="sub-panel">
                    <div style={{ fontSize: 11, color: "var(--muted)" }}>مونتاژ (طول سیلندر × عرض کاغذ):</div>
                    <b style={{ fontSize: 13.5 }}>
                      {activeCut.around_count} در طول × {activeCut.across_count} در عرض
                    </b>
                    <div style={{ fontSize: 11, color: "var(--lapis)" }}>
                      سیلندر {activeCut.cylinder_teeth} دنده (ارتجاعی {activeCut.distortion_pct}٪)
                    </div>
                  </div>
                  <div className="sub-panel">
                    <div style={{ fontSize: 11, color: "var(--muted)" }}>
                      رول {rawRollLengthMeters} متری مورد نیاز:
                    </div>
                    <b style={{ fontSize: 14.5, color: "var(--success)" }}>
                      {activeCut.raw_rolls_needed_ceil} رول ({activeCut.raw_rolls_needed_exact} دقیق)
                    </b>
                    <div style={{ fontSize: 11, color: "var(--muted)" }}>
                      عرض رول مادر: {activeCut.chosen_web_width_mm} mm
                    </div>
                  </div>
                  <div className="sub-panel" style={{ gridColumn: "1 / -1" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12 }}>
                      <span>متراژ مصرفی کل: <b style={{ color: "var(--lapis)" }}>{formatNumberFa(Number(activeCut.gross_linear_meters))} متر طول</b></span>
                      <span>مساحت: <b>{activeCut.gross_area_m2} m²</b></span>
                    </div>
                    <div style={{ fontSize: 11, color: "var(--muted)", marginTop: 3 }}>
                      خالص: {activeCut.net_linear_meters}m + راه‌اندازی دستگاه: {activeCut.setup_waste_meters}m + ضایعات چاپ: {activeCut.running_waste_meters}m
                    </div>
                  </div>
                </div>

                <PrintLayoutPreview
                  cut={activeCut}
                  labelWidthMm={paperWidthMm}
                  labelLengthMm={cylinderLengthMm}
                  gapAcrossMm={gapPaperMm}
                  productTitle={productTitle}
                  foilType={foilType}
                  uvType={uvType}
                  onSwapDimensions={() => {
                    setCylinderLengthMm(paperWidthMm);
                    setPaperWidthMm(cylinderLengthMm);
                  }}
                />

                {machineRec && machineRec.alternatives.length > 0 && (
                  <details style={{ fontSize: 12 }}>
                    <summary style={{ cursor: "pointer", fontWeight: 700, color: "var(--lapis)" }}>
                      مقایسه با سایر دستگاه‌ها و سیلندرهای نزدیک ({machineRec.alternatives.length} گزینه)
                    </summary>
                    <div className="table-wrap" style={{ marginTop: 8 }}>
                      <table>
                        <thead>
                          <tr>
                            <th>دستگاه</th>
                            <th>سیلندر</th>
                            <th>مونتاژ</th>
                            <th>متراژ کل</th>
                            <th>انتخاب</th>
                          </tr>
                        </thead>
                        <tbody>
                          {machineRec.alternatives.map((opt, idx) => (
                            <tr key={`${opt.machine_code}-${opt.cylinder_teeth}-${idx}`}>
                              <td>{opt.machine_code}</td>
                              <td>{opt.cylinder_teeth} دنده</td>
                              <td>{opt.around_count}×{opt.across_count}</td>
                              <td>{opt.gross_linear_meters}m</td>
                              <td>
                                <button
                                  type="button"
                                  className="btn sm outline"
                                  onClick={() => applyMachineOption(opt)}
                                >
                                  انتخاب
                                </button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </details>
                )}
              </div>
            ) : (
              <div style={{ color: "var(--muted)", fontSize: 12.5 }}>
                با وارد کردن ابعاد لیبل، دستگاه و پیش‌نمایش چاپ به صورت خودکار نمایش داده می‌شود.
              </div>
            )}
          </div>

          {/* کارت خلاصه قیمت و دکمه باز کردن مودال مدل‌های قیمتی */}
          <div className="card" style={{ borderTop: "3px solid var(--success)" }}>
            <div className="card-header">
              <h3>
                <Coins size={17} color="var(--success)" /> جمع‌بندی قیمت سفارش
              </h3>
              <button
                type="button"
                className="btn sm outline"
                onClick={() => setPricingModalOpen(true)}
              >
                <SlidersHorizontal size={14} /> مدل‌ها و عوامل قیمت‌گذاری
              </button>
            </div>

            <div style={{ display: "grid", gap: 8, fontSize: 13 }}>
              <div className="row" style={{ justifyContent: "space-between" }}>
                <span>فی هر لیبل ({manualUnitPriceIrr ? "طبق مدل/دستی" : "برآورد خودکار"}):</span>
                <b className="num">{formatIrr(estimatedUnit)} ریال</b>
              </div>
              <div className="row" style={{ justifyContent: "space-between" }}>
                <span>مبلغ کل تیراژ ({formatNumberFa(quantityLabels)} عدد):</span>
                <b className="num">{formatIrr(estimatedSubtotal)} ریال</b>
              </div>
              <div className="row" style={{ justifyContent: "space-between" }}>
                <span>مالیات ({invoiceType === "OFFICIAL" ? "۱۰٪ رسمی" : "۰٪ غیررسمی"}):</span>
                <b className="num">{formatIrr(estimatedVat)} ریال</b>
              </div>
              <div className="row" style={{ justifyContent: "space-between" }}>
                <span>هزینه کلیشه و قالب:</span>
                <b className="num">{formatIrr(plateToolingCostIrr || 0)} ریال</b>
              </div>
              <div
                className="row"
                style={{
                  justifyContent: "space-between",
                  paddingTop: 10,
                  marginTop: 4,
                  borderTop: "1.5px solid var(--border)",
                  fontSize: 16,
                }}
              >
                <b>جمع کل قابل پرداخت:</b>
                <b className="num" style={{ color: "var(--success)" }}>
                  {formatIrr(estimatedGrandTotal)} ریال
                </b>
              </div>
            </div>

            <button
              type="button"
              className="btn success"
              disabled={submitting}
              onClick={() => void handleSubmitOrder()}
              style={{ width: "100%", marginTop: 16, minHeight: 46, fontSize: 14.5 }}
            >
              <FileCheck2 size={18} />
              {submitting
                ? "در حال ارسال..."
                : editingOrder
                ? `ثبت اصلاحات ${editingOrder.order_number} و ارسال مجدد به مدیرعامل`
                : "ثبت سفارش و ارسال به پنل مدیرعامل"}
            </button>
          </div>
        </div>
      </div>

      {/* مودال مدل‌ها و عوامل موثر قیمت‌گذاری */}
      {pricingModalOpen && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(15, 23, 42, 0.55)",
            backdropFilter: "blur(4px)",
            zIndex: 110,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: 16,
          }}
        >
          <div
            className="card"
            style={{
              maxWidth: 740,
              width: "100%",
              maxHeight: "90vh",
              overflowY: "auto",
              background: "#ffffff",
              padding: 24,
            }}
          >
            <div className="card-header" style={{ borderBottom: "1px solid var(--border)", paddingBottom: 12 }}>
              <h3 style={{ margin: 0 }}>
                <Calculator size={18} color="var(--lapis)" /> قیمت‌گذاری بر اساس مدل قیمتی و عوامل موثر
              </h3>
              <button type="button" className="btn outline sm" onClick={() => setPricingModalOpen(false)}>
                <X size={15} /> بستن
              </button>
            </div>

            <div style={{ marginBottom: 16 }}>
              <label style={{ marginBottom: 8 }}>انتخاب از مدل‌های آماده قیمت‌گذاری:</label>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: 8 }}>
                {PRICING_MODELS.map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => selectPresetModel(m)}
                    className="sub-panel"
                    style={{
                      textAlign: "right",
                      cursor: "pointer",
                      border: selectedPricingModel === m.id ? "2px solid var(--lapis)" : "1px solid var(--border)",
                      background: selectedPricingModel === m.id ? "var(--lapis-soft)" : "#ffffff",
                    }}
                  >
                    <div style={{ fontWeight: 800, fontSize: 12.5, color: "var(--ink)" }}>{m.name}</div>
                    <div style={{ fontSize: 11, color: "var(--muted)", marginTop: 2 }}>{m.desc}</div>
                  </button>
                ))}
              </div>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 12, marginBottom: 16 }}>
              <div>
                <label>هزینه متریال در هر متر مربع (ریال/m²):</label>
                <input
                  type="number"
                  value={factorMaterialM2Irr}
                  onChange={(e) => {
                    setSelectedPricingModel("CUSTOM");
                    setFactorMaterialM2Irr(Number(e.target.value));
                  }}
                />
              </div>
              <div>
                <label>هزینه چاپ هر رنگ در متر مربع (ریال):</label>
                <input
                  type="number"
                  value={factorPrintColorM2Irr}
                  onChange={(e) => {
                    setSelectedPricingModel("CUSTOM");
                    setFactorPrintColorM2Irr(Number(e.target.value));
                  }}
                />
              </div>
              <div>
                <label>هزینه خدمات تکمیلی در m² (ریال):</label>
                <input
                  type="number"
                  value={factorFinishingM2Irr}
                  onChange={(e) => {
                    setSelectedPricingModel("CUSTOM");
                    setFactorFinishingM2Irr(Number(e.target.value));
                  }}
                />
              </div>
              <div>
                <label>درصد حاشیه سود (%):</label>
                <input
                  type="number"
                  value={factorProfitPct}
                  onChange={(e) => {
                    setSelectedPricingModel("CUSTOM");
                    setFactorProfitPct(Number(e.target.value));
                  }}
                />
              </div>
              <div>
                <label>تخفیف حجمی / مشتری (%):</label>
                <input
                  type="number"
                  value={factorDiscountPct}
                  onChange={(e) => {
                    setSelectedPricingModel("CUSTOM");
                    setFactorDiscountPct(Number(e.target.value));
                  }}
                />
              </div>
              <div>
                <label>مساحت کل کاغذ مصرفی مبنا (m²):</label>
                <div className="sub-panel" style={{ fontWeight: 800 }}>
                  {consumedAreaM2} متر مربع
                </div>
              </div>
            </div>

            <div
              className="sub-panel"
              style={{
                background: "var(--lapis-soft)",
                borderColor: "var(--lapis-border)",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                flexWrap: "wrap",
                gap: 10,
                marginBottom: 16,
              }}
            >
              <div>
                <div style={{ fontSize: 12, color: "var(--muted)" }}>فی هر لیبل محاسبه‌شده از مدل:</div>
                <b style={{ fontSize: 18, color: "var(--lapis)" }}>
                  {formatIrr(computeModalUnitPrice())} ریال
                </b>
              </div>
              <div>
                <div style={{ fontSize: 12, color: "var(--muted)" }}>جمع کل تیراژ (بدون مالیات و قالب):</div>
                <b style={{ fontSize: 16 }}>
                  {formatIrr(computeModalUnitPrice() * quantityLabels)} ریال
                </b>
              </div>
            </div>

            <div className="row" style={{ justifyContent: "flex-end", gap: 10 }}>
              <button
                type="button"
                className="btn outline"
                onClick={() => {
                  setManualUnitPriceIrr("");
                  setPricingModalOpen(false);
                }}
              >
                بازگشت به محاسبه خودکار سیستم
              </button>
              <button type="button" className="btn success" onClick={applyModalPricingToOrder}>
                <CheckCircle2 size={16} /> اعمال این قیمت در سفارش
              </button>
            </div>
          </div>
        </div>
      )}

      {customerModalOpen && (
        <div className="modal-backdrop" onClick={() => setCustomerModalOpen(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 520 }}>
            <div className="modal-header">
              <div>
                <h3 style={{ margin: 0, display: "flex", alignItems: "center", gap: 8 }}>
                  <UserPlus size={18} /> ثبت مشتری جدید
                </h3>
                <p style={{ margin: "4px 0 0", fontSize: "0.82rem", color: "var(--muted)" }}>
                  مشتری بلافاصله در سیستم ثبت شده و روی همین سفارش انتخاب می‌شود.
                </p>
              </div>
              <button type="button" className="btn ghost" onClick={() => setCustomerModalOpen(false)}>
                <X size={16} />
              </button>
            </div>

            <div className="modal-body" style={{ display: "grid", gap: 12 }}>
              <div>
                <label>نام شرکت / برند: *</label>
                <input
                  value={newCustCompany}
                  onChange={(e) => setNewCustCompany(e.target.value)}
                  placeholder="مثلاً: صنایع غذایی بهار"
                />
              </div>
              <div className="form-grid-2">
                <div>
                  <label>نام رابط / مسئول سفارش: *</label>
                  <input
                    value={newCustContact}
                    onChange={(e) => setNewCustContact(e.target.value)}
                    placeholder="مثلاً: آقای رضایی"
                  />
                </div>
                <div>
                  <label>شماره تماس: *</label>
                  <input
                    value={newCustPhone}
                    onChange={(e) => setNewCustPhone(e.target.value)}
                    placeholder="0912..."
                    dir="ltr"
                  />
                </div>
              </div>
              <div className="form-grid-2">
                <div>
                  <label>صنعت / دسته‌بندی:</label>
                  <select value={newCustIndustry} onChange={(e) => setNewCustIndustry(e.target.value)}>
                    <option value="FOOD">غذایی</option>
                    <option value="PHARMA">دارویی</option>
                    <option value="COSMETICS">آرایشی و بهداشتی</option>
                    <option value="DETERGENT">شوینده</option>
                    <option value="PETROCHEMICAL">پتروشیمی / صنعتی</option>
                    <option value="OTHER">سایر</option>
                  </select>
                </div>
                <div>
                  <label>سقف اعتبار (ریال):</label>
                  <input
                    type="number"
                    min={0}
                    value={newCustCreditLimit}
                    onChange={(e) => setNewCustCreditLimit(e.target.value)}
                  />
                </div>
              </div>
            </div>

            <div className="modal-footer">
              <button type="button" className="btn ghost" onClick={() => setCustomerModalOpen(false)}>
                انصراف
              </button>
              <button
                type="button"
                className="btn success"
                disabled={creatingCustomer}
                onClick={handleCreateCustomerModal}
              >
                <CheckCircle2 size={16} /> {creatingCustomer ? "در حال ثبت..." : "ثبت و انتخاب مشتری"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function PrintLayoutPreview({
  cut,
  labelWidthMm,
  labelLengthMm,
  gapAcrossMm,
  productTitle,
  foilType,
  uvType,
  onSwapDimensions,
}: {
  cut: MachineCutOption;
  labelWidthMm: number;
  labelLengthMm: number;
  gapAcrossMm: number;
  productTitle: string;
  foilType: string;
  uvType: string;
  onSwapDimensions?: () => void;
}) {
  const webW = Math.max(100, cut.chosen_web_width_mm);
  const cylC = Math.max(100, Number(cut.cylinder_circumference_mm));
  const gapAround = Math.max(0, Number(cut.actual_gap_around_mm));
  const across = Math.max(1, cut.across_count);
  const around = Math.max(1, cut.around_count);

  const usedH = across * labelWidthMm + (across - 1) * gapAcrossMm;
  const sideMargin = Math.max(0, (webW - usedH) / 2);

  // مطابق نقشه دست‌نویس: محور افقی = طول سیلندر | محور عمودی = عرض کاغذ
  const svgW = 460;
  const padX = 34;
  const padY = 30;
  const maxDrawW = svgW - padX * 2;
  const maxDrawH = 260;
  const scale = Math.min(maxDrawW / cylC, maxDrawH / webW);
  const drawW = cylC * scale;
  const drawH = webW * scale;
  const startX = (svgW - drawW) / 2;
  const startY = padY;
  const svgH = drawH + padY * 2 + 18;

  const hasFoil = foilType !== "ندارد";
  const hasUv = uvType !== "ندارد";

  return (
    <div style={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 12, padding: 12 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8, flexWrap: "wrap", gap: 6 }}>
        <div style={{ fontWeight: 800, fontSize: 12.5, display: "flex", alignItems: "center", gap: 6 }}>
          <Printer size={15} color="var(--lapis)" /> پیش‌نمایش چیدمان چاپ روی رول (مقیاس ۱:۱ واقعی)
        </div>
        <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
          {onSwapDimensions && (
            <button
              type="button"
              className="btn ghost"
              onClick={onSwapDimensions}
              style={{ padding: "3px 8px", fontSize: "0.73rem", display: "inline-flex", alignItems: "center", gap: 4 }}
              title="جابجایی طول سیلندر و عرض کاغذ (چرخش ۹۰ درجه)"
            >
              <RefreshCw size={12} /> چرخش ۹۰° لیبل
            </button>
          )}
          {hasFoil && <span className="badge warn">فویل</span>}
          {hasUv && <span className="badge info">یووی</span>}
        </div>
      </div>

      <svg
        width={svgW}
        height={svgH}
        viewBox={`0 0 ${svgW} ${svgH}`}
        style={{ width: "100%", height: "auto", background: "#f8fafc", borderRadius: 8, border: "1px solid #e2e8f0" }}
      >
        {/* کادر رول: عرض = یک دور سیلندر (افقی)، ارتفاع = عرض کاغذ (عمودی) */}
        <rect x={startX} y={startY} width={drawW} height={drawH} fill="#ffffff" stroke="#64748b" strokeWidth={1.2} rx={3} />

        {/* برچسب محور افقی: طول سیلندر */}
        <text x={svgW / 2} y={startY - 10} textAnchor="middle" fontSize="10.5" fontWeight="700" fill="#0f766e">
          ← طول سیلندر: {cylC} mm ({around} عدد • گپ: {cut.actual_gap_around_mm}mm) →
        </text>

        {/* حاشیه بالا و پایین عرض کاغذ */}
        {sideMargin > 0 && (
          <>
            <rect x={startX} y={startY} width={drawW} height={sideMargin * scale} fill="rgba(226, 232, 240, 0.75)" />
            <rect x={startX} y={startY + drawH - sideMargin * scale} width={drawW} height={sideMargin * scale} fill="rgba(226, 232, 240, 0.75)" />
          </>
        )}

        {/* چیدمان لیبل‌ها: ردیف‌های عمودی (عرض کاغذ) × ستون‌های افقی (طول سیلندر) */}
        {Array.from({ length: across }).map((_, cIdx) =>
          Array.from({ length: around }).map((__, rIdx) => {
            const xMm = gapAround / 2 + rIdx * (labelLengthMm + gapAround);
            const yMm = sideMargin + cIdx * (labelWidthMm + gapAcrossMm);
            const x = startX + xMm * scale;
            const y = startY + yMm * scale;
            const w = Math.max(4, labelLengthMm * scale);
            const h = Math.max(4, labelWidthMm * scale);

            return (
              <g key={`${cIdx}-${rIdx}`}>
                <rect
                  x={x}
                  y={y}
                  width={w}
                  height={h}
                  rx={2.5}
                  fill={hasFoil ? "#fef3c7" : "#eff6ff"}
                  stroke={hasFoil ? "#d97706" : "#2563eb"}
                  strokeWidth={1.1}
                />
                {w > 30 && h > 16 && (
                  <text x={x + w / 2} y={y + h / 2 + 3} textAnchor="middle" fontSize="8.5" fontWeight="700" fill="#1e293b">
                    {labelLengthMm}×{labelWidthMm}
                  </text>
                )}
              </g>
            );
          })
        )}

        {/* برچسب محور عمودی: عرض کاغذ */}
        <text x={svgW / 2} y={startY + drawH + 16} textAnchor="middle" fontSize="10.5" fontWeight="700" fill="#1e40af">
          ↕ عرض کاغذ: {webW} mm ({across} ردیف در عرض • گپ: {gapAcrossMm}mm)
        </text>
      </svg>

      {productTitle && (
        <div style={{ textAlign: "center", fontSize: 11, color: "var(--muted)", marginTop: 4 }}>
          {productTitle}
        </div>
      )}
    </div>
  );
}

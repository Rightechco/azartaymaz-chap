export type RoleCode =
  | "CEO_ADMIN"
  | "SALES_EXPERT"
  | "PREPRESS_DESIGNER"
  | "PRODUCTION_PLANNER"
  | "MACHINE_OPERATOR"
  | "QC_INSPECTOR"
  | "WAREHOUSE_KEEPER"
  | "ACCOUNTANT_OFFICIAL"
  | "FINANCE_MANAGER"
  | "CUSTOMER_B2B";

export interface UserSummary {
  id: string;
  tenant_id: string;
  email: string;
  phone: string | null;
  full_name: string;
  role_code: RoleCode;
  role_label_fa: string;
  user_type: "INTERNAL" | "EXTERNAL_B2B";
  customer_id: string | null;
  is_active: boolean;
  permissions: string[];
}

export interface PermissionCatalogItem {
  code: string;
  label_fa: string;
}

export interface PermissionModuleItem {
  key: string;
  title_fa: string;
  description_fa: string;
  permissions: PermissionCatalogItem[];
}

export interface RoleDefinitionItem {
  role_code: RoleCode;
  role_label_fa: string;
  user_type: "INTERNAL" | "EXTERNAL_B2B";
  default_permissions: string[];
}

export interface RbacCatalogResponse {
  modules: PermissionModuleItem[];
  roles: RoleDefinitionItem[];
}

export interface SalesOrder {
  id: string;
  order_number: string;
  proforma_id: string;
  customer_id: string;
  customer_name: string | null;
  job_type: string;
  product_title: string;
  product_type: string;
  quantity_labels: number;
  target_weight_kg: string;
  tooling_id: string | null;
  station_status: string;
  station_label_fa: string;
  finance_gate_passed: boolean;
  prepayment_amount_irr: string;
  prepayment_reference: string | null;
  proof_approved: boolean;
  prepress_approved: boolean;
  production_approved?: boolean;
  production_approved_by_id?: string | null;
  production_approved_at?: string | null;
  production_approval_notes?: string | null;
  ceo_approved?: boolean;
  ceo_approved_by_id?: string | null;
  ceo_approved_at?: string | null;
  ceo_approval_notes?: string | null;
  order_form_details?: Record<string, any> | null;
  invoice_type?: "OFFICIAL" | "UNOFFICIAL";
  unit_price_per_label_irr?: string;
  total_price_irr?: string;
  vat_amount_irr?: string;
  plate_and_tooling_cost_irr?: string;
  payment_terms_text?: string | null;
  delivery_time_text?: string | null;
  management_notes?: string | null;
  created_at: string;
}

export interface AzarTaimazOrderFormRequest {
  order_taker?: string;
  order_date?: string;
  customer_id?: string | null;
  customer_name: string;
  product_title: string;
  product_category?: string;
  order_mode?: string;
  customer_item_code?: string;
  artwork_sent_by_customer?: boolean;
  die_type?: string;
  print_sides?: string;
  bobbin_size_mm?: number;
  material_type: string;
  liner_type: string;
  adhesive_type: string;
  quantity_labels: number;
  color_match_reference: string;
  cylinder_length_mm: number;
  paper_width_mm: number;
  gap_cylinder_length_mm: number;
  gap_paper_width_mm: number;
  labels_per_roll: number;
  lamination_type: string;
  foil_type: string;
  foil_color: string;
  foil_width_mm: number;
  uv_type: string;
  last_price_irr?: number | null;
  last_price_date?: string | null;
  selected_cylinder?: string;
  allocated_paper_width_mm?: number;
  imposition_around?: number;
  imposition_across?: number;
  assigned_machine?: string;
  invoice_type: "OFFICIAL" | "UNOFFICIAL";
  delivery_time_text?: string;
  plate_and_tooling_cost_irr?: number;
  payment_terms_text?: string;
  management_notes?: string | null;
  manual_unit_price_irr?: number | null;
}

export interface PrepressRecord {
  id: string;
  order_id: string;
  artwork_filename: string | null;
  artwork_sha256: string | null;
  preflight_status: string;
  preflight_report_json: Record<string, unknown>;
  proof_sheet_filename: string | null;
  proof_notes: string | null;
  proof_sent_at: string | null;
  customer_signer_name: string | null;
  customer_signed_at: string | null;
  customer_signature_hash: string | null;
  legal_acknowledgment_accepted: boolean;
  tooling_mode: string;
  tooling_order_code: string | null;
  physical_health_verified: boolean;
  physical_health_notes: string | null;
  order_number?: string | null;
  customer_name?: string | null;
  product_title?: string | null;
  quantity_labels?: number | null;
  order_spec_no_price?: Record<string, any> | null;
}

export interface JobCard {
  id: string;
  job_card_number: string;
  order_id: string;
  machine_id: string | null;
  scheduled_start_at: string | null;
  planned_net_meters: string;
  planned_gross_meters: string;
  status: string;
  notes: string | null;
  created_at: string;
}

export interface PricingQuoteResult {
  imposition: {
    chosen_roll_width_mm: number;
    across_count: number;
    around_count: number | null;
    trim_waste_pct: string;
    net_linear_meters: string;
    setup_waste_meters: string;
    running_waste_meters: string;
    gross_linear_meters: string;
  };
  finished_net_weight_kg: string;
  gross_consumed_weight_kg: string;
  unit_price_per_kg_irr: string;
  unit_price_per_label_irr: string;
  unit_price_per_meter_irr: string;
  subtotal_irr: string;
  vat_irr: string;
  grand_total_irr: string;
  internal_cost: Record<string, string> | null;
}

export interface MachineCutOption {
  machine_code: string;
  machine_name: string;
  color_stations: number;
  max_web_width_mm: number;
  cylinder_teeth: number;
  cylinder_qty_available: number;
  cylinder_circumference_mm: string;
  distortion_pct: string;
  around_count: number;
  across_count: number;
  labels_per_revolution: number;
  chosen_web_width_mm: number;
  actual_gap_around_mm: string;
  around_waste_mm: string;
  around_waste_pct: string;
  trim_waste_pct: string;
  combined_waste_score_pct: string;
  labels_per_1000m: number;
  net_linear_meters: string;
  setup_waste_meters: string;
  running_waste_meters: string;
  gross_linear_meters: string;
  net_area_m2: string;
  gross_area_m2: string;
  raw_rolls_needed_exact: string;
  raw_rolls_needed_ceil: number;
  finished_rolls_count: number;
  color_feasible: boolean;
  selection_reason_fa: string;
}

export interface MachineSelectionResponse {
  best_option: MachineCutOption;
  alternatives: MachineCutOption[];
}

export interface LeadItem {
  id: string;
  company_name: string;
  contact_name: string;
  phone: string;
  source: string;
  industry: string;
  qualification_score: number;
  status: string;
}

export interface CustomerItem {
  id: string;
  company_name: string;
  contact_name: string;
  phone: string;
  industry: string;
  credit_blocked: boolean;
  reorder_cycle_days: number | null;
}

export interface ReorderInsight {
  customer_id: string;
  company_name: string;
  urgency: string;
  days_until_expected_order: number;
  predicted_demand_kg: string | null;
  recommended_action_fa: string;
}

export interface MaterialItem {
  id: string;
  code: string;
  name: string;
  category: string;
  grade: string;
  thickness_um: string;
  density_g_cm3: string;
  standard_widths_mm: number[];
  unit_cost_irr: string | null;
}

export interface ToolingItem {
  id: string;
  code: string;
  tool_type: string;
  name: string;
  shelf_location: string | null;
  rated_life_meters: string;
  used_meters: string;
  usage_pct: string;
  lifecycle_alert_triggered: boolean;
  health_status: string;
}

export interface MachineItem {
  id: string;
  code: string;
  name: string;
  machine_type: string;
  max_web_width_mm: number;
  color_stations: number;
  running_waste_pct: string;
  is_active: boolean;
}

export interface AuditLogItem {
  id: string;
  actor_role: string;
  action: string;
  resource_type: string;
  resource_id: string;
  after_state: Record<string, unknown> | null;
  created_at: string;
}

// --- Phase 3 Types ---

export interface InventoryRollItem {
  id: string;
  roll_barcode: string;
  material_id: string;
  material_code: string | null;
  material_name: string | null;
  material_grade: string | null;
  parent_roll_id: string | null;
  roll_kind: "JUMBO" | "REMNANT";
  is_remnant: boolean;
  width_mm: number;
  thickness_um: string;
  initial_length_m: string;
  remaining_length_m: string;
  initial_net_weight_kg: string;
  remaining_weight_kg: string;
  supplier_batch_no: string;
  corona_expiry_date: string | null;
  corona_expired: boolean;
  allocated_job_card_id: string | null;
  status: string;
  warehouse_location: string | null;
  created_at: string;
}

export interface RollSplitResult {
  parent_roll: InventoryRollItem;
  remnant_roll: InventoryRollItem | null;
  tooling_updated_code: string | null;
  tooling_alert_triggered: boolean;
}

export interface ScheduledJobItem {
  job_card_id: string;
  job_card_number: string;
  order_id: string;
  order_number: string;
  customer_name: string | null;
  product_title: string;
  product_type: string;
  station_status: string;
  machine_id: string | null;
  machine_code: string | null;
  machine_name: string | null;
  scheduled_start_at: string | null;
  planned_net_meters: string;
  planned_gross_meters: string;
  web_width_mm: number | null;
  color_count: number | null;
  aps_batch_key: string;
  status: string;
}

export interface StationLogItem {
  id: string;
  job_card_id: string;
  job_card_number: string | null;
  order_number: string | null;
  customer_name: string | null;
  product_title: string | null;
  product_type: string | null;
  machine_id: string | null;
  machine_name: string | null;
  station_type: string;
  input_roll_id: string | null;
  status: string;
  started_at: string;
  ended_at: string | null;
  fai_approved: boolean;
  fai_spectro_delta_e: string | null;
  fai_scotch_tape_passed: boolean | null;
  fai_barcode_readable: boolean | null;
  produced_meters: string;
  scrap_meters: string;
  scrap_weight_kg: string;
  downtime_minutes: number;
  downtime_reason: string | null;
  curing_entry_at: string | null;
  curing_min_hours: number;
  curing_temperature_c: string | null;
  curing_elapsed_hours: string | null;
  curing_lock_active: boolean;
  curing_released_at: string | null;
}

export interface InkDispenseItem {
  id: string;
  job_card_id: string;
  material_id: string | null;
  component_type: "INK" | "SOLVENT" | "ADHESIVE";
  color_or_grade_name: string;
  pantone_code: string | null;
  issued_weight_kg: string;
  returned_weight_kg: string | null;
  net_consumed_weight_kg: string | null;
  returned_at: string | null;
  created_at: string;
}

export interface MachineOeeMetric {
  machine_id: string | null;
  machine_label: string;
  total_produced_meters: string;
  total_scrap_meters: string;
  total_scrap_weight_kg: string;
  total_downtime_minutes: number;
  availability_pct: string;
  quality_pct: string;
  oee_pct: string;
}

export interface OeeDashboard {
  overall_availability_pct: string;
  overall_quality_pct: string;
  overall_oee_pct: string;
  total_produced_meters: string;
  total_scrap_meters: string;
  total_scrap_weight_kg: string;
  scrap_rate_pct: string;
  total_downtime_minutes: number;
  total_ink_consumed_kg: string;
  downtime_by_reason: Record<string, number>;
  by_machine: MachineOeeMetric[];
}

export interface FinishedRollItem {
  id: string;
  slit_roll_barcode: string;
  job_card_id: string;
  order_id: string;
  order_number: string | null;
  customer_name: string | null;
  slit_width_mm: number;
  roll_length_m: string;
  estimated_label_count: number;
  unwind_direction: number;
  customer_expected_unwind: number | null;
  unwind_direction_verified: boolean;
  stroboscope_inspected: boolean;
  splice_count: number;
  gross_weight_kg: string;
  core_weight_kg: string;
  net_weight_kg: string;
  qc_status: string;
  coa_certificate_no: string | null;
  coa_issued_at: string | null;
  coa_notes: string | null;
  created_at: string;
}

export interface DispatchNoteItem {
  id: string;
  dispatch_number: string;
  order_id: string;
  order_number: string | null;
  customer_name: string | null;
  total_net_weight_kg: string;
  total_gross_weight_kg: string;
  roll_count: number;
  tolerance_variance_pct: string;
  within_10_pct_tolerance: boolean;
  finance_release_approved: boolean;
  finance_released_at: string | null;
  dispatched_at: string | null;
  vehicle_plate: string | null;
  driver_name: string | null;
  waybill_number: string | null;
  status: string;
  created_at: string;
}

export interface PortalCoaItem {
  slit_roll_barcode: string;
  slit_width_mm: number;
  roll_length_m: string;
  estimated_label_count: number;
  unwind_direction: number;
  net_weight_kg: string;
  gross_weight_kg: string;
  qc_status: string;
  coa_certificate_no: string | null;
  coa_issued_at: string | null;
  coa_notes: string | null;
}

export interface PortalDispatchItem {
  dispatch_number: string;
  total_net_weight_kg: string;
  total_gross_weight_kg: string;
  roll_count: number;
  status: string;
  vehicle_plate: string | null;
  driver_name: string | null;
  waybill_number: string | null;
  dispatched_at: string | null;
}

// --- Phase 4 Types ---

export interface FinancialInvoiceItem {
  id: string;
  invoice_number: string;
  ledger_type: "OFFICIAL_TAX" | "MANAGEMENT_INTERNAL";
  order_id: string;
  order_number: string | null;
  customer_id: string;
  customer_name: string | null;
  dispatch_note_id: string | null;
  status: string;
  ordered_weight_kg: string;
  scale_net_weight_kg: string;
  weight_variance_pct: string;
  within_10pct_tolerance: boolean;
  unit_price_per_kg_irr: string;
  subtotal_irr: string;
  vat_irr: string;
  grand_total_irr: string;
  prepayment_credited_irr: string;
  paid_amount_irr: string;
  remaining_balance_irr: string;
  commodity_code_13: string;
  buyer_national_id: string | null;
  buyer_economic_code: string | null;
  moadian_status: string;
  moadian_tax_id_22: string | null;
  moadian_ref_no: string | null;
  issued_at: string;
  notes: string | null;
  created_at: string;
}

export interface MoadianSubmissionItem {
  id: string;
  invoice_id: string;
  invoice_number: string | null;
  submission_type: string;
  memory_id_6: string;
  tax_id_22: string;
  parent_tax_id_22: string | null;
  commodity_code_13: string;
  buyer_national_id: string | null;
  buyer_economic_code: string | null;
  signature_digest: string;
  reference_number: string | null;
  status: string;
  error_message: string | null;
  payload_json: Record<string, unknown>;
  submitted_at: string;
}

export interface SayadiCheckItem {
  id: string;
  sayadi_id_16: string;
  customer_id: string;
  customer_name: string | null;
  order_id: string | null;
  invoice_id: string | null;
  bank_name: string;
  branch_name: string | null;
  account_number: string | null;
  check_number: string;
  amount_irr: string;
  due_date: string;
  receipt_image_filename: string | null;
  status: string;
  cleared_or_bounced_at: string | null;
  bounced_reason: string | null;
  notes: string | null;
  created_at: string;
}

export interface TreasuryTransactionItem {
  id: string;
  transaction_number: string;
  book_type: "OFFICIAL_TAX" | "MANAGEMENT_INTERNAL";
  direction: string;
  category: string;
  customer_id: string | null;
  customer_name: string | null;
  invoice_id: string | null;
  amount_irr: string;
  reference_no: string | null;
  description: string;
  transaction_date: string;
  created_at: string;
}

export interface JobCostingItem {
  id: string;
  job_card_id: string;
  job_card_number: string | null;
  order_id: string;
  order_number: string | null;
  customer_id: string;
  customer_name: string | null;
  product_title: string | null;
  estimated_cost_irr: string;
  actual_film_kg: string;
  actual_film_cost_irr: string;
  actual_scrap_meters: string;
  actual_scrap_kg: string;
  actual_scrap_cost_irr: string;
  actual_ink_solvent_kg: string;
  actual_ink_solvent_cost_irr: string;
  actual_machine_hours: string;
  actual_machine_overhead_irr: string;
  tooling_amortization_irr: string;
  actual_total_cost_irr: string;
  cost_variance_irr: string;
  recognized_revenue_irr: string;
  actual_profit_irr: string;
  actual_margin_pct: string;
  computed_at: string;
}

export interface CustomerCreditStatusItem {
  customer_id: string;
  company_name: string;
  credit_limit_irr: string;
  current_debt_irr: string;
  bounced_checks_count: number;
  pending_checks_irr: string;
  credit_blocked: boolean;
  status_reason: string;
}

export interface CustomerProfitabilityItem {
  customer_id: string;
  company_name: string;
  official_sales_irr: string;
  management_sales_irr: string;
  total_revenue_irr: string;
  actual_production_cost_irr: string;
  real_profit_irr: string;
  margin_pct: string;
}

export interface DualLedgerSummary {
  official_sales_subtotal_irr: string;
  official_vat_irr: string;
  official_sales_total_irr: string;
  official_purchases_and_expenses_irr: string;
  official_moadian_accepted_count: number;
  management_sales_total_irr: string;
  management_expenses_irr: string;
  consolidated_revenue_irr: string;
  consolidated_actual_production_cost_irr: string;
  consolidated_expenses_irr: string;
  consolidated_net_profit_irr: string;
  total_receivables_irr: string;
  checks_pending_clearing_irr: string;
  checks_bounced_count: number;
  blocked_customers_count: number;
  customer_profitability: CustomerProfitabilityItem[];
}

export interface PortalWalletResponse {
  company_name: string;
  credit_limit_irr: string;
  current_debt_irr: string;
  credit_blocked: boolean;
  total_invoiced_irr: string;
  total_paid_irr: string;
  invoices: {
    id: string;
    invoice_number: string;
    ledger_type: string;
    order_id: string;
    status: string;
    scale_net_weight_kg: string;
    subtotal_irr: string;
    vat_irr: string;
    grand_total_irr: string;
    paid_amount_irr: string;
    prepayment_credited_irr: string;
    remaining_balance_irr: string;
    moadian_status: string;
    moadian_tax_id_22: string | null;
    issued_at: string;
  }[];
  checks: {
    id: string;
    sayadi_id_16: string;
    bank_name: string;
    check_number: string;
    amount_irr: string;
    due_date: string;
    receipt_image_filename: string | null;
    status: string;
    bounced_reason: string | null;
    created_at: string;
  }[];
}

export type AnomalySeverity = "CRITICAL" | "WARNING" | "INFO";
export type AnomalyCategory = "MAINTENANCE" | "QUALITY" | "FINANCIAL" | "INVENTORY" | "SCHEDULE";

export interface FactoryAnomalyItem {
  id: string;
  title: string;
  severity: AnomalySeverity;
  category: AnomalyCategory;
  description: string;
  root_cause_fa: string;
  recommended_action_fa: string;
  related_entity?: string | null;
}

export interface ExecutiveBriefResponse {
  factory_health_score: number;
  status_headline_fa: string;
  oee_summary: {
    total_produced_meters?: string;
    total_scrap_meters?: string;
    scrap_rate_pct?: string;
    total_downtime_minutes?: number;
    [key: string]: unknown;
  };
  production_volume_summary: {
    active_station_logs?: number;
    jumbo_remnant_rolls?: number;
    [key: string]: unknown;
  };
  financial_impact_summary: {
    total_invoiced_subtotal_irr?: string;
    open_receivables_irr?: string;
    critical_anomalies_count?: number;
    [key: string]: unknown;
  };
  top_anomalies: FactoryAnomalyItem[];
  strategic_recommendations_fa: string[];
}

export interface AIChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
}

export interface AIChatRequest {
  message: string;
  conversation_history?: AIChatMessage[];
  focus_area?: string | null;
}

export interface AIChatResponse {
  reply_fa: string;
  intent: string;
  suggested_prompts: string[];
  metrics_snapshot: Record<string, unknown>;
  severity: string;
  created_at: string;
}

export interface ReorderForecastInsight {
  customer_id: string;
  company_name: string;
  urgency: string;
  days_until_expected_order: number;
  predicted_demand_kg: string | null;
  recommended_action_fa: string;
}


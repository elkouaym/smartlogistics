// API types (mirror the JSON returned by the Flask backend; money is always in centimes).

export type Role = "ADMIN" | "MANAGER" | "DISPATCHER";
export type Rag = "GREEN" | "YELLOW" | "RED" | "INSUFFICIENT" | "NA";
export type ParcelStatus =
  | "CREATED"
  | "RECEIVED"
  | "ASSIGNED"
  | "OUT_FOR_DELIVERY"
  | "FAILED_ATTEMPT"
  | "DELIVERED"
  | "RETURNING"
  | "RETURNED"
  | "CANCELLED";
export type RunStatus = "PLANNED" | "IN_PROGRESS" | "CLOSED";
export type StopOutcome = "DELIVERED" | "FAILED" | "REFUSED";
export type ClaimStatus = "OPEN" | "IN_PROGRESS" | "RESOLVED" | "REJECTED";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  role_label: string;
  agency_id: number | null;
  agency_name: string | null;
  can_see_finance: boolean;
}

export interface Option {
  code: string;
  label: string;
}

export interface Agency {
  id: number;
  code: string;
  name: string;
  city: string;
}

export interface Sector {
  id: number;
  agency_id: number;
  name: string;
}

export interface CourierRef {
  id: number;
  agency_id: number;
  agency_name: string;
  display_name: string;
  vehicle: string;
  vehicle_label: string;
  capacity: number;
  is_active: boolean;
}

export interface SellerRef {
  id: number;
  name: string;
  city: string;
  main_category: string;
}

export interface Thresholds {
  min_sample: number;
  delivery: { green_above: number; red_below: number };
  return: { green_below: number; red_above: number };
}

export interface Reference {
  agencies: Agency[];
  sectors: Sector[];
  couriers: CourierRef[];
  sellers: SellerRef[];
  categories: Option[];
  statuses: Option[];
  return_reasons: Option[];
  failure_reasons: Option[];
  stop_outcomes: Option[];
  run_statuses: Option[];
  claim_types: Option[];
  claim_statuses: Option[];
  expense_categories: Option[];
  vehicles: { code: string; label: string; capacity: number }[];
  thresholds: Thresholds;
  data_range: { first_date: string | null; last_date: string | null };
  today: string;
  demo_mode: boolean;
}

export interface Meta {
  demo_mode: boolean;
  demo_accounts: { email: string; label: string; description: string }[];
}

export interface Page<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface Period {
  from: string;
  to: string;
  days: number;
}

export interface KpiBlock {
  volume: number;
  delivered: number;
  returns: number;
  open: number;
  delivery_rate: number | null;
  return_rate: number | null;
  open_rate: number | null;
  delivery_rag: Rag;
  return_rag: Rag;
  avg_delivery_hours: number | null;
  first_attempt_rate: number | null;
  claims: number;
  claims_per_100: number | null;
}

export interface Finance {
  revenue_cents: number;
  expenses_cents: number;
  profit_cents: number;
  margin: number | null;
  cost_per_delivery_cents: number | null;
}

export interface Overview {
  period: Period;
  previous_period: Period;
  agency_id: number | null;
  kpis: KpiBlock;
  previous_kpis: KpiBlock;
  finance: Finance | null;
  previous_finance: Finance | null;
}

export interface TimePoint {
  date: string;
  volume: number;
  delivered: number;
  returns: number;
  open: number;
  delivery_rate: number | null;
  return_rate: number | null;
}

export interface Timeseries {
  period: Period;
  granularity: "day" | "month";
  points: TimePoint[];
}

export interface PerformanceRow {
  id: number | string;
  label: string;
  agency_name: string | null;
  volume: number;
  delivered: number;
  returns: number;
  open: number;
  delivery_rate: number | null;
  return_rate: number | null;
  open_rate: number | null;
  delivery_rag: Rag;
  return_rag: Rag;
  avg_delivery_hours: number | null;
  first_attempt_rate: number | null;
  return_rank: number;
  revenue_cents?: number;
  cost_cents?: number;
  profit_cents?: number;
  margin?: number | null;
}

export interface Performance {
  period: Period;
  dimension: string;
  finance: boolean;
  rows: PerformanceRow[];
  thresholds: Thresholds;
}

export interface Alert {
  type: string;
  severity: "critical" | "warning";
  title: string;
  detail: string;
  link: string;
}

export interface Alerts {
  generated_at: string;
  period: Period;
  alerts: Alert[];
}

export interface Named {
  id: number;
  name: string;
}

export interface ParcelSummary {
  id: number;
  tracking_code: string;
  status: ParcelStatus;
  status_label: string;
  seller: Named;
  agency: Named;
  sector: Named;
  courier: Named | null;
  category: Option;
  recipient_name: string;
  cod_amount_cents: number;
  attempts: number;
  return_reason: string | null;
  return_reason_label: string | null;
  created_at: string;
  received_at: string | null;
  updated_at: string;
}

export interface ParcelDetail extends ParcelSummary {
  recipient_phone: string;
  recipient_address: string;
  delivery_fee_cents: number;
  return_fee_cents: number;
  delivered_at: string | null;
  return_decided_at: string | null;
  returned_at: string | null;
  anonymized_at: string | null;
  current_run_id: number | null;
}

export interface HistoryEntry {
  id: number;
  from_status: ParcelStatus | null;
  to_status: ParcelStatus;
  from_label: string | null;
  to_label: string;
  reason: string | null;
  note: string | null;
  changed_at: string;
  changed_by_name: string | null;
}

export interface AttemptEntry {
  run_id: number;
  attempt_no: number;
  outcome: StopOutcome | null;
  failure_reason: string | null;
  failure_reason_label: string | null;
  run_date: string;
  courier_name: string;
}

export interface ParcelDetailResponse {
  parcel: ParcelDetail;
  history: HistoryEntry[];
  stops: AttemptEntry[];
  claims: { id: number; type: string; status: ClaimStatus; opened_at: string; overdue: boolean }[];
  allowed_transitions: { to: ParcelStatus; label: string; requires_reason: boolean }[];
}

export interface Run {
  id: number;
  run_date: string;
  status: RunStatus;
  status_label: string;
  agency: Named;
  courier: { id: number; name: string; vehicle: string; vehicle_label: string; capacity: number };
  parcel_count: number;
  delivered: number;
  failed: number;
  refused: number;
  cod_total_cents: number;
  expected_cash_cents: number | null;
  declared_cash_cents: number | null;
  cash_gap_cents: number | null;
  created_at: string;
  started_at: string | null;
  closed_at: string | null;
}

export interface RunStop {
  parcel_id: number;
  attempt_no: number;
  outcome: StopOutcome | null;
  outcome_label: string | null;
  failure_reason: string | null;
  failure_reason_label: string | null;
  tracking_code: string;
  status: ParcelStatus;
  status_label: string;
  recipient_name: string;
  recipient_address: string;
  cod_amount_cents: number;
  attempts: number;
  sector_name: string;
  seller_name: string;
}

export interface RunDetail {
  run: Run;
  stops: RunStop[];
  summary?: {
    delivered: number;
    failed: number;
    refused: number;
    auto_returned: number;
    expected_cash_cents: number;
    declared_cash_cents: number;
    cash_gap_cents: number;
    message: string;
  };
}

export interface PlanningParcel {
  id: number;
  tracking_code: string;
  status: ParcelStatus;
  status_label: string;
  attempts: number;
  cod_amount_cents: number;
  seller_name: string;
  received_at: string;
}

export interface Planning {
  date: string;
  agency_id: number;
  couriers: {
    id: number;
    name: string;
    vehicle: string;
    vehicle_label: string;
    capacity: number;
    planned: number;
    sector_ids: number[];
    /** False when the courier's run of that day has already started. */
    available: boolean;
  }[];
  groups: { sector: Named; parcels: PlanningParcel[]; suggested_courier_id: number | null }[];
  runs: Run[];
}

export interface Claim {
  id: number;
  parcel: { id: number; tracking_code: string; status: ParcelStatus };
  agency: Named;
  courier_name: string | null;
  type: string;
  type_label: string;
  status: ClaimStatus;
  status_label: string;
  description: string;
  resolution: string | null;
  opened_at: string;
  response_due_at: string;
  first_response_at: string | null;
  closed_at: string | null;
  created_by_name: string | null;
  overdue: boolean;
  allowed_transitions: { to: ClaimStatus; label: string; requires_resolution: boolean }[];
}

export interface ClaimsPage extends Page<Claim> {
  summary: { open: number; in_progress: number; overdue: number };
}

export interface Expense {
  id: number;
  agency_id: number;
  agency_name: string;
  category: string;
  category_label: string;
  amount_cents: number;
  spent_on: string;
  description: string;
  created_at: string;
  created_by_name: string | null;
}

export interface ExpensesPage extends Page<Expense> {
  period: Period;
  totals: { category: string; category_label: string; amount_cents: number; entries: number }[];
  total_cents: number;
}

export interface Segment {
  key: number | string;
  label: string;
  parcels: number;
  returns: number;
  return_rate: number;
  ci_low: number | null;
  ci_high: number | null;
  benchmark_parcels: number;
  benchmark_rate: number;
  benchmark_reliable: boolean;
  expected_returns: number;
  excess_returns: number;
}

export interface Attribution {
  courier_id: number;
  courier_name: string | null;
  finalized: number;
  returns: number;
  return_rate: number | null;
  return_rate_ci: [number, number] | null;
  fleet: { finalized: number; returns: number; return_rate: number | null };
  raw_test: { difference: number; z: number; p_value: number } | null;
  adjusted: {
    expected_returns: number;
    expected_rate: number;
    excess_returns: number;
    srr: number | null;
    srr_ci: [number, number] | null;
    z: number;
    p_value: number;
    explained_share: number | null;
  } | null;
  dimensions: {
    dimension: "seller" | "sector" | "category";
    title: string;
    expected_rate: number;
    srr: number | null;
    explained_share: number | null;
    test: { applicable: boolean; note: string; p_value?: number; cramers_v?: number; chi2?: number; dof?: number };
    segments: Segment[];
  }[];
  contributors: (Segment & { dimension: string; dimension_title: string })[];
  verdict: { code: string; title: string; severity: "critical" | "warning" | "good" | "neutral"; text: string };
  caveat: string;
  method: { min_finalized: number; min_benchmark: number; alpha: number };
  period: Period;
  agency: Named;
}

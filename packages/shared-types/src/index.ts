export type UserRole = "owner" | "admin" | "employee";
export type ApprovalStatus = "pending" | "approved" | "rejected";

export interface User {
  id: string;
  organization_id: string;
  email: string;
  full_name: string;
  phone: string;
  role: UserRole;
  approval_status: ApprovalStatus;
  is_active: boolean;
  employee_code?: string | null;
  department?: string | null;
  designation?: string | null;
  joining_date?: string | null;
  last_login_at?: string | null;
  created_at: string;
}

export interface PipelineStage {
  id: string;
  organization_id: string;
  name: string;
  slug: string;
  sort_order: number;
  default_probability: number;
  color: string;
  is_terminal: boolean;
  is_won: boolean;
  is_active: boolean;
}

export interface Customer {
  id: string;
  organization_id: string;
  customer_code: string;
  name: string;
  phone: string;
  secondary_phone?: string | null;
  normalized_phone: string;
  email?: string | null;
  address?: string | null;
  area?: string | null;
  city?: string | null;
  customer_type: string;
  required_kw?: string | number | null;
  quotation_sent?: boolean;
  site_visit_done?: boolean;
  project_status?: string;
  notes?: string | null;
  assigned_to?: string | null;
  assigned_employee_name?: string | null;
  created_by?: string | null;
  created_by_name?: string | null;
  created_at: string;
  updated_at: string;
}

export interface Lead {
  id: string;
  organization_id: string;
  lead_number: string;
  customer_id?: string | null;
  customer_name: string;
  phone?: string | null;
  secondary_phone?: string | null;
  normalized_phone?: string | null;
  email?: string | null;
  address?: string | null;
  area?: string | null;
  city?: string | null;
  customer_type: string;
  required_kw?: string | number | null;
  lead_source?: string | null;
  assigned_to?: string | null;
  assigned_employee_name?: string | null;
  status: string;
  pipeline_stage_id?: string | null;
  pipeline_stage_name?: string | null;
  progress_notes?: string | null;
  chance_text?: string | null;
  chance_min?: number | null;
  chance_max?: number | null;
  is_converted: boolean;
  converted_at?: string | null;
  notes?: string | null;
  needs_admin_review: boolean;
  created_by?: string | null;
  created_by_name?: string | null;
  created_at: string;
  updated_at: string;
}

export interface FollowUp {
  id: string;
  organization_id: string;
  lead_id?: string | null;
  customer_id?: string | null;
  customer_name: string;
  contact_number?: string | null;
  required_kw?: string | number | null;
  assigned_to?: string | null;
  assigned_employee_name?: string | null;
  notes: string;
  next_followup_at?: string | null;
  status: string;
  computed_status: string;
  outcome?: string | null;
  completed_at?: string | null;
  reminder_sent: boolean;
  needs_admin_review: boolean;
  created_by?: string | null;
  created_by_name?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AttendanceRecord {
  id: string;
  organization_id: string;
  employee_id: string;
  employee_name?: string | null;
  attendance_date: string;
  check_in_at: string;
  selfie_url: string;
  latitude: string | number;
  longitude: string | number;
  gps_accuracy_meters: string | number;
  status: string;
  verification_status: string;
  suspicious_flags?: string[] | null;
  notes?: string | null;
  correction_reason?: string | null;
  created_at: string;
}

export interface TravelLog {
  id: string;
  organization_id: string;
  employee_id?: string | null;
  employee_name?: string | null;
  travel_date: string;
  morning_odometer: number;
  evening_odometer: number;
  calculated_distance_km: number;
  reported_distance_km?: number | null;
  is_zero_reading: boolean;
  has_distance_discrepancy: boolean;
  notes?: string | null;
  approval_status: string;
  rejection_reason?: string | null;
  needs_admin_review: boolean;
  created_by?: string | null;
  created_by_name?: string | null;
  created_at: string;
}

export interface PetrolRateConfig {
  id: string;
  rate_per_km: string | number;
  effective_from: string;
  policy_notes?: string | null;
  requires_travel_approval: boolean;
  created_at: string;
}

export interface PetrolReimbursement {
  id: string;
  employee_id: string;
  employee_name?: string | null;
  travel_log_id?: string | null;
  claim_date: string;
  approved_distance_km: string | number;
  rate_per_km_snapshot: string | number;
  amount: string | number;
  approval_status: string;
  payment_status: string;
  payment_reference?: string | null;
  notes?: string | null;
  created_at: string;
}

export interface CompletedWork {
  id: string;
  lead_id?: string | null;
  customer_id?: string | null;
  customer_name: string;
  assigned_employee_id?: string | null;
  assigned_employee_name?: string | null;
  team_members?: string | null;
  work_type: string;
  completion_date?: string | null;
  completion_status: string;
  verification_status: string;
  notes?: string | null;
  needs_admin_review: boolean;
  created_by?: string | null;
  created_by_name?: string | null;
  created_at: string;
}

export interface OwnerDataBreakdown {
  user_id?: string | null;
  user_name: string;
  role: string;
  leads_count: number;
  customers_count: number;
  follow_ups_count: number;
  travel_km: number;
  completed_work_count: number;
}

export interface DashboardSummary {
  scoped_to_user?: boolean;
  total_leads: number;
  total_customers: number;
  total_employees: number;
  pending_approvals: number;
  todays_attendance: number;
  absent_employees: number;
  active_follow_ups: number;
  overdue_follow_ups: number;
  completed_installations: number;
  completed_work_total: number;
  leads_by_stage: Array<{
    stage_id?: string | null;
    stage_name: string;
    color: string;
    count: number;
    total_kw: string | number;
  }>;
  monthly_sales: Array<{
    month: string;
    leads_count: number;
    converted_count: number;
    total_kw: string | number;
  }>;
  total_travel_km_month: number;
  pending_travel_approvals: number;
  petrol_reimbursement_pending_amount: string | number;
  petrol_reimbursement_approved_unpaid_amount: string | number;
  petrol_reimbursement_paid_amount: string | number;
  estimated_travel_petrol_amount?: string | number;
  configured_petrol_rate_per_km?: string | number | null;
  owner_breakdown?: OwnerDataBreakdown[];
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

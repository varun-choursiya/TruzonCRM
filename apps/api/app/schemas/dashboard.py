from datetime import datetime
from decimal import Decimal
from uuid import UUID
from pydantic import BaseModel


class PipelineStageMetric(BaseModel):
    stage_id: UUID | None = None
    stage_name: str
    color: str
    count: int
    total_kw: Decimal


class MonthlySalesPoint(BaseModel):
    month: str
    leads_count: int
    converted_count: int
    total_kw: Decimal


class OwnerDataBreakdown(BaseModel):
    user_id: UUID | None = None
    user_name: str
    role: str
    leads_count: int
    customers_count: int
    follow_ups_count: int
    travel_km: int
    completed_work_count: int


class DashboardSummaryOut(BaseModel):
    scoped_to_user: bool = False
    total_leads: int
    total_customers: int
    total_employees: int
    pending_approvals: int
    todays_attendance: int
    absent_employees: int
    active_follow_ups: int
    overdue_follow_ups: int
    completed_installations: int
    completed_work_total: int
    leads_by_stage: list[PipelineStageMetric]
    monthly_sales: list[MonthlySalesPoint]
    total_travel_km_month: int
    pending_travel_approvals: int
    petrol_reimbursement_pending_amount: Decimal
    petrol_reimbursement_approved_unpaid_amount: Decimal
    petrol_reimbursement_paid_amount: Decimal
    estimated_travel_petrol_amount: Decimal = Decimal("0.00")
    configured_petrol_rate_per_km: Decimal | None = None
    owner_breakdown: list[OwnerDataBreakdown] = []


class AuditLogOut(BaseModel):
    id: UUID
    actor_id: UUID | None = None
    actor_name: str | None = None
    action: str
    entity_type: str
    entity_id: str | None = None
    changes: dict | None = None
    ip_address: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}

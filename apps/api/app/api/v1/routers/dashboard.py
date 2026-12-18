from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.v1.routers.travel import get_effective_petrol_rate
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.attendance import AttendanceRecord
from app.models.completed_work import CompletedWork
from app.models.customer import Customer
from app.models.follow_up import FollowUp
from app.models.lead import Lead
from app.models.pipeline import PipelineStage
from app.models.travel import PetrolReimbursement, TravelLog
from app.models.user import ApprovalStatus, User, UserRole
from app.schemas.dashboard import (
    DashboardSummaryOut,
    MonthlySalesPoint,
    OwnerDataBreakdown,
    PipelineStageMetric,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryOut)
def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    org_id = current_user.organization_id
    is_employee = current_user.role == UserRole.EMPLOYEE.value
    now = datetime.now(timezone.utc)
    today = now.date()
    month_start = today.replace(day=1)

    lead_q = db.query(Lead).filter(Lead.organization_id == org_id)
    cust_q = db.query(Customer).filter(Customer.organization_id == org_id)
    fu_q = db.query(FollowUp).filter(
        FollowUp.organization_id == org_id, FollowUp.status == "pending"
    )
    cw_q = db.query(CompletedWork).filter(CompletedWork.organization_id == org_id)
    att_q = db.query(AttendanceRecord).filter(
        AttendanceRecord.organization_id == org_id,
        AttendanceRecord.attendance_date == today,
    )
    travel_q = db.query(TravelLog).filter(
        TravelLog.organization_id == org_id,
        TravelLog.travel_date >= month_start,
    )
    pending_travel_q = db.query(TravelLog).filter(
        TravelLog.organization_id == org_id,
        TravelLog.approval_status == "pending",
    )
    claim_q = db.query(PetrolReimbursement).filter(
        PetrolReimbursement.organization_id == org_id
    )

    if is_employee:
        lead_q = lead_q.filter(
            or_(Lead.created_by == current_user.id, Lead.assigned_to == current_user.id)
        )
        cust_q = cust_q.filter(
            or_(Customer.created_by == current_user.id, Customer.assigned_to == current_user.id)
        )
        fu_q = fu_q.filter(
            or_(FollowUp.created_by == current_user.id, FollowUp.assigned_to == current_user.id)
        )
        cw_q = cw_q.filter(
            or_(
                CompletedWork.created_by == current_user.id,
                CompletedWork.assigned_employee_id == current_user.id,
            )
        )
        att_q = att_q.filter(AttendanceRecord.employee_id == current_user.id)
        travel_q = travel_q.filter(
            or_(TravelLog.employee_id == current_user.id, TravelLog.created_by == current_user.id)
        )
        pending_travel_q = pending_travel_q.filter(
            or_(TravelLog.employee_id == current_user.id, TravelLog.created_by == current_user.id)
        )
        claim_q = claim_q.filter(PetrolReimbursement.employee_id == current_user.id)

        total_employees = 1
        pending_approvals = 0
    else:
        total_employees = (
            db.query(User)
            .filter(
                User.organization_id == org_id,
                User.approval_status == ApprovalStatus.APPROVED.value,
                User.is_active.is_(True),
            )
            .count()
        )
        pending_approvals = (
            db.query(User)
            .filter(
                User.organization_id == org_id,
                User.approval_status == ApprovalStatus.PENDING.value,
            )
            .count()
        )

    leads = lead_q.all()
    customers = cust_q.all()
    total_leads = len(leads)
    total_customers = len(customers)

    todays_attendance = att_q.count()
    absent_employees = max(0, total_employees - todays_attendance)

    pending_followups = fu_q.all()
    active_follow_ups = len(pending_followups)
    overdue_follow_ups = 0
    for fu in pending_followups:
        if fu.next_followup_at:
            due = fu.next_followup_at
            if due.tzinfo is None:
                due = due.replace(tzinfo=timezone.utc)
            if due < now:
                overdue_follow_ups += 1

    completed_works = cw_q.all()
    completed_work_total = len(completed_works)
    completed_installations = sum(
        1 for w in completed_works if w.work_type == "installation"
    )

    stages = (
        db.query(PipelineStage)
        .filter(PipelineStage.organization_id == org_id, PipelineStage.is_active.is_(True))
        .order_by(PipelineStage.sort_order.asc())
        .all()
    )

    stage_counts: dict = defaultdict(lambda: {"count": 0, "kw": Decimal("0.00")})
    monthly_map: dict[str, dict] = defaultdict(
        lambda: {"leads": 0, "converted": 0, "kw": Decimal("0.00")}
    )

    for lead in leads:
        kw = lead.required_kw or Decimal("0.00")
        stage_counts[lead.pipeline_stage_id]["count"] += 1
        stage_counts[lead.pipeline_stage_id]["kw"] += kw

        month_key = lead.created_at.strftime("%Y-%m")
        monthly_map[month_key]["leads"] += 1
        if lead.is_converted:
            monthly_map[month_key]["converted"] += 1
        monthly_map[month_key]["kw"] += kw

    leads_by_stage = [
        PipelineStageMetric(
            stage_id=s.id,
            stage_name=s.name,
            color=s.color,
            count=stage_counts[s.id]["count"],
            total_kw=stage_counts[s.id]["kw"],
        )
        for s in stages
    ]

    monthly_sales = [
        MonthlySalesPoint(
            month=m,
            leads_count=vals["leads"],
            converted_count=vals["converted"],
            total_kw=vals["kw"],
        )
        for m, vals in sorted(monthly_map.items())
    ]

    month_travel = travel_q.all()
    total_travel_km_month = sum(t.calculated_distance_km for t in month_travel)
    pending_travel_approvals = pending_travel_q.count()

    claims = claim_q.all()
    pending_amt = sum(
        (c.amount for c in claims if c.approval_status == "pending"),
        Decimal("0.00"),
    )
    approved_unpaid_amt = sum(
        (
            c.amount
            for c in claims
            if c.approval_status == "approved" and c.payment_status == "unpaid"
        ),
        Decimal("0.00"),
    )
    paid_amt = sum(
        (c.amount for c in claims if c.payment_status == "paid"),
        Decimal("0.00"),
    )

    rate_cfg = get_effective_petrol_rate(db, org_id, today)
    estimated_travel_petrol_amount = (
        (Decimal(total_travel_km_month) * rate_cfg.rate_per_km).quantize(Decimal("0.01"))
        if rate_cfg
        else Decimal("0.00")
    )

    # Owner / Admin visibility: show whose data each record belongs to
    owner_breakdown: list[OwnerDataBreakdown] = []
    if not is_employee:
        users = (
            db.query(User)
            .filter(
                User.organization_id == org_id,
                User.approval_status == ApprovalStatus.APPROVED.value,
            )
            .order_by(User.created_at.asc())
            .all()
        )
        all_fus = db.query(FollowUp).filter(FollowUp.organization_id == org_id).all()
        all_travels = db.query(TravelLog).filter(TravelLog.organization_id == org_id).all()

        stats_by_user: dict = {}
        for u in users:
            stats_by_user[u.id] = {
                "user_id": u.id,
                "user_name": u.full_name,
                "role": u.role,
                "leads_count": 0,
                "customers_count": 0,
                "follow_ups_count": 0,
                "travel_km": 0,
                "completed_work_count": 0,
            }

        def _owner_key(assigned, created):
            return assigned or created

        for l in leads:
            k = _owner_key(l.assigned_to, l.created_by)
            if k in stats_by_user:
                stats_by_user[k]["leads_count"] += 1
        for c in customers:
            k = _owner_key(c.assigned_to, c.created_by)
            if k in stats_by_user:
                stats_by_user[k]["customers_count"] += 1
        for fu in all_fus:
            k = _owner_key(fu.assigned_to, fu.created_by)
            if k in stats_by_user:
                stats_by_user[k]["follow_ups_count"] += 1
        for t in all_travels:
            k = _owner_key(t.employee_id, t.created_by)
            if k in stats_by_user:
                stats_by_user[k]["travel_km"] += t.calculated_distance_km
        for w in completed_works:
            k = _owner_key(w.assigned_employee_id, w.created_by)
            if k in stats_by_user:
                stats_by_user[k]["completed_work_count"] += 1

        owner_breakdown = [OwnerDataBreakdown(**v) for v in stats_by_user.values()]

    return DashboardSummaryOut(
        scoped_to_user=is_employee,
        total_leads=total_leads,
        total_customers=total_customers,
        total_employees=total_employees,
        pending_approvals=pending_approvals,
        todays_attendance=todays_attendance,
        absent_employees=absent_employees,
        active_follow_ups=active_follow_ups,
        overdue_follow_ups=overdue_follow_ups,
        completed_installations=completed_installations,
        completed_work_total=completed_work_total,
        leads_by_stage=leads_by_stage,
        monthly_sales=monthly_sales,
        total_travel_km_month=total_travel_km_month,
        pending_travel_approvals=pending_travel_approvals,
        petrol_reimbursement_pending_amount=pending_amt,
        petrol_reimbursement_approved_unpaid_amount=approved_unpaid_amt,
        petrol_reimbursement_paid_amount=paid_amt,
        estimated_travel_petrol_amount=estimated_travel_petrol_amount,
        configured_petrol_rate_per_km=rate_cfg.rate_per_km if rate_cfg else None,
        owner_breakdown=owner_breakdown,
    )

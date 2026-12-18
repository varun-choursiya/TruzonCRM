from collections import defaultdict
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.security import require_roles
from app.db.session import get_db
from app.models.attendance import AttendanceRecord
from app.models.completed_work import CompletedWork
from app.models.lead import Lead
from app.models.travel import PetrolReimbursement, TravelLog
from app.models.user import ApprovalStatus, User, UserRole

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/overview")
def get_reports_overview(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    org_id = current_user.organization_id
    employees = (
        db.query(User)
        .filter(
            User.organization_id == org_id,
            User.approval_status == ApprovalStatus.APPROVED.value,
        )
        .all()
    )
    emp_map = {e.id: e.full_name for e in employees}

    # Employee performance: leads, attendance, travel, petrol, completed work
    lead_q = db.query(Lead).filter(Lead.organization_id == org_id)
    att_q = db.query(AttendanceRecord).filter(AttendanceRecord.organization_id == org_id)
    travel_q = db.query(TravelLog).filter(TravelLog.organization_id == org_id)
    petrol_q = db.query(PetrolReimbursement).filter(PetrolReimbursement.organization_id == org_id)
    work_q = db.query(CompletedWork).filter(CompletedWork.organization_id == org_id)

    if start_date:
        att_q = att_q.filter(AttendanceRecord.attendance_date >= start_date)
        travel_q = travel_q.filter(TravelLog.travel_date >= start_date)
        petrol_q = petrol_q.filter(PetrolReimbursement.claim_date >= start_date)
    if end_date:
        att_q = att_q.filter(AttendanceRecord.attendance_date <= end_date)
        travel_q = travel_q.filter(TravelLog.travel_date <= end_date)
        petrol_q = petrol_q.filter(PetrolReimbursement.claim_date <= end_date)

    leads = lead_q.all()
    attendance = att_q.all()
    travels = travel_q.all()
    claims = petrol_q.all()
    works = work_q.all()

    perf: dict = defaultdict(
        lambda: {
            "employee_id": None,
            "employee_name": "Unassigned",
            "leads_assigned": 0,
            "leads_converted": 0,
            "total_kw": 0.0,
            "attendance_days": 0,
            "travel_km": 0,
            "petrol_amount": 0.0,
            "completed_works": 0,
        }
    )

    for e in employees:
        perf[str(e.id)]["employee_id"] = str(e.id)
        perf[str(e.id)]["employee_name"] = e.full_name

    for l in leads:
        key = str(l.assigned_to) if l.assigned_to else "unassigned"
        if l.assigned_to:
            perf[key]["employee_id"] = str(l.assigned_to)
            perf[key]["employee_name"] = emp_map.get(l.assigned_to, "Unknown")
        perf[key]["leads_assigned"] += 1
        if l.is_converted:
            perf[key]["leads_converted"] += 1
        perf[key]["total_kw"] += float(l.required_kw or 0)

    for a in attendance:
        key = str(a.employee_id)
        perf[key]["employee_id"] = key
        perf[key]["employee_name"] = emp_map.get(a.employee_id, "Unknown")
        perf[key]["attendance_days"] += 1

    for t in travels:
        key = str(t.employee_id) if t.employee_id else "unassigned"
        if t.employee_id:
            perf[key]["employee_id"] = str(t.employee_id)
            perf[key]["employee_name"] = emp_map.get(t.employee_id, "Unknown")
        perf[key]["travel_km"] += t.calculated_distance_km

    for c in claims:
        key = str(c.employee_id)
        perf[key]["employee_id"] = key
        perf[key]["employee_name"] = emp_map.get(c.employee_id, "Unknown")
        perf[key]["petrol_amount"] += float(c.amount or Decimal("0"))

    for w in works:
        key = str(w.assigned_employee_id) if w.assigned_employee_id else "unassigned"
        if w.assigned_employee_id:
            perf[key]["employee_id"] = str(w.assigned_employee_id)
            perf[key]["employee_name"] = emp_map.get(w.assigned_employee_id, "Unknown")
        perf[key]["completed_works"] += 1

    return {
        "employee_reports": list(perf.values()),
        "totals": {
            "leads": len(leads),
            "converted_leads": sum(1 for l in leads if l.is_converted),
            "total_kw": sum(float(l.required_kw or 0) for l in leads),
            "attendance_records": len(attendance),
            "travel_km": sum(t.calculated_distance_km for t in travels),
            "petrol_total_amount": sum(float(c.amount) for c in claims),
            "completed_works": len(works),
        },
    }

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.db.session import get_db
from app.models.attendance import AttendanceRecord
from app.models.completed_work import CompletedWork
from app.models.lead import Lead
from app.models.travel import PetrolReimbursement, TravelLog
from app.models.user import ApprovalStatus, User, UserRole
from app.schemas.employee import EmployeeApprovalRequest, EmployeeOut, EmployeeUpdateRequest
from app.services.audit_service import record_audit_log
from app.utils.normalization import is_valid_phone, normalize_phone

router = APIRouter(prefix="/employees", tags=["Employees"])


def _generate_employee_code(db: Session, org_id: UUID) -> str:
    count = (
        db.query(User)
        .filter(User.organization_id == org_id, User.employee_code.isnot(None))
        .count()
    )
    return f"TRZ-{count + 1:04d}"


@router.get("", response_model=list[EmployeeOut])
def list_employees(
    approval_status: str | None = Query(default=None),
    active_only: bool = Query(default=False),
    search: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(User).filter(User.organization_id == current_user.organization_id)
    if current_user.role == UserRole.EMPLOYEE.value:
        # Regular employees only see approved active teammates for assignments/references.
        query = query.filter(
            User.approval_status == ApprovalStatus.APPROVED.value,
            User.is_active.is_(True),
        )
    else:
        if approval_status:
            query = query.filter(User.approval_status == approval_status)
        if active_only:
            query = query.filter(User.is_active.is_(True))

    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            (User.full_name.ilike(pattern))
            | (User.email.ilike(pattern))
            | (User.phone.ilike(pattern))
            | (User.employee_code.ilike(pattern))
        )
    return query.order_by(User.created_at.desc()).all()


@router.get("/pending", response_model=list[EmployeeOut])
def list_pending_employees(
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    return (
        db.query(User)
        .filter(
            User.organization_id == current_user.organization_id,
            User.approval_status == ApprovalStatus.PENDING.value,
        )
        .order_by(User.created_at.asc())
        .all()
    )


@router.get("/{employee_id}")
def get_employee_detail(
    employee_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == UserRole.EMPLOYEE.value and current_user.id != employee_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    emp = (
        db.query(User)
        .filter(User.id == employee_id, User.organization_id == current_user.organization_id)
        .first()
    )
    if not emp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found.")

    assigned_leads_count = (
        db.query(Lead)
        .filter(Lead.organization_id == emp.organization_id, Lead.assigned_to == emp.id)
        .count()
    )
    attendance_count = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.organization_id == emp.organization_id,
            AttendanceRecord.employee_id == emp.id,
        )
        .count()
    )
    travel_count = (
        db.query(TravelLog)
        .filter(TravelLog.organization_id == emp.organization_id, TravelLog.employee_id == emp.id)
        .count()
    )
    reimbursement_count = (
        db.query(PetrolReimbursement)
        .filter(
            PetrolReimbursement.organization_id == emp.organization_id,
            PetrolReimbursement.employee_id == emp.id,
        )
        .count()
    )
    completed_work_count = (
        db.query(CompletedWork)
        .filter(
            CompletedWork.organization_id == emp.organization_id,
            CompletedWork.assigned_employee_id == emp.id,
        )
        .count()
    )

    return {
        "employee": EmployeeOut.model_validate(emp),
        "metrics": {
            "assigned_leads": assigned_leads_count,
            "attendance_days": attendance_count,
            "travel_logs": travel_count,
            "petrol_claims": reimbursement_count,
            "completed_works": completed_work_count,
        },
    }


@router.post("/{employee_id}/approval", response_model=EmployeeOut)
def approve_or_reject_employee(
    employee_id: UUID,
    payload: EmployeeApprovalRequest,
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    emp = (
        db.query(User)
        .filter(User.id == employee_id, User.organization_id == current_user.organization_id)
        .first()
    )
    if not emp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found.")
    if emp.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot approve or reject your own account.",
        )

    emp.approval_status = payload.decision
    emp.approved_by = current_user.id
    emp.approved_at = datetime.now(timezone.utc)

    if payload.decision == ApprovalStatus.APPROVED.value:
        emp.rejection_reason = None
        if payload.role:
            emp.role = payload.role
        if not emp.employee_code:
            emp.employee_code = payload.employee_code or _generate_employee_code(
                db, current_user.organization_id
            )
        if payload.department is not None:
            emp.department = payload.department
        if payload.designation is not None:
            emp.designation = payload.designation
        if payload.joining_date is not None:
            emp.joining_date = payload.joining_date
    else:
        emp.rejection_reason = payload.rejection_reason or "Rejected by administrator"

    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action=f"employee.{payload.decision}",
        entity_type="user",
        entity_id=emp.id,
        changes={
            "decision": payload.decision,
            "role": emp.role,
            "employee_code": emp.employee_code,
            "rejection_reason": emp.rejection_reason,
        },
    )
    db.commit()
    db.refresh(emp)
    return emp


@router.patch("/{employee_id}", response_model=EmployeeOut)
def update_employee(
    employee_id: UUID,
    payload: EmployeeUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    emp = (
        db.query(User)
        .filter(User.id == employee_id, User.organization_id == current_user.organization_id)
        .first()
    )
    if not emp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found.")

    if emp.role == UserRole.OWNER.value and current_user.role != UserRole.OWNER.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an Owner can modify an Owner account.",
        )

    changes: dict = {}
    if payload.role is not None:
        if payload.role == UserRole.OWNER.value and current_user.role != UserRole.OWNER.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an Owner can assign the Owner role.",
            )
        if emp.id == current_user.id and payload.role != emp.role:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot change your own role.",
            )
        changes["role"] = {"from": emp.role, "to": payload.role}
        emp.role = payload.role

    if payload.is_active is not None:
        if emp.id == current_user.id and not payload.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot deactivate your own account.",
            )
        changes["is_active"] = {"from": emp.is_active, "to": payload.is_active}
        emp.is_active = payload.is_active

    if payload.full_name is not None:
        emp.full_name = payload.full_name.strip()
    if payload.phone is not None:
        if not is_valid_phone(payload.phone):
            raise HTTPException(status_code=400, detail="Invalid phone number.")
        emp.phone = normalize_phone(payload.phone) or payload.phone.strip()
    if payload.employee_code is not None:
        emp.employee_code = payload.employee_code.strip() or None
    if payload.department is not None:
        emp.department = payload.department.strip() or None
    if payload.designation is not None:
        emp.designation = payload.designation.strip() or None
    if payload.joining_date is not None:
        emp.joining_date = payload.joining_date

    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="employee.update",
        entity_type="user",
        entity_id=emp.id,
        changes=changes or {"updated_fields": list(payload.model_dump(exclude_unset=True).keys())},
    )
    db.commit()
    db.refresh(emp)
    return emp

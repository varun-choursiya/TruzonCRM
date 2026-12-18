from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.db.session import get_db
from app.models.travel import PetrolRateConfig, PetrolReimbursement, TravelLog
from app.models.user import User, UserRole
from app.schemas.travel import (
    TravelLogApprovalRequest,
    TravelLogAssignRequest,
    TravelLogCreate,
    TravelLogOut,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/travel", tags=["Travel"])


def get_effective_petrol_rate(
    db: Session, org_id: UUID, target_date: date
) -> PetrolRateConfig | None:
    """Return the active petrol rate config effective on or before target_date."""
    return (
        db.query(PetrolRateConfig)
        .filter(
            PetrolRateConfig.organization_id == org_id,
            PetrolRateConfig.effective_from <= target_date,
        )
        .order_by(PetrolRateConfig.effective_from.desc(), PetrolRateConfig.created_at.desc())
        .first()
    )


def _enrich_travel(db: Session, org_id: UUID, logs: list[TravelLog]) -> list[TravelLogOut]:
    user_ids = {
        uid
        for l in logs
        for uid in (l.employee_id, l.created_by)
        if uid is not None
    }
    users_map = {}
    if user_ids:
        users = db.query(User).filter(User.organization_id == org_id, User.id.in_(user_ids)).all()
        users_map = {u.id: u.full_name for u in users}
    result = []
    for log in logs:
        out = TravelLogOut.model_validate(log)
        out.employee_name = users_map.get(log.employee_id) if log.employee_id else None
        out.created_by_name = users_map.get(log.created_by) if log.created_by else None
        result.append(out)
    return result


@router.get("", response_model=list[TravelLogOut])
def list_travel_logs(
    employee_id: UUID | None = Query(default=None),
    owner_id: UUID | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    approval_status: str | None = Query(default=None),
    needs_review: bool | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(TravelLog).filter(TravelLog.organization_id == current_user.organization_id)
    if current_user.role == UserRole.EMPLOYEE.value:
        query = query.filter(
            or_(TravelLog.employee_id == current_user.id, TravelLog.created_by == current_user.id)
        )
    else:
        if owner_id:
            query = query.filter(
                or_(TravelLog.employee_id == owner_id, TravelLog.created_by == owner_id)
            )
        if employee_id:
            query = query.filter(TravelLog.employee_id == employee_id)

    if start_date:
        query = query.filter(TravelLog.travel_date >= start_date)
    if end_date:
        query = query.filter(TravelLog.travel_date <= end_date)
    if approval_status:
        query = query.filter(TravelLog.approval_status == approval_status)
    if needs_review is not None:
        query = query.filter(TravelLog.needs_admin_review == needs_review)

    logs = query.order_by(TravelLog.travel_date.desc(), TravelLog.created_at.desc()).all()
    return _enrich_travel(db, current_user.organization_id, logs)


@router.post("", response_model=TravelLogOut, status_code=status.HTTP_201_CREATED)
def create_travel_log(
    payload: TravelLogCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_employee_id = current_user.id
    if payload.employee_id and payload.employee_id != current_user.id:
        if current_user.role == UserRole.EMPLOYEE.value:
            raise HTTPException(
                status_code=403, detail="Only administrators can log travel for other employees."
            )
        target_employee_id = payload.employee_id

    dup = (
        db.query(TravelLog)
        .filter(
            TravelLog.organization_id == current_user.organization_id,
            TravelLog.employee_id == target_employee_id,
            TravelLog.travel_date == payload.travel_date,
        )
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Travel entry already exists for {payload.travel_date.isoformat()}.",
        )

    is_zero = payload.morning_odometer == 0 and payload.evening_odometer == 0
    distance = payload.evening_odometer - payload.morning_odometer

    log = TravelLog(
        organization_id=current_user.organization_id,
        employee_id=target_employee_id,
        travel_date=payload.travel_date,
        morning_odometer=payload.morning_odometer,
        evening_odometer=payload.evening_odometer,
        calculated_distance_km=distance,
        is_zero_reading=is_zero,
        has_distance_discrepancy=False,
        notes=payload.notes,
        approval_status="pending",
        created_by=current_user.id,
    )
    db.add(log)
    db.flush()
    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="travel.create",
        entity_type="travel_log",
        entity_id=log.id,
        changes={"date": payload.travel_date.isoformat(), "distance_km": distance},
    )
    db.commit()
    db.refresh(log)
    return _enrich_travel(db, current_user.organization_id, [log])[0]


@router.post("/{travel_id}/assign", response_model=TravelLogOut)
def assign_travel_employee(
    travel_id: UUID,
    payload: TravelLogAssignRequest,
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    log = (
        db.query(TravelLog)
        .filter(TravelLog.id == travel_id, TravelLog.organization_id == current_user.organization_id)
        .first()
    )
    if not log:
        raise HTTPException(status_code=404, detail="Travel entry not found.")

    emp = (
        db.query(User)
        .filter(
            User.id == payload.employee_id,
            User.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found.")

    dup = (
        db.query(TravelLog)
        .filter(
            TravelLog.organization_id == current_user.organization_id,
            TravelLog.employee_id == payload.employee_id,
            TravelLog.travel_date == log.travel_date,
            TravelLog.id != log.id,
        )
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=409,
            detail=f"Employee already has a travel record for {log.travel_date.isoformat()}.",
        )

    log.employee_id = payload.employee_id
    log.needs_admin_review = False
    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="travel.assign",
        entity_type="travel_log",
        entity_id=log.id,
        changes={"employee_id": str(payload.employee_id)},
    )
    db.commit()
    db.refresh(log)
    return _enrich_travel(db, current_user.organization_id, [log])[0]


@router.post("/{travel_id}/approval", response_model=TravelLogOut)
def approve_or_reject_travel(
    travel_id: UUID,
    payload: TravelLogApprovalRequest,
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    log = (
        db.query(TravelLog)
        .filter(TravelLog.id == travel_id, TravelLog.organization_id == current_user.organization_id)
        .first()
    )
    if not log:
        raise HTTPException(status_code=404, detail="Travel entry not found.")

    if payload.decision == "approved" and not log.employee_id:
        raise HTTPException(
            status_code=400,
            detail="Assign an employee to this imported travel entry before approving.",
        )

    log.approval_status = payload.decision
    log.approved_by = current_user.id
    log.approved_at = datetime.now(timezone.utc)
    log.rejection_reason = payload.rejection_reason if payload.decision == "rejected" else None

    if payload.decision == "approved" and log.employee_id and log.calculated_distance_km > 0:
        existing_claim = (
            db.query(PetrolReimbursement)
            .filter(
                PetrolReimbursement.organization_id == current_user.organization_id,
                PetrolReimbursement.travel_log_id == log.id,
            )
            .first()
        )
        if not existing_claim:
            rate_cfg = get_effective_petrol_rate(
                db, current_user.organization_id, log.travel_date
            )
            if rate_cfg:
                dist = Decimal(log.calculated_distance_km)
                amount = (dist * rate_cfg.rate_per_km).quantize(Decimal("0.01"))
                db.add(
                    PetrolReimbursement(
                        organization_id=current_user.organization_id,
                        employee_id=log.employee_id,
                        travel_log_id=log.id,
                        claim_date=log.travel_date,
                        approved_distance_km=dist,
                        rate_per_km_snapshot=rate_cfg.rate_per_km,
                        amount=amount,
                        approval_status="pending",
                        payment_status="unpaid",
                        notes=f"Auto-calculated from travel log ({log.travel_date.isoformat()})",
                    )
                )

    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action=f"travel.{payload.decision}",
        entity_type="travel_log",
        entity_id=log.id,
        changes={"decision": payload.decision, "distance_km": log.calculated_distance_km},
    )
    db.commit()
    db.refresh(log)
    return _enrich_travel(db, current_user.organization_id, [log])[0]

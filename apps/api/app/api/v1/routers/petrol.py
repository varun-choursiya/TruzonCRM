import io
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID

import openpyxl
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.v1.routers.travel import get_effective_petrol_rate
from app.core.security import get_current_user, require_roles
from app.db.session import get_db
from app.models.travel import PetrolRateConfig, PetrolReimbursement, TravelLog
from app.models.user import User, UserRole
from app.schemas.travel import (
    PetrolApprovalRequest,
    PetrolPaymentRequest,
    PetrolRateConfigCreate,
    PetrolRateConfigOut,
    PetrolReimbursementCreate,
    PetrolReimbursementOut,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/petrol", tags=["Petrol Reimbursement"])


def _enrich_claims(
    db: Session, org_id: UUID, claims: list[PetrolReimbursement]
) -> list[PetrolReimbursementOut]:
    emp_ids = {c.employee_id for c in claims}
    users_map = {}
    if emp_ids:
        users = db.query(User).filter(User.organization_id == org_id, User.id.in_(emp_ids)).all()
        users_map = {u.id: u.full_name for u in users}
    result = []
    for c in claims:
        out = PetrolReimbursementOut.model_validate(c)
        out.employee_name = users_map.get(c.employee_id)
        result.append(out)
    return result


@router.get("/rates", response_model=list[PetrolRateConfigOut])
def list_petrol_rates(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(PetrolRateConfig)
        .filter(PetrolRateConfig.organization_id == current_user.organization_id)
        .order_by(PetrolRateConfig.effective_from.desc(), PetrolRateConfig.created_at.desc())
        .all()
    )


@router.post("/rates", response_model=PetrolRateConfigOut, status_code=status.HTTP_201_CREATED)
def configure_petrol_rate(
    payload: PetrolRateConfigCreate,
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    # Append historical rate record rather than overwriting past rates.
    cfg = PetrolRateConfig(
        organization_id=current_user.organization_id,
        rate_per_km=payload.rate_per_km.quantize(Decimal("0.01")),
        effective_from=payload.effective_from,
        policy_notes=payload.policy_notes,
        requires_travel_approval=payload.requires_travel_approval,
        created_by=current_user.id,
    )
    db.add(cfg)
    db.flush()
    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="petrol_rate.configure",
        entity_type="petrol_rate_config",
        entity_id=cfg.id,
        changes={
            "rate_per_km": str(cfg.rate_per_km),
            "effective_from": cfg.effective_from.isoformat(),
        },
    )
    db.commit()
    db.refresh(cfg)
    return cfg


@router.get("/reimbursements", response_model=list[PetrolReimbursementOut])
def list_reimbursements(
    employee_id: UUID | None = Query(default=None),
    approval_status: str | None = Query(default=None),
    payment_status: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(PetrolReimbursement).filter(
        PetrolReimbursement.organization_id == current_user.organization_id
    )
    if current_user.role == UserRole.EMPLOYEE.value:
        query = query.filter(PetrolReimbursement.employee_id == current_user.id)
    elif employee_id:
        query = query.filter(PetrolReimbursement.employee_id == employee_id)

    if approval_status:
        query = query.filter(PetrolReimbursement.approval_status == approval_status)
    if payment_status:
        query = query.filter(PetrolReimbursement.payment_status == payment_status)
    if start_date:
        query = query.filter(PetrolReimbursement.claim_date >= start_date)
    if end_date:
        query = query.filter(PetrolReimbursement.claim_date <= end_date)

    claims = query.order_by(
        PetrolReimbursement.claim_date.desc(), PetrolReimbursement.created_at.desc()
    ).all()
    return _enrich_claims(db, current_user.organization_id, claims)


@router.post(
    "/reimbursements", response_model=PetrolReimbursementOut, status_code=status.HTTP_201_CREATED
)
def create_reimbursement(
    payload: PetrolReimbursementCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_emp_id = current_user.id
    if payload.employee_id and payload.employee_id != current_user.id:
        if current_user.role == UserRole.EMPLOYEE.value:
            raise HTTPException(
                status_code=403, detail="Only administrators can create claims for others."
            )
        target_emp_id = payload.employee_id

    rate_cfg = get_effective_petrol_rate(db, current_user.organization_id, payload.claim_date)
    if not rate_cfg:
        raise HTTPException(
            status_code=400,
            detail="No petrol rate per KM is configured for this date. Ask an admin to configure Petrol Settings.",
        )

    if payload.travel_log_id:
        travel = (
            db.query(TravelLog)
            .filter(
                TravelLog.id == payload.travel_log_id,
                TravelLog.organization_id == current_user.organization_id,
            )
            .first()
        )
        if not travel:
            raise HTTPException(status_code=404, detail="Referenced travel log not found.")
        if rate_cfg.requires_travel_approval and travel.approval_status != "approved":
            raise HTTPException(
                status_code=400,
                detail="Travel log must be approved before creating a reimbursement claim.",
            )

    amount = (payload.approved_distance_km * rate_cfg.rate_per_km).quantize(Decimal("0.01"))
    claim = PetrolReimbursement(
        organization_id=current_user.organization_id,
        employee_id=target_emp_id,
        travel_log_id=payload.travel_log_id,
        claim_date=payload.claim_date,
        approved_distance_km=payload.approved_distance_km.quantize(Decimal("0.01")),
        rate_per_km_snapshot=rate_cfg.rate_per_km,
        amount=amount,
        approval_status="pending",
        payment_status="unpaid",
        notes=payload.notes,
    )
    db.add(claim)
    db.flush()
    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="petrol_claim.create",
        entity_type="petrol_reimbursement",
        entity_id=claim.id,
        changes={"amount": str(amount), "rate": str(rate_cfg.rate_per_km)},
    )
    db.commit()
    db.refresh(claim)
    return _enrich_claims(db, current_user.organization_id, [claim])[0]


@router.post("/reimbursements/generate-missing")
def generate_missing_claims_for_approved_travel(
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    """Calculate claims for approved travel logs that do not have a reimbursement claim yet."""
    approved_logs = (
        db.query(TravelLog)
        .filter(
            TravelLog.organization_id == current_user.organization_id,
            TravelLog.approval_status == "approved",
            TravelLog.employee_id.isnot(None),
            TravelLog.calculated_distance_km > 0,
        )
        .all()
    )
    existing_log_ids = {
        r[0]
        for r in db.query(PetrolReimbursement.travel_log_id)
        .filter(
            PetrolReimbursement.organization_id == current_user.organization_id,
            PetrolReimbursement.travel_log_id.isnot(None),
        )
        .all()
    }
    created = 0
    skipped_no_rate = 0
    for log in approved_logs:
        if log.id in existing_log_ids:
            continue
        rate_cfg = get_effective_petrol_rate(db, current_user.organization_id, log.travel_date)
        if not rate_cfg:
            skipped_no_rate += 1
            continue
        dist = Decimal(log.calculated_distance_km)
        db.add(
            PetrolReimbursement(
                organization_id=current_user.organization_id,
                employee_id=log.employee_id,
                travel_log_id=log.id,
                claim_date=log.travel_date,
                approved_distance_km=dist,
                rate_per_km_snapshot=rate_cfg.rate_per_km,
                amount=(dist * rate_cfg.rate_per_km).quantize(Decimal("0.01")),
                approval_status="pending",
                payment_status="unpaid",
                notes=f"Auto-calculated from travel log ({log.travel_date.isoformat()})",
            )
        )
        created += 1
    db.commit()
    return {"created": created, "skipped_no_rate": skipped_no_rate}


@router.post("/reimbursements/{claim_id}/approval", response_model=PetrolReimbursementOut)
def approve_or_reject_claim(
    claim_id: UUID,
    payload: PetrolApprovalRequest,
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    claim = (
        db.query(PetrolReimbursement)
        .filter(
            PetrolReimbursement.id == claim_id,
            PetrolReimbursement.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not claim:
        raise HTTPException(status_code=404, detail="Reimbursement claim not found.")

    # Do NOT auto-mark payment_status as paid when approved.
    claim.approval_status = payload.decision
    claim.approved_by = current_user.id
    claim.approved_at = datetime.now(timezone.utc)
    if payload.notes is not None:
        claim.notes = payload.notes

    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action=f"petrol_claim.{payload.decision}",
        entity_type="petrol_reimbursement",
        entity_id=claim.id,
        changes={"approval_status": claim.approval_status, "payment_status": claim.payment_status},
    )
    db.commit()
    db.refresh(claim)
    return _enrich_claims(db, current_user.organization_id, [claim])[0]


@router.post("/reimbursements/{claim_id}/pay", response_model=PetrolReimbursementOut)
def mark_claim_paid(
    claim_id: UUID,
    payload: PetrolPaymentRequest,
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    claim = (
        db.query(PetrolReimbursement)
        .filter(
            PetrolReimbursement.id == claim_id,
            PetrolReimbursement.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not claim:
        raise HTTPException(status_code=404, detail="Reimbursement claim not found.")
    if claim.approval_status != "approved":
        raise HTTPException(
            status_code=400, detail="Only approved reimbursement claims can be marked as paid."
        )

    claim.payment_status = "paid"
    claim.paid_by = current_user.id
    claim.paid_at = datetime.now(timezone.utc)
    claim.payment_reference = payload.payment_reference
    if payload.notes is not None:
        claim.notes = payload.notes

    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="petrol_claim.paid",
        entity_type="petrol_reimbursement",
        entity_id=claim.id,
        changes={"payment_reference": payload.payment_reference, "amount": str(claim.amount)},
    )
    db.commit()
    db.refresh(claim)
    return _enrich_claims(db, current_user.organization_id, [claim])[0]


@router.get("/export.xlsx")
def export_petrol_report_xlsx(
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    claims = (
        db.query(PetrolReimbursement)
        .filter(PetrolReimbursement.organization_id == current_user.organization_id)
        .order_by(PetrolReimbursement.claim_date.desc())
        .all()
    )
    enriched = _enrich_claims(db, current_user.organization_id, claims)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Petrol Reimbursements"
    ws.append(
        [
            "Claim Date",
            "Employee",
            "Distance (KM)",
            "Rate / KM",
            "Amount",
            "Approval Status",
            "Payment Status",
            "Payment Reference",
            "Notes",
        ]
    )
    for item in enriched:
        ws.append(
            [
                item.claim_date.isoformat(),
                item.employee_name or "",
                float(item.approved_distance_km),
                float(item.rate_per_km_snapshot),
                float(item.amount),
                item.approval_status,
                item.payment_status,
                item.payment_reference or "",
                item.notes or "",
            ]
        )

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="truzon_petrol_reimbursements.xlsx"'},
    )

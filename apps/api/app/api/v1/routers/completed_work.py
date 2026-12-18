from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.db.session import get_db
from app.models.completed_work import CompletedWork
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse
from app.schemas.completed_work import (
    CompletedWorkCreate,
    CompletedWorkOut,
    CompletedWorkUpdate,
    CompletedWorkVerifyRequest,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/completed-work", tags=["Completed Work"])


def _enrich_works(
    db: Session, org_id: UUID, items: list[CompletedWork]
) -> list[CompletedWorkOut]:
    user_ids = {
        uid
        for i in items
        for uid in (i.assigned_employee_id, i.created_by)
        if uid is not None
    }
    users_map = {}
    if user_ids:
        users = db.query(User).filter(User.organization_id == org_id, User.id.in_(user_ids)).all()
        users_map = {u.id: u.full_name for u in users}
    result = []
    for item in items:
        out = CompletedWorkOut.model_validate(item)
        out.assigned_employee_name = (
            users_map.get(item.assigned_employee_id) if item.assigned_employee_id else None
        )
        out.created_by_name = users_map.get(item.created_by) if item.created_by else None
        result.append(out)
    return result


@router.get("", response_model=PaginatedResponse[CompletedWorkOut])
def list_completed_works(
    search: str | None = Query(default=None),
    work_type: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    assigned_employee_id: UUID | None = Query(default=None),
    owner_id: UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(CompletedWork).filter(
        CompletedWork.organization_id == current_user.organization_id
    )
    if current_user.role == UserRole.EMPLOYEE.value:
        query = query.filter(
            or_(
                CompletedWork.created_by == current_user.id,
                CompletedWork.assigned_employee_id == current_user.id,
            )
        )
    else:
        if owner_id:
            query = query.filter(
                or_(
                    CompletedWork.created_by == owner_id,
                    CompletedWork.assigned_employee_id == owner_id,
                )
            )
        if assigned_employee_id:
            query = query.filter(CompletedWork.assigned_employee_id == assigned_employee_id)

    if work_type:
        query = query.filter(CompletedWork.work_type == work_type)
    if verification_status:
        query = query.filter(CompletedWork.verification_status == verification_status)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            (CompletedWork.customer_name.ilike(pattern))
            | (CompletedWork.team_members.ilike(pattern))
            | (CompletedWork.notes.ilike(pattern))
        )

    total = query.count()
    items = (
        query.order_by(CompletedWork.completion_date.desc().nullslast(), CompletedWork.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse(
        items=_enrich_works(db, current_user.organization_id, items),
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=CompletedWorkOut, status_code=status.HTTP_201_CREATED)
def create_completed_work(
    payload: CompletedWorkCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assigned_id = payload.assigned_employee_id or current_user.id
    if current_user.role == UserRole.EMPLOYEE.value:
        assigned_id = current_user.id

    item = CompletedWork(
        organization_id=current_user.organization_id,
        lead_id=payload.lead_id,
        customer_id=payload.customer_id,
        customer_name=payload.customer_name.strip(),
        assigned_employee_id=assigned_id,
        team_members=payload.team_members,
        work_type=payload.work_type,
        completion_date=payload.completion_date,
        completion_status=payload.completion_status,
        verification_status="pending",
        notes=payload.notes,
        created_by=current_user.id,
    )
    db.add(item)
    db.flush()
    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="completed_work.create",
        entity_type="completed_work",
        entity_id=item.id,
    )
    db.commit()
    db.refresh(item)
    return _enrich_works(db, current_user.organization_id, [item])[0]


@router.patch("/{work_id}", response_model=CompletedWorkOut)
def update_completed_work(
    work_id: UUID,
    payload: CompletedWorkUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = (
        db.query(CompletedWork)
        .filter(
            CompletedWork.id == work_id,
            CompletedWork.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Completed work record not found.")
    if (
        current_user.role == UserRole.EMPLOYEE.value
        and item.created_by != current_user.id
        and item.assigned_employee_id != current_user.id
    ):
        raise HTTPException(status_code=403, detail="Access denied.")

    data = payload.model_dump(exclude_unset=True)
    if current_user.role == UserRole.EMPLOYEE.value:
        data.pop("assigned_employee_id", None)
    for field, value in data.items():
        setattr(item, field, value)

    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="completed_work.update",
        entity_type="completed_work",
        entity_id=item.id,
    )
    db.commit()
    db.refresh(item)
    return _enrich_works(db, current_user.organization_id, [item])[0]


@router.post("/{work_id}/verify", response_model=CompletedWorkOut)
def verify_completed_work(
    work_id: UUID,
    payload: CompletedWorkVerifyRequest,
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    item = (
        db.query(CompletedWork)
        .filter(
            CompletedWork.id == work_id,
            CompletedWork.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Completed work record not found.")

    item.verification_status = payload.verification_status
    if payload.work_type:
        item.work_type = payload.work_type
    if payload.notes is not None:
        item.notes = payload.notes
    item.verified_by = current_user.id
    item.verified_at = datetime.now(timezone.utc)
    item.needs_admin_review = False

    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action=f"completed_work.{payload.verification_status}",
        entity_type="completed_work",
        entity_id=item.id,
    )
    db.commit()
    db.refresh(item)
    return _enrich_works(db, current_user.organization_id, [item])[0]

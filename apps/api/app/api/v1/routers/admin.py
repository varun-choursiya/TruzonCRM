from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import require_roles
from app.db.session import get_db
from app.models.audit import AuditLog
from app.models.organization import Organization
from app.models.user import User, UserRole
from app.schemas.dashboard import AuditLogOut
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/admin", tags=["Administration"])


class OrganizationSettingsUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=200)


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    entity_type: str | None = Query(default=None),
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    query = db.query(AuditLog).filter(AuditLog.organization_id == current_user.organization_id)
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)
    logs = query.order_by(AuditLog.created_at.desc()).limit(limit).all()

    actor_ids = {l.actor_id for l in logs if l.actor_id}
    actors_map = {}
    if actor_ids:
        users = (
            db.query(User)
            .filter(
                User.organization_id == current_user.organization_id,
                User.id.in_(actor_ids),
            )
            .all()
        )
        actors_map = {u.id: u.full_name for u in users}

    result = []
    for log in logs:
        out = AuditLogOut.model_validate(log)
        out.actor_name = actors_map.get(log.actor_id) if log.actor_id else None
        result.append(out)
    return result


@router.get("/organization")
def get_organization(
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found.")
    return {"id": org.id, "name": org.name, "slug": org.slug, "is_active": org.is_active}


@router.patch("/organization")
def update_organization(
    payload: OrganizationSettingsUpdate,
    current_user: User = Depends(require_roles(UserRole.OWNER.value)),
    db: Session = Depends(get_db),
):
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found.")
    old_name = org.name
    org.name = payload.name.strip()
    record_audit_log(
        db,
        organization_id=org.id,
        actor_id=current_user.id,
        action="organization.update",
        entity_type="organization",
        entity_id=org.id,
        changes={"name": {"from": old_name, "to": org.name}},
    )
    db.commit()
    db.refresh(org)
    return {"id": org.id, "name": org.name, "slug": org.slug, "is_active": org.is_active}

from uuid import UUID
from sqlalchemy.orm import Session

from app.models.audit import AuditLog


def record_audit_log(
    db: Session,
    *,
    organization_id: UUID,
    actor_id: UUID | None,
    action: str,
    entity_type: str,
    entity_id: str | UUID | None = None,
    changes: dict | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Append an immutable audit log entry inside the active DB transaction."""
    entry = AuditLog(
        organization_id=organization_id,
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        changes=changes,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.v1.routers.customers import _enrich_customers, next_customer_code
from app.core.security import get_current_user, require_roles
from app.db.session import get_db
from app.models.customer import Customer
from app.models.follow_up import FollowUp
from app.models.lead import Lead, LeadActivity
from app.models.user import User, UserRole
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.follow_up import (
    FollowUpCreate,
    FollowUpOut,
    FollowUpUpdate,
    MoveToCustomerRequest,
)
from app.schemas.lead import CustomerOut
from app.services.audit_service import record_audit_log
from app.utils.normalization import is_valid_phone, normalize_phone

router = APIRouter(prefix="/follow-ups", tags=["Follow-ups"])


def _compute_status(fu: FollowUp, now: datetime) -> str:
    if fu.status == "pending" and fu.next_followup_at is not None:
        due = fu.next_followup_at
        if due.tzinfo is None:
            due = due.replace(tzinfo=timezone.utc)
        if due < now:
            return "overdue"
    return fu.status


def _enrich_follow_ups(db: Session, org_id: UUID, items: list[FollowUp]) -> list[FollowUpOut]:
    now = datetime.now(timezone.utc)
    user_ids = {
        uid
        for i in items
        for uid in (i.assigned_to, i.created_by)
        if uid is not None
    }
    users_map = {}
    if user_ids:
        users = db.query(User).filter(User.organization_id == org_id, User.id.in_(user_ids)).all()
        users_map = {u.id: u.full_name for u in users}

    result = []
    for fu in items:
        data = {
            "id": fu.id,
            "organization_id": fu.organization_id,
            "lead_id": fu.lead_id,
            "customer_id": fu.customer_id,
            "customer_name": fu.customer_name,
            "contact_number": fu.contact_number,
            "required_kw": fu.required_kw,
            "assigned_to": fu.assigned_to,
            "assigned_employee_name": users_map.get(fu.assigned_to) if fu.assigned_to else None,
            "notes": fu.notes,
            "next_followup_at": fu.next_followup_at,
            "status": fu.status,
            "computed_status": _compute_status(fu, now),
            "outcome": fu.outcome,
            "completed_at": fu.completed_at,
            "reminder_sent": fu.reminder_sent,
            "needs_admin_review": fu.needs_admin_review,
            "created_by": fu.created_by,
            "created_by_name": users_map.get(fu.created_by) if fu.created_by else None,
            "created_at": fu.created_at,
            "updated_at": fu.updated_at,
        }
        result.append(FollowUpOut(**data))
    return result


@router.get("", response_model=PaginatedResponse[FollowUpOut])
def list_follow_ups(
    search: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    assigned_to: UUID | None = Query(default=None),
    owner_id: UUID | None = Query(default=None),
    lead_id: UUID | None = Query(default=None),
    customer_id: UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(FollowUp).filter(FollowUp.organization_id == current_user.organization_id)

    if current_user.role == UserRole.EMPLOYEE.value:
        query = query.filter(
            or_(FollowUp.created_by == current_user.id, FollowUp.assigned_to == current_user.id)
        )
    else:
        if owner_id:
            query = query.filter(
                or_(FollowUp.created_by == owner_id, FollowUp.assigned_to == owner_id)
            )
        if assigned_to:
            query = query.filter(FollowUp.assigned_to == assigned_to)

    if lead_id:
        query = query.filter(FollowUp.lead_id == lead_id)
    if customer_id:
        query = query.filter(FollowUp.customer_id == customer_id)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            (FollowUp.customer_name.ilike(pattern))
            | (FollowUp.contact_number.ilike(pattern))
            | (FollowUp.notes.ilike(pattern))
        )

    rows = query.order_by(FollowUp.next_followup_at.asc().nullslast(), FollowUp.created_at.desc()).all()
    enriched = _enrich_follow_ups(db, current_user.organization_id, rows)
    if status_filter:
        enriched = [item for item in enriched if item.computed_status == status_filter]

    total = len(enriched)
    start = (page - 1) * page_size
    paged = enriched[start : start + page_size]
    return PaginatedResponse(items=paged, total=total, page=page, page_size=page_size)


@router.post("", response_model=FollowUpOut, status_code=status.HTTP_201_CREATED)
def create_follow_up(
    payload: FollowUpCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assigned_to = payload.assigned_to or current_user.id
    if current_user.role == UserRole.EMPLOYEE.value:
        assigned_to = current_user.id

    fu = FollowUp(
        organization_id=current_user.organization_id,
        lead_id=payload.lead_id,
        customer_id=payload.customer_id,
        customer_name=payload.customer_name.strip(),
        contact_number=payload.contact_number.strip() if payload.contact_number else None,
        required_kw=payload.required_kw,
        assigned_to=assigned_to,
        notes=payload.notes.strip(),
        next_followup_at=payload.next_followup_at,
        status=payload.status,
        completed_at=datetime.now(timezone.utc) if payload.status == "completed" else None,
        created_by=current_user.id,
    )
    db.add(fu)
    db.flush()
    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="follow_up.create",
        entity_type="follow_up",
        entity_id=fu.id,
    )
    db.commit()
    db.refresh(fu)
    return _enrich_follow_ups(db, current_user.organization_id, [fu])[0]


@router.patch("/{followup_id}", response_model=FollowUpOut)
def update_follow_up(
    followup_id: UUID,
    payload: FollowUpUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fu = (
        db.query(FollowUp)
        .filter(
            FollowUp.id == followup_id,
            FollowUp.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not fu:
        raise HTTPException(status_code=404, detail="Follow-up not found.")
    if (
        current_user.role == UserRole.EMPLOYEE.value
        and fu.created_by != current_user.id
        and fu.assigned_to != current_user.id
    ):
        raise HTTPException(status_code=403, detail="Access denied.")

    data = payload.model_dump(exclude_unset=True)
    if current_user.role == UserRole.EMPLOYEE.value and "assigned_to" in data:
        data.pop("assigned_to")
    for field, value in data.items():
        setattr(fu, field, value)

    if data.get("status") == "completed" and fu.completed_at is None:
        fu.completed_at = datetime.now(timezone.utc)

    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="follow_up.update",
        entity_type="follow_up",
        entity_id=fu.id,
    )
    db.commit()
    db.refresh(fu)
    return _enrich_follow_ups(db, current_user.organization_id, [fu])[0]


@router.delete("/{followup_id}", response_model=MessageResponse)
def delete_follow_up(
    followup_id: UUID,
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    fu = (
        db.query(FollowUp)
        .filter(
            FollowUp.id == followup_id,
            FollowUp.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not fu:
        raise HTTPException(status_code=404, detail="Follow-up not found.")
    db.delete(fu)
    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="follow_up.delete",
        entity_type="follow_up",
        entity_id=followup_id,
    )
    db.commit()
    return MessageResponse(message="Follow-up deleted.")


@router.post("/{followup_id}/move-to-customer", response_model=CustomerOut)
def move_followup_to_customer(
    followup_id: UUID,
    payload: MoveToCustomerRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fu = (
        db.query(FollowUp)
        .filter(
            FollowUp.id == followup_id,
            FollowUp.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not fu:
        raise HTTPException(status_code=404, detail="Follow-up not found.")
    if (
        current_user.role == UserRole.EMPLOYEE.value
        and fu.created_by != current_user.id
        and fu.assigned_to != current_user.id
    ):
        raise HTTPException(status_code=403, detail="Access denied.")

    linked_lead = (
        db.query(Lead)
        .filter(Lead.id == fu.lead_id, Lead.organization_id == current_user.organization_id)
        .first()
        if fu.lead_id
        else None
    )

    raw_phone = payload.phone or fu.contact_number or (linked_lead.phone if linked_lead else None)
    if not raw_phone or not is_valid_phone(raw_phone):
        raise HTTPException(
            status_code=400,
            detail="A valid phone number is required before moving to Customers.",
        )
    norm_phone = normalize_phone(raw_phone)
    assert norm_phone is not None

    customer = None
    if fu.customer_id:
        customer = (
            db.query(Customer)
            .filter(
                Customer.id == fu.customer_id,
                Customer.organization_id == current_user.organization_id,
            )
            .first()
        )
    if not customer:
        cust_q = db.query(Customer).filter(
            Customer.organization_id == current_user.organization_id,
            Customer.normalized_phone == norm_phone,
        )
        if current_user.role == UserRole.EMPLOYEE.value:
            cust_q = cust_q.filter(
                or_(Customer.created_by == current_user.id, Customer.assigned_to == current_user.id)
            )
        customer = cust_q.first()

    if customer:
        if payload.required_kw is not None:
            customer.required_kw = payload.required_kw
        if payload.quotation_sent:
            customer.quotation_sent = True
        if payload.site_visit_done:
            customer.site_visit_done = True
        if payload.notes:
            customer.notes = payload.notes
    else:
        customer = Customer(
            organization_id=current_user.organization_id,
            customer_code=next_customer_code(db, current_user.organization_id),
            name=fu.customer_name,
            phone=raw_phone.strip(),
            normalized_phone=norm_phone,
            area=payload.area or (linked_lead.area if linked_lead else None),
            city=payload.city or (linked_lead.city if linked_lead else None),
            customer_type=linked_lead.customer_type if linked_lead else "residential",
            required_kw=payload.required_kw if payload.required_kw is not None else fu.required_kw,
            quotation_sent=payload.quotation_sent,
            site_visit_done=payload.site_visit_done,
            project_status="quotation_visit",
            notes=payload.notes or fu.notes,
            assigned_to=fu.assigned_to or current_user.id,
            created_by=current_user.id,
        )
        db.add(customer)
        db.flush()

    fu.customer_id = customer.id
    fu.status = "completed"
    fu.completed_at = datetime.now(timezone.utc)
    fu.outcome = "Interested — moved to Customers (Quotation / Visit)"

    if linked_lead:
        linked_lead.customer_id = customer.id
        linked_lead.is_converted = True
        linked_lead.converted_at = datetime.now(timezone.utc)
        linked_lead.status = "converted"
        db.add(
            LeadActivity(
                organization_id=current_user.organization_id,
                lead_id=linked_lead.id,
                actor_id=current_user.id,
                activity_type="converted",
                summary=f"Moved from Follow-up to Customer {customer.customer_code}",
                details={"customer_id": str(customer.id)},
            )
        )

    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="follow_up.move_to_customer",
        entity_type="customer",
        entity_id=customer.id,
        changes={"follow_up_id": str(fu.id)},
    )
    db.commit()
    db.refresh(customer)
    return _enrich_customers(db, current_user.organization_id, [customer])[0]

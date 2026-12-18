from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.completed_work import CompletedWork
from app.models.customer import Customer
from app.models.lead import Lead
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse
from app.schemas.completed_work import CompletedWorkOut
from app.schemas.lead import (
    CustomerCreate,
    CustomerOut,
    CustomerUpdate,
    ShiftCustomerToProgressRequest,
)
from app.services.audit_service import record_audit_log
from app.utils.normalization import is_valid_phone, normalize_phone

router = APIRouter(prefix="/customers", tags=["Customers"])


def next_customer_code(db: Session, org_id: UUID) -> str:
    count = db.query(Customer).filter(Customer.organization_id == org_id).count()
    return f"TRZ-CUS-{count + 1:04d}"


def _enrich_customers(db: Session, org_id: UUID, items: list[Customer]) -> list[CustomerOut]:
    user_ids = {
        uid
        for c in items
        for uid in (c.assigned_to, c.created_by)
        if uid is not None
    }
    users_map = {}
    if user_ids:
        users = db.query(User).filter(User.organization_id == org_id, User.id.in_(user_ids)).all()
        users_map = {u.id: u.full_name for u in users}
    result = []
    for c in items:
        out = CustomerOut.model_validate(c)
        out.assigned_employee_name = users_map.get(c.assigned_to) if c.assigned_to else None
        out.created_by_name = users_map.get(c.created_by) if c.created_by else None
        result.append(out)
    return result


@router.get("", response_model=PaginatedResponse[CustomerOut])
def list_customers(
    search: str | None = Query(default=None),
    customer_type: str | None = Query(default=None),
    owner_id: UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Customer).filter(Customer.organization_id == current_user.organization_id)

    if current_user.role == UserRole.EMPLOYEE.value:
        query = query.filter(
            or_(Customer.created_by == current_user.id, Customer.assigned_to == current_user.id)
        )
    elif owner_id:
        query = query.filter(
            or_(Customer.created_by == owner_id, Customer.assigned_to == owner_id)
        )

    if customer_type:
        query = query.filter(Customer.customer_type == customer_type)
    if search:
        pattern = f"%{search.strip()}%"
        norm = normalize_phone(search) or search.strip()
        query = query.filter(
            (Customer.name.ilike(pattern))
            | (Customer.phone.ilike(pattern))
            | (Customer.normalized_phone.ilike(f"%{norm}%"))
            | (Customer.city.ilike(pattern))
            | (Customer.area.ilike(pattern))
            | (Customer.customer_code.ilike(pattern))
        )
    total = query.count()
    items = (
        query.order_by(Customer.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse(
        items=_enrich_customers(db, current_user.organization_id, items),
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not is_valid_phone(payload.phone):
        raise HTTPException(status_code=400, detail="Valid phone number is required.")
    norm_phone = normalize_phone(payload.phone)
    assert norm_phone is not None

    dup_query = db.query(Customer).filter(
        Customer.organization_id == current_user.organization_id,
        Customer.normalized_phone == norm_phone,
    )
    if current_user.role == UserRole.EMPLOYEE.value:
        dup_query = dup_query.filter(
            or_(Customer.created_by == current_user.id, Customer.assigned_to == current_user.id)
        )
    duplicate = dup_query.first()
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Customer with phone {payload.phone} already exists ({duplicate.customer_code}: {duplicate.name}).",
        )

    assigned_to = payload.assigned_to
    if current_user.role == UserRole.EMPLOYEE.value:
        assigned_to = current_user.id

    customer = Customer(
        organization_id=current_user.organization_id,
        customer_code=next_customer_code(db, current_user.organization_id),
        name=payload.name.strip(),
        phone=payload.phone.strip(),
        secondary_phone=payload.secondary_phone.strip() if payload.secondary_phone else None,
        normalized_phone=norm_phone,
        email=str(payload.email).lower() if payload.email else None,
        address=payload.address,
        area=payload.area,
        city=payload.city,
        customer_type=payload.customer_type,
        required_kw=payload.required_kw,
        quotation_sent=payload.quotation_sent,
        site_visit_done=payload.site_visit_done,
        project_status=payload.project_status,
        notes=payload.notes,
        assigned_to=assigned_to,
        created_by=current_user.id,
    )
    db.add(customer)
    db.flush()
    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="customer.create",
        entity_type="customer",
        entity_id=customer.id,
    )
    db.commit()
    db.refresh(customer)
    return _enrich_customers(db, current_user.organization_id, [customer])[0]


@router.post("/{customer_id}/shift-to-progress", response_model=CompletedWorkOut, status_code=status.HTTP_201_CREATED)
def shift_customer_to_progress(
    customer_id: UUID,
    payload: ShiftCustomerToProgressRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .filter(
            Customer.id == customer_id,
            Customer.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")
    if (
        current_user.role == UserRole.EMPLOYEE.value
        and customer.created_by != current_user.id
        and customer.assigned_to != current_user.id
    ):
        raise HTTPException(status_code=403, detail="Access denied.")

    linked_lead = (
        db.query(Lead)
        .filter(
            Lead.organization_id == current_user.organization_id,
            Lead.customer_id == customer.id,
        )
        .first()
    )

    customer.project_status = payload.project_status
    cw = CompletedWork(
        organization_id=current_user.organization_id,
        lead_id=linked_lead.id if linked_lead else None,
        customer_id=customer.id,
        customer_name=customer.name,
        assigned_employee_id=customer.assigned_to or current_user.id,
        work_type=payload.work_type,
        completion_date=date.today() if payload.project_status == "completed" else None,
        completion_status=payload.completion_status,
        verification_status="pending",
        notes=payload.notes or customer.notes,
        created_by=current_user.id,
    )
    db.add(cw)
    db.flush()

    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="customer.shift_to_progress",
        entity_type="completed_work",
        entity_id=cw.id,
        changes={"customer_id": str(customer.id), "project_status": payload.project_status},
    )
    db.commit()
    db.refresh(cw)

    from app.api.v1.routers.completed_work import _enrich_works

    return _enrich_works(db, current_user.organization_id, [cw])[0]


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(
    customer_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .filter(
            Customer.id == customer_id,
            Customer.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")
    if (
        current_user.role == UserRole.EMPLOYEE.value
        and customer.created_by != current_user.id
        and customer.assigned_to != current_user.id
    ):
        raise HTTPException(status_code=403, detail="Access denied.")
    return _enrich_customers(db, current_user.organization_id, [customer])[0]


@router.patch("/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: UUID,
    payload: CustomerUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .filter(
            Customer.id == customer_id,
            Customer.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")
    if (
        current_user.role == UserRole.EMPLOYEE.value
        and customer.created_by != current_user.id
        and customer.assigned_to != current_user.id
    ):
        raise HTTPException(status_code=403, detail="Access denied.")

    data = payload.model_dump(exclude_unset=True)
    if "phone" in data and data["phone"] is not None:
        if not is_valid_phone(data["phone"]):
            raise HTTPException(status_code=400, detail="Invalid phone number.")
        customer.phone = data["phone"].strip()
        customer.normalized_phone = normalize_phone(data["phone"]) or customer.normalized_phone
        del data["phone"]

    for field, value in data.items():
        setattr(customer, field, value)

    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="customer.update",
        entity_type="customer",
        entity_id=customer.id,
    )
    db.commit()
    db.refresh(customer)
    return _enrich_customers(db, current_user.organization_id, [customer])[0]


@router.post("/{customer_id}/shift-to-progress", response_model=CompletedWorkOut, status_code=status.HTTP_201_CREATED)
def shift_customer_to_progress(
    customer_id: UUID,
    payload: ShiftCustomerToProgressRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .filter(
            Customer.id == customer_id,
            Customer.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")
    if (
        current_user.role == UserRole.EMPLOYEE.value
        and customer.created_by != current_user.id
        and customer.assigned_to != current_user.id
    ):
        raise HTTPException(status_code=403, detail="Access denied.")

    linked_lead = (
        db.query(Lead)
        .filter(
            Lead.organization_id == current_user.organization_id,
            Lead.customer_id == customer.id,
        )
        .first()
    )

    customer.project_status = payload.project_status
    cw = CompletedWork(
        organization_id=current_user.organization_id,
        lead_id=linked_lead.id if linked_lead else None,
        customer_id=customer.id,
        customer_name=customer.name,
        assigned_employee_id=customer.assigned_to or current_user.id,
        work_type=payload.work_type,
        completion_date=date.today() if payload.project_status == "completed" else None,
        completion_status=payload.completion_status,
        verification_status="pending",
        notes=payload.notes or customer.notes,
        created_by=current_user.id,
    )
    db.add(cw)
    db.flush()

    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="customer.shift_to_progress",
        entity_type="completed_work",
        entity_id=cw.id,
        changes={"customer_id": str(customer.id), "project_status": payload.project_status},
    )
    db.commit()
    db.refresh(cw)

    from app.api.v1.routers.completed_work import _enrich_works

    return _enrich_works(db, current_user.organization_id, [cw])[0]

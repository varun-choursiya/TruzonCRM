import csv
import io
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.v1.routers.customers import _enrich_customers, next_customer_code
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.customer import Customer
from app.models.follow_up import FollowUp
from app.models.lead import Lead, LeadActivity
from app.models.pipeline import PipelineStage
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse
from app.schemas.follow_up import FollowUpOut
from app.schemas.lead import (
    CustomerOut,
    LeadActivityOut,
    LeadConvertRequest,
    LeadCreate,
    LeadOut,
    LeadUpdate,
    SendToFollowUpRequest,
)
from app.services.audit_service import record_audit_log
from app.utils.normalization import (
    is_valid_phone,
    normalize_phone,
    parse_chance_range,
    parse_kw,
)

router = APIRouter(prefix="/leads", tags=["Leads"])


def _next_lead_number(db: Session, org_id: UUID) -> str:
    count = db.query(Lead).filter(Lead.organization_id == org_id).count()
    return f"TRZ-LD-{count + 1:04d}"


def _can_access_lead(lead: Lead, user: User) -> bool:
    if user.role in (UserRole.OWNER.value, UserRole.ADMIN.value):
        return True
    return lead.created_by == user.id or lead.assigned_to == user.id


def _enrich_leads(db: Session, org_id: UUID, leads: list[Lead]) -> list[LeadOut]:
    user_ids = {
        uid
        for l in leads
        for uid in (l.assigned_to, l.created_by)
        if uid is not None
    }
    stage_ids = {l.pipeline_stage_id for l in leads if l.pipeline_stage_id}

    users_map = {}
    if user_ids:
        users = db.query(User).filter(User.organization_id == org_id, User.id.in_(user_ids)).all()
        users_map = {u.id: u.full_name for u in users}

    stages_map = {}
    if stage_ids:
        stages = (
            db.query(PipelineStage)
            .filter(PipelineStage.organization_id == org_id, PipelineStage.id.in_(stage_ids))
            .all()
        )
        stages_map = {s.id: s.name for s in stages}

    result = []
    for lead in leads:
        out = LeadOut.model_validate(lead)
        out.assigned_employee_name = users_map.get(lead.assigned_to) if lead.assigned_to else None
        out.created_by_name = users_map.get(lead.created_by) if lead.created_by else None
        out.pipeline_stage_name = (
            stages_map.get(lead.pipeline_stage_id) if lead.pipeline_stage_id else None
        )
        result.append(out)
    return result


@router.get("", response_model=PaginatedResponse[LeadOut])
def list_leads(
    search: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    pipeline_stage_id: UUID | None = Query(default=None),
    assigned_to: UUID | None = Query(default=None),
    owner_id: UUID | None = Query(default=None),
    needs_review: bool | None = Query(default=None),
    mine_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Lead).filter(Lead.organization_id == current_user.organization_id)

    if current_user.role == UserRole.EMPLOYEE.value or mine_only:
        query = query.filter(
            or_(Lead.created_by == current_user.id, Lead.assigned_to == current_user.id)
        )
    else:
        if owner_id:
            query = query.filter(or_(Lead.created_by == owner_id, Lead.assigned_to == owner_id))
        if assigned_to:
            query = query.filter(Lead.assigned_to == assigned_to)

    if status_filter:
        query = query.filter(Lead.status == status_filter)
    if pipeline_stage_id:
        query = query.filter(Lead.pipeline_stage_id == pipeline_stage_id)
    if needs_review is not None:
        query = query.filter(Lead.needs_admin_review == needs_review)

    if search:
        pattern = f"%{search.strip()}%"
        norm = normalize_phone(search) or search.strip()
        query = query.filter(
            (Lead.customer_name.ilike(pattern))
            | (Lead.lead_number.ilike(pattern))
            | (Lead.phone.ilike(pattern))
            | (Lead.normalized_phone.ilike(f"%{norm}%"))
            | (Lead.area.ilike(pattern))
            | (Lead.city.ilike(pattern))
            | (Lead.progress_notes.ilike(pattern))
        )

    total = query.count()
    items = (
        query.order_by(Lead.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedResponse(
        items=_enrich_leads(db, current_user.organization_id, items),
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=LeadOut, status_code=status.HTTP_201_CREATED)
def create_lead(
    payload: LeadCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    norm_phone = None
    if payload.phone:
        if not is_valid_phone(payload.phone):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Phone number must contain at least 10 digits.",
            )
        norm_phone = normalize_phone(payload.phone)

    if norm_phone and not payload.allow_duplicate_phone:
        dup_q = db.query(Lead).filter(
            Lead.organization_id == current_user.organization_id,
            Lead.normalized_phone == norm_phone,
        )
        if current_user.role == UserRole.EMPLOYEE.value:
            dup_q = dup_q.filter(
                or_(Lead.created_by == current_user.id, Lead.assigned_to == current_user.id)
            )
        existing = dup_q.first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Duplicate phone detected on lead {existing.lead_number} "
                    f"({existing.customer_name}). Pass allow_duplicate_phone=true to create another inquiry."
                ),
            )

    stage_id = payload.pipeline_stage_id
    if not stage_id:
        default_stage = (
            db.query(PipelineStage)
            .filter(
                PipelineStage.organization_id == current_user.organization_id,
                PipelineStage.is_active.is_(True),
            )
            .order_by(PipelineStage.sort_order.asc())
            .first()
        )
        if default_stage:
            stage_id = default_stage.id

    chance_text, chance_min, chance_max = parse_chance_range(payload.chance_text)

    assigned_to = payload.assigned_to
    if current_user.role == UserRole.EMPLOYEE.value:
        if assigned_to and assigned_to != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only administrators can assign leads to other employees.",
            )
        assigned_to = current_user.id

    lead = Lead(
        organization_id=current_user.organization_id,
        lead_number=_next_lead_number(db, current_user.organization_id),
        customer_name=payload.customer_name.strip(),
        phone=payload.phone.strip() if payload.phone else None,
        secondary_phone=payload.secondary_phone.strip() if payload.secondary_phone else None,
        normalized_phone=norm_phone,
        email=str(payload.email).lower() if payload.email else None,
        address=payload.address,
        area=payload.area,
        city=payload.city,
        customer_type=payload.customer_type,
        required_kw=payload.required_kw,
        lead_source=payload.lead_source,
        assigned_to=assigned_to,
        status=payload.status,
        pipeline_stage_id=stage_id,
        progress_notes=payload.progress_notes,
        chance_text=chance_text,
        chance_min=chance_min,
        chance_max=chance_max,
        notes=payload.notes,
        created_by=current_user.id,
    )
    db.add(lead)
    db.flush()

    db.add(
        LeadActivity(
            organization_id=current_user.organization_id,
            lead_id=lead.id,
            actor_id=current_user.id,
            activity_type="created",
            summary=f"Lead {lead.lead_number} created for {lead.customer_name}",
        )
    )
    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="lead.create",
        entity_type="lead",
        entity_id=lead.id,
    )
    db.commit()
    db.refresh(lead)
    return _enrich_leads(db, current_user.organization_id, [lead])[0]


@router.get("/export/csv")
def export_leads_csv(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Lead).filter(Lead.organization_id == current_user.organization_id)
    if current_user.role == UserRole.EMPLOYEE.value:
        query = query.filter(
            or_(Lead.created_by == current_user.id, Lead.assigned_to == current_user.id)
        )
    leads = query.order_by(Lead.created_at.desc()).all()
    enriched = _enrich_leads(db, current_user.organization_id, leads)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Lead Number",
            "Customer Name",
            "Phone",
            "Secondary Phone",
            "Email",
            "Area",
            "City",
            "Customer Type",
            "Required kW",
            "Lead Source",
            "Created By",
            "Assigned Employee",
            "Status",
            "Pipeline Stage",
            "Chance",
            "Progress Notes",
            "Notes",
            "Converted",
            "Created At",
        ]
    )
    for item in enriched:
        writer.writerow(
            [
                item.lead_number,
                item.customer_name,
                item.phone or "",
                item.secondary_phone or "",
                item.email or "",
                item.area or "",
                item.city or "",
                item.customer_type,
                str(item.required_kw) if item.required_kw is not None else "",
                item.lead_source or "",
                item.created_by_name or "",
                item.assigned_employee_name or "",
                item.status,
                item.pipeline_stage_name or "",
                item.chance_text or "",
                item.progress_notes or "",
                item.notes or "",
                "Yes" if item.is_converted else "No",
                item.created_at.isoformat(),
            ]
        )

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="truzon_leads.csv"'},
    )


@router.post("/import/csv")
async def import_leads_csv(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file.")
    raw = await file.read()
    text = raw.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))

    imported = 0
    duplicates = 0
    errors: list[dict] = []

    default_stage = (
        db.query(PipelineStage)
        .filter(PipelineStage.organization_id == current_user.organization_id)
        .order_by(PipelineStage.sort_order.asc())
        .first()
    )

    is_employee = current_user.role == UserRole.EMPLOYEE.value

    for idx, row in enumerate(reader, start=2):
        name = (row.get("Customer Name") or row.get("Name") or row.get("customer_name") or "").strip()
        phone = (row.get("Phone") or row.get("C.n") or row.get("Number") or row.get("phone") or "").strip()
        if not name:
            errors.append({"row": idx, "error": "Missing customer name"})
            continue

        norm = normalize_phone(phone) if phone else None
        if norm:
            dup_q = db.query(Lead).filter(
                Lead.organization_id == current_user.organization_id,
                Lead.normalized_phone == norm,
            )
            if is_employee:
                dup_q = dup_q.filter(
                    or_(Lead.created_by == current_user.id, Lead.assigned_to == current_user.id)
                )
            if dup_q.first():
                duplicates += 1
                continue

        kw = parse_kw(row.get("Required kW") or row.get("kw") or row.get("kW"))
        chance_text, chance_min, chance_max = parse_chance_range(
            row.get("Chance") or row.get("Chance  %%")
        )

        lead = Lead(
            organization_id=current_user.organization_id,
            lead_number=_next_lead_number(db, current_user.organization_id),
            customer_name=name,
            phone=phone or None,
            normalized_phone=norm,
            area=(row.get("Area") or "").strip() or None,
            city=(row.get("City") or "").strip() or None,
            required_kw=kw,
            lead_source=(row.get("Lead Source") or "CSV Import").strip(),
            assigned_to=current_user.id if is_employee else None,
            pipeline_stage_id=default_stage.id if default_stage else None,
            progress_notes=(row.get("Progress Notes") or row.get("Progress") or "").strip() or None,
            chance_text=chance_text,
            chance_min=chance_min,
            chance_max=chance_max,
            notes=(row.get("Notes") or "").strip() or None,
            needs_admin_review=not is_employee,
            raw_import_data=dict(row),
            created_by=current_user.id,
        )
        db.add(lead)
        imported += 1

    db.commit()
    return {"imported": imported, "duplicates": duplicates, "errors": errors}


@router.get("/{lead_id}")
def get_lead_detail(
    lead_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = (
        db.query(Lead)
        .filter(Lead.id == lead_id, Lead.organization_id == current_user.organization_id)
        .first()
    )
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    if not _can_access_lead(lead, current_user):
        raise HTTPException(status_code=403, detail="Access denied.")

    activities = (
        db.query(LeadActivity)
        .filter(
            LeadActivity.lead_id == lead.id,
            LeadActivity.organization_id == current_user.organization_id,
        )
        .order_by(LeadActivity.created_at.desc())
        .all()
    )
    return {
        "lead": _enrich_leads(db, current_user.organization_id, [lead])[0],
        "activities": [LeadActivityOut.model_validate(a) for a in activities],
    }


@router.patch("/{lead_id}", response_model=LeadOut)
def update_lead(
    lead_id: UUID,
    payload: LeadUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = (
        db.query(Lead)
        .filter(Lead.id == lead_id, Lead.organization_id == current_user.organization_id)
        .first()
    )
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    if not _can_access_lead(lead, current_user):
        raise HTTPException(status_code=403, detail="Access denied.")

    data = payload.model_dump(exclude_unset=True)
    allow_dup = data.pop("allow_duplicate_phone", True)

    if "assigned_to" in data and data["assigned_to"] != lead.assigned_to:
        if current_user.role == UserRole.EMPLOYEE.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only administrators can reassign leads.",
            )

    if "phone" in data:
        new_phone = data.pop("phone")
        if new_phone:
            if not is_valid_phone(new_phone):
                raise HTTPException(status_code=400, detail="Invalid phone number.")
            norm = normalize_phone(new_phone)
            if not allow_dup and norm:
                dup_q = db.query(Lead).filter(
                    Lead.organization_id == current_user.organization_id,
                    Lead.normalized_phone == norm,
                    Lead.id != lead.id,
                )
                if current_user.role == UserRole.EMPLOYEE.value:
                    dup_q = dup_q.filter(
                        or_(Lead.created_by == current_user.id, Lead.assigned_to == current_user.id)
                    )
                if dup_q.first():
                    raise HTTPException(status_code=409, detail="Duplicate phone number.")
            lead.phone = new_phone.strip()
            lead.normalized_phone = norm
        else:
            lead.phone = None
            lead.normalized_phone = None

    if "chance_text" in data:
        ct, cmin, cmax = parse_chance_range(data.pop("chance_text"))
        lead.chance_text = ct
        lead.chance_min = cmin
        lead.chance_max = cmax

    for field, value in data.items():
        setattr(lead, field, value)

    db.add(
        LeadActivity(
            organization_id=current_user.organization_id,
            lead_id=lead.id,
            actor_id=current_user.id,
            activity_type="updated",
            summary="Lead details updated",
            details={"fields": list(payload.model_dump(exclude_unset=True).keys())},
        )
    )
    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="lead.update",
        entity_type="lead",
        entity_id=lead.id,
    )
    db.commit()
    db.refresh(lead)
    return _enrich_leads(db, current_user.organization_id, [lead])[0]


@router.post("/{lead_id}/convert", response_model=CustomerOut)
def convert_lead_to_customer(
    lead_id: UUID,
    payload: LeadConvertRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = (
        db.query(Lead)
        .filter(Lead.id == lead_id, Lead.organization_id == current_user.organization_id)
        .first()
    )
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    if not _can_access_lead(lead, current_user):
        raise HTTPException(status_code=403, detail="Access denied.")

    if lead.is_converted and lead.customer_id:
        existing_cust = (
            db.query(Customer)
            .filter(
                Customer.id == lead.customer_id,
                Customer.organization_id == current_user.organization_id,
            )
            .first()
        )
        if existing_cust:
            return _enrich_customers(db, current_user.organization_id, [existing_cust])[0]

    customer = None
    if payload.link_existing_customer_id:
        customer = (
            db.query(Customer)
            .filter(
                Customer.id == payload.link_existing_customer_id,
                Customer.organization_id == current_user.organization_id,
            )
            .first()
        )
        if not customer:
            raise HTTPException(status_code=404, detail="Target customer not found.")
    elif lead.normalized_phone:
        cust_q = db.query(Customer).filter(
            Customer.organization_id == current_user.organization_id,
            Customer.normalized_phone == lead.normalized_phone,
        )
        if current_user.role == UserRole.EMPLOYEE.value:
            cust_q = cust_q.filter(
                or_(Customer.created_by == current_user.id, Customer.assigned_to == current_user.id)
            )
        customer = cust_q.first()

    if not customer:
        if not lead.phone or not lead.normalized_phone:
            raise HTTPException(
                status_code=400,
                detail="Lead must have a valid phone number before converting to a customer.",
            )
        customer = Customer(
            organization_id=current_user.organization_id,
            customer_code=next_customer_code(db, current_user.organization_id),
            name=lead.customer_name,
            phone=lead.phone,
            secondary_phone=lead.secondary_phone,
            normalized_phone=lead.normalized_phone,
            email=lead.email,
            address=lead.address,
            area=lead.area,
            city=lead.city,
            customer_type=lead.customer_type,
            required_kw=lead.required_kw,
            quotation_sent=payload.quotation_sent,
            site_visit_done=payload.site_visit_done,
            project_status="quotation_visit",
            notes=payload.notes or lead.notes,
            assigned_to=lead.assigned_to or current_user.id,
            created_by=current_user.id,
        )
        db.add(customer)
        db.flush()

    lead.customer_id = customer.id
    lead.is_converted = True
    lead.converted_at = datetime.now(timezone.utc)
    lead.status = "converted"

    db.add(
        LeadActivity(
            organization_id=current_user.organization_id,
            lead_id=lead.id,
            actor_id=current_user.id,
            activity_type="converted",
            summary=f"Converted to customer {customer.customer_code}",
            details={"customer_id": str(customer.id)},
        )
    )
    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="lead.convert",
        entity_type="lead",
        entity_id=lead.id,
        changes={"customer_id": str(customer.id)},
    )
    db.commit()
    db.refresh(customer)
    return _enrich_customers(db, current_user.organization_id, [customer])[0]


@router.post("/{lead_id}/send-to-followup", response_model=FollowUpOut, status_code=status.HTTP_201_CREATED)
def send_lead_to_followup(
    lead_id: UUID,
    payload: SendToFollowUpRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = (
        db.query(Lead)
        .filter(Lead.id == lead_id, Lead.organization_id == current_user.organization_id)
        .first()
    )
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    if not _can_access_lead(lead, current_user):
        raise HTTPException(status_code=403, detail="Access denied.")

    assigned_to = payload.assigned_to or lead.assigned_to or current_user.id
    if current_user.role == UserRole.EMPLOYEE.value:
        assigned_to = current_user.id

    fu = FollowUp(
        organization_id=current_user.organization_id,
        lead_id=lead.id,
        customer_id=lead.customer_id,
        customer_name=lead.customer_name,
        contact_number=lead.phone,
        required_kw=lead.required_kw,
        assigned_to=assigned_to,
        notes=payload.notes.strip(),
        next_followup_at=payload.next_followup_at,
        status="pending",
        created_by=current_user.id,
    )
    db.add(fu)
    lead.status = "in_followup"
    lead.progress_notes = payload.notes.strip()
    db.flush()

    db.add(
        LeadActivity(
            organization_id=current_user.organization_id,
            lead_id=lead.id,
            actor_id=current_user.id,
            activity_type="sent_to_followup",
            summary="Contacted and sent to Follow-ups for call/meeting scheduling",
            details={"follow_up_id": str(fu.id)},
        )
    )
    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="lead.send_to_followup",
        entity_type="lead",
        entity_id=lead.id,
        changes={"follow_up_id": str(fu.id)},
    )
    db.commit()
    db.refresh(fu)

    from app.api.v1.routers.follow_ups import _enrich_follow_ups

    return _enrich_follow_ups(db, current_user.organization_id, [fu])[0]

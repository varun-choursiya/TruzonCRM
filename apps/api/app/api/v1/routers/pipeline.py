import re
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.v1.routers.leads import _enrich_leads
from app.core.security import get_current_user, require_roles
from app.db.session import get_db
from app.models.lead import Lead, LeadActivity
from app.models.pipeline import PipelineStage
from app.models.user import User, UserRole
from app.schemas.lead import LeadOut
from app.schemas.pipeline import (
    LeadStageMoveRequest,
    PipelineStageCreate,
    PipelineStageOut,
    PipelineStageUpdate,
)
from app.services.audit_service import record_audit_log
from app.utils.normalization import parse_chance_range

router = APIRouter(prefix="/pipeline", tags=["Sales Pipeline"])


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or "stage"


@router.get("/stages", response_model=list[PipelineStageOut])
def list_stages(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(PipelineStage)
        .filter(PipelineStage.organization_id == current_user.organization_id)
        .order_by(PipelineStage.sort_order.asc())
        .all()
    )


@router.post("/stages", response_model=PipelineStageOut, status_code=status.HTTP_201_CREATED)
def create_stage(
    payload: PipelineStageCreate,
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    slug = _slugify(payload.slug or payload.name)
    exists = (
        db.query(PipelineStage)
        .filter(
            PipelineStage.organization_id == current_user.organization_id,
            PipelineStage.slug == slug,
        )
        .first()
    )
    if exists:
        raise HTTPException(status_code=409, detail="Pipeline stage slug already exists.")

    stage = PipelineStage(
        organization_id=current_user.organization_id,
        name=payload.name.strip(),
        slug=slug,
        sort_order=payload.sort_order,
        default_probability=payload.default_probability,
        color=payload.color,
        is_terminal=payload.is_terminal,
        is_won=payload.is_won,
        is_active=True,
    )
    db.add(stage)
    db.commit()
    db.refresh(stage)
    return stage


@router.patch("/stages/{stage_id}", response_model=PipelineStageOut)
def update_stage(
    stage_id: UUID,
    payload: PipelineStageUpdate,
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    stage = (
        db.query(PipelineStage)
        .filter(
            PipelineStage.id == stage_id,
            PipelineStage.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not stage:
        raise HTTPException(status_code=404, detail="Pipeline stage not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(stage, field, value)
    db.commit()
    db.refresh(stage)
    return stage


@router.get("/board")
def get_pipeline_board(
    owner_id: UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stages = (
        db.query(PipelineStage)
        .filter(
            PipelineStage.organization_id == current_user.organization_id,
            PipelineStage.is_active.is_(True),
        )
        .order_by(PipelineStage.sort_order.asc())
        .all()
    )
    lead_q = db.query(Lead).filter(Lead.organization_id == current_user.organization_id)
    if current_user.role == UserRole.EMPLOYEE.value:
        lead_q = lead_q.filter(
            or_(Lead.created_by == current_user.id, Lead.assigned_to == current_user.id)
        )
    elif owner_id:
        lead_q = lead_q.filter(
            or_(Lead.created_by == owner_id, Lead.assigned_to == owner_id)
        )

    leads = lead_q.order_by(Lead.updated_at.desc()).all()
    enriched_leads = _enrich_leads(db, current_user.organization_id, leads)
    by_stage: dict[str, list[LeadOut]] = {str(s.id): [] for s in stages}
    unassigned: list[LeadOut] = []
    for item in enriched_leads:
        key = str(item.pipeline_stage_id) if item.pipeline_stage_id else ""
        if key in by_stage:
            by_stage[key].append(item)
        else:
            unassigned.append(item)

    columns = [
        {
            "stage": PipelineStageOut.model_validate(s),
            "leads": by_stage[str(s.id)],
            "total_kw": sum((float(l.required_kw or 0) for l in by_stage[str(s.id)]), 0.0),
        }
        for s in stages
    ]
    return {"columns": columns, "unassigned": unassigned}


@router.post("/leads/{lead_id}/move", response_model=LeadOut)
def move_lead_stage(
    lead_id: UUID,
    payload: LeadStageMoveRequest,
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
    if (
        current_user.role == UserRole.EMPLOYEE.value
        and lead.created_by != current_user.id
        and lead.assigned_to != current_user.id
    ):
        raise HTTPException(status_code=403, detail="Access denied.")

    stage = (
        db.query(PipelineStage)
        .filter(
            PipelineStage.id == payload.pipeline_stage_id,
            PipelineStage.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not stage:
        raise HTTPException(status_code=404, detail="Target pipeline stage not found.")

    lead.pipeline_stage_id = stage.id
    if stage.slug == "lost":
        lead.status = "lost"
    elif stage.is_won:
        lead.status = "qualified"

    if payload.progress_notes is not None:
        lead.progress_notes = payload.progress_notes
    if payload.chance_text is not None:
        ct, cmin, cmax = parse_chance_range(payload.chance_text)
        lead.chance_text = ct
        lead.chance_min = cmin
        lead.chance_max = cmax

    db.add(
        LeadActivity(
            organization_id=current_user.organization_id,
            lead_id=lead.id,
            actor_id=current_user.id,
            activity_type="stage_changed",
            summary=f"Moved to pipeline stage '{stage.name}'",
            details={
                "stage_id": str(stage.id),
                "chance_text": lead.chance_text,
                "progress_notes": lead.progress_notes,
            },
        )
    )
    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="lead.stage_move",
        entity_type="lead",
        entity_id=lead.id,
        changes={"stage": stage.name},
    )
    db.commit()
    db.refresh(lead)
    return _enrich_leads(db, current_user.organization_id, [lead])[0]

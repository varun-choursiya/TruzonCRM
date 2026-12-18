from datetime import datetime
from decimal import Decimal
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field


class CustomerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    phone: str = Field(min_length=7, max_length=32)
    secondary_phone: str | None = Field(default=None, max_length=32)
    email: EmailStr | None = None
    address: str | None = None
    area: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    customer_type: str = Field(default="residential", max_length=64)
    required_kw: Decimal | None = Field(default=None, ge=0)
    quotation_sent: bool = False
    site_visit_done: bool = False
    project_status: str = Field(default="quotation_visit", max_length=64)
    notes: str | None = None
    assigned_to: UUID | None = None


class CustomerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    phone: str | None = Field(default=None, min_length=7, max_length=32)
    secondary_phone: str | None = Field(default=None, max_length=32)
    email: EmailStr | None = None
    address: str | None = None
    area: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    customer_type: str | None = Field(default=None, max_length=64)
    required_kw: Decimal | None = Field(default=None, ge=0)
    quotation_sent: bool | None = None
    site_visit_done: bool | None = None
    project_status: str | None = Field(default=None, max_length=64)
    notes: str | None = None
    assigned_to: UUID | None = None


class CustomerOut(BaseModel):
    id: UUID
    organization_id: UUID
    customer_code: str
    name: str
    phone: str
    secondary_phone: str | None = None
    normalized_phone: str
    email: str | None = None
    address: str | None = None
    area: str | None = None
    city: str | None = None
    customer_type: str
    required_kw: Decimal | None = None
    quotation_sent: bool = False
    site_visit_done: bool = False
    project_status: str = "quotation_visit"
    notes: str | None = None
    assigned_to: UUID | None = None
    assigned_employee_name: str | None = None
    created_by: UUID | None = None
    created_by_name: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class LeadCreate(BaseModel):
    customer_name: str = Field(min_length=1, max_length=200)
    phone: str | None = Field(default=None, max_length=32)
    secondary_phone: str | None = Field(default=None, max_length=32)
    email: EmailStr | None = None
    address: str | None = None
    area: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    customer_type: str = Field(default="residential", max_length=64)
    required_kw: Decimal | None = Field(default=None, ge=0)
    lead_source: str | None = Field(default=None, max_length=120)
    assigned_to: UUID | None = None
    status: str = Field(default="new", max_length=64)
    pipeline_stage_id: UUID | None = None
    progress_notes: str | None = None
    chance_text: str | None = Field(default=None, max_length=64)
    notes: str | None = None
    allow_duplicate_phone: bool = False


class LeadUpdate(BaseModel):
    customer_name: str | None = Field(default=None, min_length=1, max_length=200)
    phone: str | None = Field(default=None, max_length=32)
    secondary_phone: str | None = Field(default=None, max_length=32)
    email: EmailStr | None = None
    address: str | None = None
    area: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    customer_type: str | None = Field(default=None, max_length=64)
    required_kw: Decimal | None = Field(default=None, ge=0)
    lead_source: str | None = Field(default=None, max_length=120)
    assigned_to: UUID | None = None
    status: str | None = Field(default=None, max_length=64)
    pipeline_stage_id: UUID | None = None
    progress_notes: str | None = None
    chance_text: str | None = Field(default=None, max_length=64)
    notes: str | None = None
    needs_admin_review: bool | None = None
    allow_duplicate_phone: bool = True


class LeadOut(BaseModel):
    id: UUID
    organization_id: UUID
    lead_number: str
    customer_id: UUID | None = None
    customer_name: str
    phone: str | None = None
    secondary_phone: str | None = None
    normalized_phone: str | None = None
    email: str | None = None
    address: str | None = None
    area: str | None = None
    city: str | None = None
    customer_type: str
    required_kw: Decimal | None = None
    lead_source: str | None = None
    assigned_to: UUID | None = None
    assigned_employee_name: str | None = None
    status: str
    pipeline_stage_id: UUID | None = None
    pipeline_stage_name: str | None = None
    progress_notes: str | None = None
    chance_text: str | None = None
    chance_min: int | None = None
    chance_max: int | None = None
    is_converted: bool
    converted_at: datetime | None = None
    notes: str | None = None
    needs_admin_review: bool
    created_by: UUID | None = None
    created_by_name: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class LeadActivityOut(BaseModel):
    id: UUID
    lead_id: UUID
    actor_id: UUID | None = None
    activity_type: str
    summary: str
    details: dict | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class LeadConvertRequest(BaseModel):
    notes: str | None = None
    quotation_sent: bool = False
    site_visit_done: bool = False
    link_existing_customer_id: UUID | None = None


class SendToFollowUpRequest(BaseModel):
    notes: str = Field(min_length=1)
    next_followup_at: datetime | None = None
    assigned_to: UUID | None = None


class ShiftCustomerToProgressRequest(BaseModel):
    work_type: str = Field(default="installation", max_length=64)
    project_status: str = Field(default="completed", pattern="^(installation_in_progress|completed)$")
    completion_status: str = Field(default="Done", max_length=64)
    notes: str | None = None

from datetime import datetime
from decimal import Decimal
from uuid import UUID
from pydantic import BaseModel, Field


class FollowUpCreate(BaseModel):
    lead_id: UUID | None = None
    customer_id: UUID | None = None
    customer_name: str = Field(min_length=1, max_length=200)
    contact_number: str | None = Field(default=None, max_length=32)
    required_kw: Decimal | None = Field(default=None, ge=0)
    assigned_to: UUID | None = None
    notes: str = Field(min_length=1)
    next_followup_at: datetime | None = None
    status: str = Field(default="pending", pattern="^(pending|completed|overdue|cancelled)$")


class FollowUpUpdate(BaseModel):
    customer_name: str | None = Field(default=None, min_length=1, max_length=200)
    contact_number: str | None = Field(default=None, max_length=32)
    required_kw: Decimal | None = Field(default=None, ge=0)
    assigned_to: UUID | None = None
    notes: str | None = None
    next_followup_at: datetime | None = None
    status: str | None = Field(default=None, pattern="^(pending|completed|overdue|cancelled)$")
    outcome: str | None = None


class FollowUpOut(BaseModel):
    id: UUID
    organization_id: UUID
    lead_id: UUID | None = None
    customer_id: UUID | None = None
    customer_name: str
    contact_number: str | None = None
    required_kw: Decimal | None = None
    assigned_to: UUID | None = None
    assigned_employee_name: str | None = None
    notes: str
    next_followup_at: datetime | None = None
    status: str
    computed_status: str
    outcome: str | None = None
    completed_at: datetime | None = None
    reminder_sent: bool
    needs_admin_review: bool
    created_by: UUID | None = None
    created_by_name: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MoveToCustomerRequest(BaseModel):
    phone: str | None = Field(default=None, max_length=32)
    required_kw: Decimal | None = Field(default=None, ge=0)
    quotation_sent: bool = False
    site_visit_done: bool = False
    area: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    notes: str | None = None

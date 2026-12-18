from datetime import date, datetime
from uuid import UUID
from pydantic import BaseModel, Field


class CompletedWorkCreate(BaseModel):
    lead_id: UUID | None = None
    customer_id: UUID | None = None
    customer_name: str = Field(min_length=1, max_length=200)
    assigned_employee_id: UUID | None = None
    team_members: str | None = Field(default=None, max_length=255)
    work_type: str = Field(default="unspecified", max_length=64)
    completion_date: date | None = None
    completion_status: str = Field(default="Done", max_length=64)
    notes: str | None = None


class CompletedWorkUpdate(BaseModel):
    lead_id: UUID | None = None
    customer_id: UUID | None = None
    customer_name: str | None = Field(default=None, min_length=1, max_length=200)
    assigned_employee_id: UUID | None = None
    team_members: str | None = Field(default=None, max_length=255)
    work_type: str | None = Field(default=None, max_length=64)
    completion_date: date | None = None
    completion_status: str | None = Field(default=None, max_length=64)
    notes: str | None = None
    needs_admin_review: bool | None = None


class CompletedWorkVerifyRequest(BaseModel):
    verification_status: str = Field(pattern="^(verified|rejected)$")
    work_type: str | None = Field(default=None, max_length=64)
    notes: str | None = None


class CompletedWorkOut(BaseModel):
    id: UUID
    organization_id: UUID
    lead_id: UUID | None = None
    customer_id: UUID | None = None
    customer_name: str
    assigned_employee_id: UUID | None = None
    assigned_employee_name: str | None = None
    team_members: str | None = None
    work_type: str
    completion_date: date | None = None
    completion_status: str
    verification_status: str
    verified_by: UUID | None = None
    verified_at: datetime | None = None
    notes: str | None = None
    needs_admin_review: bool
    created_by: UUID | None = None
    created_by_name: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}

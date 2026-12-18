from datetime import date, datetime
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field


class EmployeeOut(BaseModel):
    id: UUID
    organization_id: UUID
    email: EmailStr
    full_name: str
    phone: str
    role: str
    approval_status: str
    is_active: bool
    employee_code: str | None = None
    department: str | None = None
    designation: str | None = None
    joining_date: date | None = None
    approved_by: UUID | None = None
    approved_at: datetime | None = None
    rejection_reason: str | None = None
    last_login_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class EmployeeApprovalRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    role: str | None = Field(default=None, pattern="^(admin|employee)$")
    employee_code: str | None = Field(default=None, max_length=64)
    department: str | None = Field(default=None, max_length=120)
    designation: str | None = Field(default=None, max_length=120)
    joining_date: date | None = None
    rejection_reason: str | None = None


class EmployeeUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    phone: str | None = Field(default=None, min_length=7, max_length=32)
    role: str | None = Field(default=None, pattern="^(owner|admin|employee)$")
    is_active: bool | None = None
    employee_code: str | None = Field(default=None, max_length=64)
    department: str | None = Field(default=None, max_length=120)
    designation: str | None = Field(default=None, max_length=120)
    joining_date: date | None = None

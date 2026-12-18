from datetime import date, datetime
from decimal import Decimal
from uuid import UUID
from pydantic import BaseModel, Field, model_validator


class TravelLogCreate(BaseModel):
    travel_date: date
    morning_odometer: int = Field(ge=0)
    evening_odometer: int = Field(ge=0)
    notes: str | None = None
    employee_id: UUID | None = None

    @model_validator(mode="after")
    def validate_odometer(self):
        if self.evening_odometer < self.morning_odometer:
            raise ValueError("Evening odometer reading cannot be lower than morning reading.")
        return self


class TravelLogAssignRequest(BaseModel):
    employee_id: UUID


class TravelLogApprovalRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    rejection_reason: str | None = None


class TravelLogOut(BaseModel):
    id: UUID
    organization_id: UUID
    employee_id: UUID | None = None
    employee_name: str | None = None
    travel_date: date
    morning_odometer: int
    evening_odometer: int
    calculated_distance_km: int
    reported_distance_km: int | None = None
    is_zero_reading: bool
    has_distance_discrepancy: bool
    notes: str | None = None
    approval_status: str
    approved_by: UUID | None = None
    approved_at: datetime | None = None
    rejection_reason: str | None = None
    needs_admin_review: bool
    created_by: UUID | None = None
    created_by_name: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class PetrolRateConfigCreate(BaseModel):
    rate_per_km: Decimal = Field(gt=0)
    effective_from: date
    policy_notes: str | None = None
    requires_travel_approval: bool = True


class PetrolRateConfigOut(BaseModel):
    id: UUID
    organization_id: UUID
    rate_per_km: Decimal
    effective_from: date
    policy_notes: str | None = None
    requires_travel_approval: bool
    created_by: UUID | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class PetrolReimbursementCreate(BaseModel):
    travel_log_id: UUID | None = None
    claim_date: date
    approved_distance_km: Decimal = Field(gt=0)
    employee_id: UUID | None = None
    notes: str | None = None


class PetrolApprovalRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    notes: str | None = None


class PetrolPaymentRequest(BaseModel):
    payment_reference: str | None = Field(default=None, max_length=120)
    notes: str | None = None


class PetrolReimbursementOut(BaseModel):
    id: UUID
    organization_id: UUID
    employee_id: UUID
    employee_name: str | None = None
    travel_log_id: UUID | None = None
    claim_date: date
    approved_distance_km: Decimal
    rate_per_km_snapshot: Decimal
    amount: Decimal
    approval_status: str
    payment_status: str
    approved_by: UUID | None = None
    approved_at: datetime | None = None
    paid_by: UUID | None = None
    paid_at: datetime | None = None
    payment_reference: str | None = None
    notes: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}

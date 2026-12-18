from datetime import date, datetime
from decimal import Decimal
from uuid import UUID
from pydantic import BaseModel, Field


class AttendanceOut(BaseModel):
    id: UUID
    organization_id: UUID
    employee_id: UUID
    employee_name: str | None = None
    attendance_date: date
    check_in_at: datetime
    selfie_url: str
    latitude: Decimal
    longitude: Decimal
    gps_accuracy_meters: Decimal
    status: str
    verification_status: str
    suspicious_flags: list[str] | None = None
    notes: str | None = None
    verified_by: UUID | None = None
    verified_at: datetime | None = None
    correction_reason: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AttendanceVerifyRequest(BaseModel):
    verification_status: str = Field(pattern="^(verified|flagged|rejected)$")
    status: str | None = Field(default=None, pattern="^(present|late|half_day|absent)$")
    notes: str | None = None


class AttendanceCorrectionRequest(BaseModel):
    status: str = Field(pattern="^(present|late|half_day|absent)$")
    verification_status: str = Field(default="verified", pattern="^(pending|verified|flagged|rejected)$")
    correction_reason: str = Field(min_length=3)
    notes: str | None = None

from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.core.storage import get_storage_backend, validate_selfie_upload
from app.db.session import get_db
from app.models.attendance import AttendanceRecord
from app.models.user import User, UserRole
from app.schemas.attendance import AttendanceCorrectionRequest, AttendanceOut, AttendanceVerifyRequest
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/attendance", tags=["Attendance"])


def _evaluate_suspicious_flags(
    latitude: float, longitude: float, gps_accuracy_meters: float
) -> list[str]:
    flags: list[str] = []
    if not (-90.0 <= latitude <= 90.0) or not (-180.0 <= longitude <= 180.0):
        flags.append("invalid_coordinates")
    if abs(latitude) < 0.0001 and abs(longitude) < 0.0001:
        flags.append("null_island_coordinates")
    if gps_accuracy_meters > 150:
        flags.append("low_gps_accuracy_over_150m")
    if gps_accuracy_meters <= 0:
        flags.append("suspicious_zero_or_negative_accuracy")
    return flags


def _to_out(record: AttendanceRecord, employee_name: str | None) -> AttendanceOut:
    return AttendanceOut(
        id=record.id,
        organization_id=record.organization_id,
        employee_id=record.employee_id,
        employee_name=employee_name,
        attendance_date=record.attendance_date,
        check_in_at=record.check_in_at,
        selfie_url=f"/api/v1/attendance/{record.id}/selfie",
        latitude=record.latitude,
        longitude=record.longitude,
        gps_accuracy_meters=record.gps_accuracy_meters,
        status=record.status,
        verification_status=record.verification_status,
        suspicious_flags=record.suspicious_flags,
        notes=record.notes,
        verified_by=record.verified_by,
        verified_at=record.verified_at,
        correction_reason=record.correction_reason,
        created_at=record.created_at,
    )


@router.post("/check-in", response_model=AttendanceOut, status_code=status.HTTP_201_CREATED)
async def check_in(
    selfie: UploadFile = File(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    gps_accuracy_meters: float = Form(...),
    notes: str | None = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not (-90.0 <= latitude <= 90.0) or not (-180.0 <= longitude <= 180.0):
        raise HTTPException(status_code=400, detail="Latitude or longitude out of valid bounds.")
    if gps_accuracy_meters < 0 or gps_accuracy_meters > 50000:
        raise HTTPException(status_code=400, detail="GPS accuracy meters must be between 0 and 50000.")

    now = datetime.now(timezone.utc)
    today = now.date()

    existing = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.organization_id == current_user.organization_id,
            AttendanceRecord.employee_id == current_user.id,
            AttendanceRecord.attendance_date == today,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Attendance already checked in for today. Contact an administrator for corrections.",
        )

    raw_bytes = await selfie.read()
    ext = validate_selfie_upload(selfie.content_type, raw_bytes)
    storage = get_storage_backend()
    storage_key = storage.save_bytes("selfies", f"checkin{ext}", raw_bytes)

    flags = _evaluate_suspicious_flags(latitude, longitude, gps_accuracy_meters)
    verification_status = "flagged" if flags else "pending"

    record = AttendanceRecord(
        organization_id=current_user.organization_id,
        employee_id=current_user.id,
        attendance_date=today,
        check_in_at=now,
        selfie_storage_key=storage_key,
        selfie_mime_type=selfie.content_type or "image/jpeg",
        latitude=Decimal(f"{latitude:.7f}"),
        longitude=Decimal(f"{longitude:.7f}"),
        gps_accuracy_meters=Decimal(f"{gps_accuracy_meters:.2f}"),
        status="present",
        verification_status=verification_status,
        suspicious_flags=flags or None,
        notes=notes.strip() if notes else None,
    )
    db.add(record)
    db.flush()
    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="attendance.check_in",
        entity_type="attendance_record",
        entity_id=record.id,
        changes={"date": today.isoformat(), "flags": flags},
    )
    db.commit()
    db.refresh(record)
    return _to_out(record, current_user.full_name)


@router.get("", response_model=list[AttendanceOut])
def list_attendance(
    employee_id: UUID | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(AttendanceRecord).filter(
        AttendanceRecord.organization_id == current_user.organization_id
    )
    if current_user.role == UserRole.EMPLOYEE.value:
        query = query.filter(AttendanceRecord.employee_id == current_user.id)
    elif employee_id:
        query = query.filter(AttendanceRecord.employee_id == employee_id)

    if start_date:
        query = query.filter(AttendanceRecord.attendance_date >= start_date)
    if end_date:
        query = query.filter(AttendanceRecord.attendance_date <= end_date)
    if verification_status:
        query = query.filter(AttendanceRecord.verification_status == verification_status)

    records = query.order_by(AttendanceRecord.attendance_date.desc(), AttendanceRecord.check_in_at.desc()).all()
    emp_ids = {r.employee_id for r in records}
    users_map = {}
    if emp_ids:
        users = (
            db.query(User)
            .filter(User.organization_id == current_user.organization_id, User.id.in_(emp_ids))
            .all()
        )
        users_map = {u.id: u.full_name for u in users}

    return [_to_out(r, users_map.get(r.employee_id)) for r in records]


@router.get("/{record_id}/selfie")
def get_attendance_selfie(
    record_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.id == record_id,
            AttendanceRecord.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Attendance record not found.")
    if (
        current_user.role == UserRole.EMPLOYEE.value
        and record.employee_id != current_user.id
    ):
        raise HTTPException(status_code=403, detail="Not permitted to view this selfie.")

    storage = get_storage_backend()
    data = storage.read_bytes(record.selfie_storage_key)
    return Response(content=data, media_type=record.selfie_mime_type)


@router.post("/{record_id}/verify", response_model=AttendanceOut)
def verify_attendance(
    record_id: UUID,
    payload: AttendanceVerifyRequest,
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    record = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.id == record_id,
            AttendanceRecord.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Attendance record not found.")

    record.verification_status = payload.verification_status
    if payload.status:
        record.status = payload.status
    if payload.notes is not None:
        record.notes = payload.notes
    record.verified_by = current_user.id
    record.verified_at = datetime.now(timezone.utc)

    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="attendance.verify",
        entity_type="attendance_record",
        entity_id=record.id,
        changes={"verification_status": record.verification_status, "status": record.status},
    )
    db.commit()
    db.refresh(record)
    emp = db.query(User).filter(User.id == record.employee_id).first()
    return _to_out(record, emp.full_name if emp else None)


@router.post("/{record_id}/correct", response_model=AttendanceOut)
def correct_attendance(
    record_id: UUID,
    payload: AttendanceCorrectionRequest,
    current_user: User = Depends(require_roles(UserRole.OWNER.value, UserRole.ADMIN.value)),
    db: Session = Depends(get_db),
):
    record = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.id == record_id,
            AttendanceRecord.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Attendance record not found.")

    record.status = payload.status
    record.verification_status = payload.verification_status
    record.correction_reason = payload.correction_reason.strip()
    if payload.notes is not None:
        record.notes = payload.notes
    record.verified_by = current_user.id
    record.verified_at = datetime.now(timezone.utc)

    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="attendance.correct",
        entity_type="attendance_record",
        entity_id=record.id,
        changes={"status": record.status, "reason": record.correction_reason},
    )
    db.commit()
    db.refresh(record)
    emp = db.query(User).filter(User.id == record.employee_id).first()
    return _to_out(record, emp.full_name if emp else None)

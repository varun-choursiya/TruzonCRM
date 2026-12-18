import csv
import hashlib
import io
import json
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.core.storage import get_storage_backend, validate_excel_upload
from app.db.session import get_db
from app.models.excel_import import ImportBatch, ImportRowLog
from app.models.user import User, UserRole
from app.schemas.excel_import import (
    ImportBatchOut,
    ImportConfirmRequest,
    ImportRowLogOut,
    ImportUploadResponse,
    ImportValidateRequest,
    ImportValidationResponse,
    SheetPreviewResponse,
    WorksheetSummary,
)
from app.services.excel_import_service import (
    CRM_FIELDS_BY_MODULE,
    _extract_sheet_rows,
    execute_sheet_import,
    inspect_workbook,
    suggest_column_mapping,
    suggest_module_for_sheet,
    validate_sheet_import,
)

router = APIRouter(prefix="/imports", tags=["Excel Imports"])


def _get_accessible_batch(db: Session, batch_id: UUID, user: User) -> ImportBatch:
    batch = (
        db.query(ImportBatch)
        .filter(
            ImportBatch.id == batch_id,
            ImportBatch.organization_id == user.organization_id,
        )
        .first()
    )
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found.")
    if user.role == UserRole.EMPLOYEE.value and batch.uploaded_by != user.id:
        raise HTTPException(status_code=403, detail="Access denied for this import batch.")
    return batch


@router.get("/batches", response_model=list[ImportBatchOut])
def list_import_batches(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(ImportBatch).filter(
        ImportBatch.organization_id == current_user.organization_id
    )
    if current_user.role == UserRole.EMPLOYEE.value:
        query = query.filter(ImportBatch.uploaded_by == current_user.id)

    batches = query.order_by(ImportBatch.created_at.desc()).all()
    user_ids = {b.uploaded_by for b in batches if b.uploaded_by}
    users_map = {}
    if user_ids:
        users = (
            db.query(User)
            .filter(User.organization_id == current_user.organization_id, User.id.in_(user_ids))
            .all()
        )
        users_map = {u.id: u.full_name for u in users}

    result = []
    for b in batches:
        out = ImportBatchOut.model_validate(b)
        out.uploaded_by_name = users_map.get(b.uploaded_by) if b.uploaded_by else None
        result.append(out)
    return result


@router.post("/upload", response_model=ImportUploadResponse)
async def upload_workbook(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    raw_bytes = await file.read()
    validate_excel_upload(file.filename, raw_bytes)

    file_hash = hashlib.sha256(raw_bytes).hexdigest()
    storage = get_storage_backend()
    storage_key = storage.save_bytes("imports", file.filename or "workbook.xlsx", raw_bytes)

    try:
        worksheets = inspect_workbook(raw_bytes)
    except Exception as exc:
        storage.delete(storage_key)
        raise HTTPException(status_code=400, detail=f"Failed to parse Excel workbook: {exc}") from exc

    batch = ImportBatch(
        organization_id=current_user.organization_id,
        uploaded_by=current_user.id,
        filename=file.filename or "workbook.xlsx",
        file_hash=file_hash,
        file_storage_key=storage_key,
        status="uploaded",
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)

    return ImportUploadResponse(
        batch_id=batch.id,
        filename=batch.filename,
        worksheets=[WorksheetSummary(**w) for w in worksheets],
    )


@router.get("/{batch_id}/preview", response_model=SheetPreviewResponse)
def preview_worksheet(
    batch_id: UUID,
    worksheet_name: str,
    target_module: str | None = None,
    header_row_index: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    batch = _get_accessible_batch(db, batch_id, current_user)
    raw_bytes = get_storage_backend().read_bytes(batch.file_storage_key)
    try:
        used_header_row, headers, rows = _extract_sheet_rows(
            raw_bytes, worksheet_name, header_row_index
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    module = target_module or suggest_module_for_sheet(worksheet_name, headers)
    if module not in CRM_FIELDS_BY_MODULE:
        raise HTTPException(status_code=400, detail=f"Unsupported target module '{module}'.")

    mapping = suggest_column_mapping(headers, module)
    sample = [
        {"__row": rnum, **{k: v for k, v in rdata.items() if not k.startswith("__merged_")}}
        for rnum, rdata in rows[:20]
    ]

    return SheetPreviewResponse(
        batch_id=batch.id,
        worksheet_name=worksheet_name,
        header_row_index=used_header_row,
        headers=headers,
        suggested_module=module,
        suggested_mapping=mapping,
        available_crm_fields=CRM_FIELDS_BY_MODULE[module],
        sample_rows=sample,
        total_data_rows=len(rows),
    )


@router.post("/{batch_id}/validate", response_model=ImportValidationResponse)
def validate_import(
    batch_id: UUID,
    payload: ImportValidateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    batch = _get_accessible_batch(db, batch_id, current_user)
    if payload.target_module not in CRM_FIELDS_BY_MODULE:
        raise HTTPException(status_code=400, detail="Unsupported target module.")

    raw_bytes = get_storage_backend().read_bytes(batch.file_storage_key)
    result = validate_sheet_import(
        db,
        org_id=current_user.organization_id,
        actor_id=current_user.id,
        actor_is_employee=(current_user.role == UserRole.EMPLOYEE.value),
        raw_bytes=raw_bytes,
        worksheet_name=payload.worksheet_name,
        target_module=payload.target_module,
        header_row_index=payload.header_row_index,
        column_mapping=payload.column_mapping,
    )

    batch.worksheet_name = payload.worksheet_name
    batch.target_module = payload.target_module
    batch.header_row_index = payload.header_row_index
    batch.column_mapping = payload.column_mapping
    batch.status = "previewed"
    db.commit()

    return ImportValidationResponse(
        batch_id=batch.id,
        worksheet_name=payload.worksheet_name,
        target_module=payload.target_module,
        total_rows=result["total_rows"],
        valid_rows=result["valid_rows"],
        duplicate_rows=result["duplicate_rows"],
        error_rows=result["error_rows"],
        review_required_rows=result["review_required_rows"],
        rows=[
            {
                "row_number": r["row_number"],
                "status": r["status"],
                "error_message": r["error_message"],
                "raw_data": r["raw_data"],
                "mapped_data": r["mapped_data"],
            }
            for r in result["rows"]
        ],
    )


@router.post("/{batch_id}/confirm", response_model=ImportBatchOut)
def confirm_import(
    batch_id: UUID,
    payload: ImportConfirmRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    batch = _get_accessible_batch(db, batch_id, current_user)
    if payload.target_module not in CRM_FIELDS_BY_MODULE:
        raise HTTPException(status_code=400, detail="Unsupported target module.")

    raw_bytes = get_storage_backend().read_bytes(batch.file_storage_key)
    completed = execute_sheet_import(
        db,
        batch=batch,
        org_id=current_user.organization_id,
        actor_id=current_user.id,
        actor_is_employee=(current_user.role == UserRole.EMPLOYEE.value),
        raw_bytes=raw_bytes,
        worksheet_name=payload.worksheet_name,
        target_module=payload.target_module,
        header_row_index=payload.header_row_index,
        column_mapping=payload.column_mapping,
        skip_duplicates=payload.skip_duplicates,
        import_review_rows=payload.import_review_rows,
        auto_link_lead_and_followup=payload.auto_link_lead_and_followup,
        default_work_type=payload.default_work_type,
    )
    out = ImportBatchOut.model_validate(completed)
    out.uploaded_by_name = current_user.full_name
    return out


@router.get("/{batch_id}/logs", response_model=list[ImportRowLogOut])
def get_import_logs(
    batch_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _get_accessible_batch(db, batch_id, current_user)
    return (
        db.query(ImportRowLog)
        .filter(
            ImportRowLog.batch_id == batch_id,
            ImportRowLog.organization_id == current_user.organization_id,
        )
        .order_by(ImportRowLog.row_number.asc())
        .all()
    )


@router.get("/{batch_id}/errors.csv")
def download_import_error_report(
    batch_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _get_accessible_batch(db, batch_id, current_user)
    logs = (
        db.query(ImportRowLog)
        .filter(
            ImportRowLog.batch_id == batch_id,
            ImportRowLog.organization_id == current_user.organization_id,
        )
        .order_by(ImportRowLog.row_number.asc())
        .all()
    )
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Row Number", "Status", "Message / Warnings", "Raw Excel Data"])
    for log in logs:
        if log.status in ("error", "duplicate", "needs_review") or log.error_message:
            writer.writerow(
                [
                    log.row_number,
                    log.status,
                    log.error_message or "",
                    json.dumps(log.raw_data, default=str),
                ]
            )
    out.seek(0)
    return StreamingResponse(
        iter([out.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="import_report_{batch_id}.csv"'},
    )

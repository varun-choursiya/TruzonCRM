from datetime import datetime
from uuid import UUID
from pydantic import BaseModel


class WorksheetSummary(BaseModel):
    name: str
    row_count: int
    suggested_module: str
    detected_header_row: int
    detected_headers: list[str]


class ImportUploadResponse(BaseModel):
    batch_id: UUID
    filename: str
    worksheets: list[WorksheetSummary]


class SheetPreviewResponse(BaseModel):
    batch_id: UUID
    worksheet_name: str
    header_row_index: int
    headers: list[str]
    suggested_module: str
    suggested_mapping: dict[str, str]
    available_crm_fields: list[str]
    sample_rows: list[dict]
    total_data_rows: int


class ImportValidateRequest(BaseModel):
    worksheet_name: str
    target_module: str
    header_row_index: int = 1
    column_mapping: dict[str, str]


class ImportRowPreview(BaseModel):
    row_number: int
    status: str
    error_message: str | None = None
    raw_data: dict
    mapped_data: dict | None = None


class ImportValidationResponse(BaseModel):
    batch_id: UUID
    worksheet_name: str
    target_module: str
    total_rows: int
    valid_rows: int
    duplicate_rows: int
    error_rows: int
    review_required_rows: int
    rows: list[ImportRowPreview]


class ImportConfirmRequest(BaseModel):
    worksheet_name: str
    target_module: str
    header_row_index: int = 1
    column_mapping: dict[str, str]
    skip_duplicates: bool = True
    import_review_rows: bool = True
    auto_link_lead_and_followup: bool = True
    default_work_type: str = "installation"


class ImportBatchOut(BaseModel):
    id: UUID
    uploaded_by: UUID | None = None
    uploaded_by_name: str | None = None
    filename: str
    worksheet_name: str | None = None
    target_module: str | None = None
    status: str
    total_rows: int
    valid_rows: int
    imported_rows: int
    skipped_rows: int
    duplicate_rows: int
    error_rows: int
    review_required_rows: int
    created_at: datetime
    completed_at: datetime | None = None

    model_config = {"from_attributes": True}


class ImportRowLogOut(BaseModel):
    id: UUID
    row_number: int
    status: str
    error_message: str | None = None
    raw_data: dict
    mapped_data: dict | None = None
    target_entity_type: str | None = None
    target_entity_id: UUID | None = None

    model_config = {"from_attributes": True}

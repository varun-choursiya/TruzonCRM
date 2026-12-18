from datetime import datetime, timezone
import hashlib
import io
import json
import re
from uuid import UUID

import openpyxl
import pandas as pd
from sqlalchemy.orm import Session

from app.models.completed_work import CompletedWork
from app.models.excel_import import ImportBatch, ImportRowLog
from app.models.follow_up import FollowUp
from app.models.lead import Lead, LeadActivity
from app.models.pipeline import PipelineStage
from app.models.travel import TravelLog
from app.services.audit_service import record_audit_log
from app.utils.normalization import (
    normalize_phone,
    parse_chance_range,
    parse_excel_date,
    parse_kw,
)

CRM_FIELDS_BY_MODULE: dict[str, list[str]] = {
    "follow_up": ["customer_name", "contact_number", "required_kw", "notes"],
    "leads": ["serial_no", "customer_name", "required_kw", "area", "phone", "progress_notes"],
    "travel_petrol": [
        "travel_date",
        "morning_odometer",
        "evening_odometer",
        "reported_distance_km",
        "notes",
    ],
    "pipeline_progress": [
        "customer_name",
        "phone",
        "required_kw",
        "progress_notes",
        "chance_text",
    ],
    "completed_work": ["serial_no", "customer_name", "completion_status", "notes"],
}

HEADER_ALIASES: dict[str, dict[str, str]] = {
    "follow_up": {
        "customer name": "customer_name",
        "name": "customer_name",
        "c.n": "contact_number",
        "cn": "contact_number",
        "contact": "contact_number",
        "phone": "contact_number",
        "number": "contact_number",
        "kw": "required_kw",
        "progress": "notes",
        "notes": "notes",
    },
    "leads": {
        "no": "serial_no",
        "sr": "serial_no",
        "name": "customer_name",
        "customer name": "customer_name",
        "kw": "required_kw",
        "area": "area",
        "number": "phone",
        "phone": "phone",
        "c.n": "phone",
        "progress": "progress_notes",
        "notes": "progress_notes",
    },
    "travel_petrol": {
        "dates": "travel_date",
        "date": "travel_date",
        "morning": "morning_odometer",
        "evening": "evening_odometer",
        "total distance travle": "reported_distance_km",
        "total distance travel": "reported_distance_km",
        "total distance": "reported_distance_km",
        "distance": "reported_distance_km",
        "notes": "notes",
    },
    "pipeline_progress": {
        "customer name": "customer_name",
        "name": "customer_name",
        "c.n": "phone",
        "cn": "phone",
        "phone": "phone",
        "number": "phone",
        "kw": "required_kw",
        "progress": "progress_notes",
        "chance %%": "chance_text",
        "chance %": "chance_text",
        "chance": "chance_text",
    },
    "completed_work": {
        "no": "serial_no",
        "name": "customer_name",
        "customer name": "customer_name",
        "done": "completion_status",
        "status": "completion_status",
        "notes": "notes",
    },
}


def suggest_module_for_sheet(sheet_name: str, headers: list[str]) -> str:
    sname = sheet_name.strip().lower()
    hset = {h.strip().lower() for h in headers}
    if "follow" in sname:
        return "follow_up"
    if "petrol" in sname or "travel" in sname or ("morning" in hset and "evening" in hset):
        return "travel_petrol"
    if "prog" in sname or any("chance" in h for h in hset):
        return "pipeline_progress"
    if "done" in sname or "done" in hset:
        return "completed_work"
    if "dec" in sname or "lead" in sname or "area" in hset:
        return "leads"
    return "leads"


def _clean_header(val: object) -> str:
    if val is None:
        return ""
    return re.sub(r"\s+", " ", str(val).strip())


def detect_header_row(ws) -> tuple[int, list[str]]:
    """Find the most likely header row (handles sheets like 'Done' where headers start on row 2)."""
    best_row = 1
    best_headers: list[str] = []
    known_tokens = {
        "name",
        "customer name",
        "c.n",
        "kw",
        "progress",
        "dates",
        "morning",
        "evening",
        "done",
        "area",
        "number",
        "no",
    }
    for r in range(1, min(6, ws.max_row + 1)):
        row_vals = [_clean_header(ws.cell(r, c).value) for c in range(1, ws.max_column + 1)]
        non_empty = [v for v in row_vals if v]
        if len(non_empty) >= 2:
            score = sum(1 for v in non_empty if v.lower() in known_tokens)
            if score > 0 or not best_headers:
                best_row = r
                # Keep trailing non-empty column bounds
                last_idx = max(i for i, v in enumerate(row_vals) if v)
                best_headers = [
                    row_vals[i] if row_vals[i] else f"Column_{i + 1}"
                    for i in range(last_idx + 1)
                ]
                if score >= 2:
                    break
    return best_row, best_headers


def _extract_sheet_rows(raw_bytes: bytes, sheet_name: str, header_row: int | None = None):
    wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True)
    if sheet_name not in wb.sheetnames:
        raise ValueError(f"Worksheet '{sheet_name}' not found in workbook.")
    ws = wb[sheet_name]

    detected_row, headers = detect_header_row(ws)
    use_header_row = header_row or detected_row
    if header_row and header_row != detected_row:
        row_vals = [
            _clean_header(ws.cell(use_header_row, c).value)
            for c in range(1, ws.max_column + 1)
        ]
        non_empty_indices = [i for i, v in enumerate(row_vals) if v]
        last_idx = max(non_empty_indices) if non_empty_indices else 0
        headers = [
            row_vals[i] if row_vals[i] else f"Column_{i + 1}"
            for i in range(last_idx + 1)
        ]

    # Track merged cells so vertically merged note cells (e.g. Follow-upp D19:D20) are visible.
    merged_map: dict[tuple[int, int], object] = {}
    for mrange in ws.merged_cells.ranges:
        top_val = ws.cell(mrange.min_row, mrange.min_col).value
        for rr in range(mrange.min_row, mrange.max_row + 1):
            for cc in range(mrange.min_col, mrange.max_col + 1):
                merged_map[(rr, cc)] = top_val

    records: list[tuple[int, dict]] = []
    max_col = max(len(headers), ws.max_column)
    for r in range(use_header_row + 1, ws.max_row + 1):
        row_dict: dict[str, object] = {}
        has_any = False
        for c_idx in range(1, max_col + 1):
            col_name = (
                headers[c_idx - 1] if c_idx - 1 < len(headers) else f"Extra_Col_{c_idx}"
            )
            val = ws.cell(r, c_idx).value
            if val is None and (r, c_idx) in merged_map:
                # Only record merged metadata marker separately instead of creating phantom duplicate rows.
                row_dict[f"__merged_{col_name}"] = merged_map[(r, c_idx)]
            if val is not None and str(val).strip() != "":
                has_any = True
                if isinstance(val, datetime):
                    row_dict[col_name] = val.date().isoformat()
                else:
                    row_dict[col_name] = val
            else:
                row_dict.setdefault(col_name, None)

        if has_any:
            # Handle Excel continuation row for second phone number (e.g. Follow-upp R20: only phone + merged note)
            if (
                records
                and not row_dict.get(headers[0] if headers else "")
                and len([k for k, v in row_dict.items() if not k.startswith("__merged_") and v is not None]) == 1
            ):
                prev_num, prev_dict = records[-1]
                extra_vals = [
                    str(v).strip()
                    for k, v in row_dict.items()
                    if not k.startswith("__merged_") and v is not None
                ]
                if extra_vals and normalize_phone(extra_vals[0]):
                    prev_dict["__secondary_phone"] = extra_vals[0]
                    continue
            records.append((r, row_dict))

    # Leverage pandas DataFrame to normalize NaN / types cleanly on extracted records.
    if records:
        df = pd.DataFrame([r[1] for r in records])
        df = df.where(pd.notnull(df), None)
        cleaned_records = []
        for idx, rec in enumerate(df.to_dict(orient="records")):
            clean_rec = {
                k: (None if (isinstance(v, float) and pd.isna(v)) else v)
                for k, v in rec.items()
            }
            cleaned_records.append((records[idx][0], clean_rec))
        records = cleaned_records

    return use_header_row, headers, records


def suggest_column_mapping(headers: list[str], target_module: str) -> dict[str, str]:
    aliases = HEADER_ALIASES.get(target_module, {})
    mapping: dict[str, str] = {}
    for h in headers:
        norm_h = re.sub(r"\s+", " ", h.strip().lower())
        if norm_h in aliases:
            mapping[h] = aliases[norm_h]
        else:
            for alias_key, crm_field in aliases.items():
                if alias_key in norm_h:
                    mapping[h] = crm_field
                    break
    return mapping


def inspect_workbook(raw_bytes: bytes) -> list[dict]:
    wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True)
    summaries = []
    for name in wb.sheetnames:
        ws = wb[name]
        header_row, headers = detect_header_row(ws)
        suggested_module = suggest_module_for_sheet(name, headers)
        _, _, rows = _extract_sheet_rows(raw_bytes, name, header_row)
        summaries.append(
            {
                "name": name,
                "row_count": len(rows),
                "suggested_module": suggested_module,
                "detected_header_row": header_row,
                "detected_headers": headers,
            }
        )
    return summaries


def _row_hash(target_module: str, mapped: dict) -> str:
    canonical = json.dumps(
        {"module": target_module, "data": mapped},
        sort_keys=True,
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _map_row(raw_row: dict, mapping: dict[str, str]) -> dict:
    mapped: dict[str, object] = {}
    for excel_col, crm_field in mapping.items():
        if not crm_field or crm_field == "__ignore__":
            continue
        val = raw_row.get(excel_col)
        if val is not None and str(val).strip() != "":
            mapped[crm_field] = str(val).strip() if not isinstance(val, (int, float)) else val
    if raw_row.get("__secondary_phone"):
        mapped["secondary_phone"] = str(raw_row["__secondary_phone"]).strip()
    return mapped


def _infer_stage_id(stages: list[PipelineStage], progress_text: str | None) -> UUID | None:
    if not stages:
        return None
    slug_map = {s.slug: s.id for s in stages}
    if progress_text:
        p = progress_text.lower()
        if "meter" in p and "meter-application" in slug_map:
            return slug_map["meter-application"]
        if "install" in p and "installation" in slug_map:
            return slug_map["installation"]
        if "loan" in p and "loan-processing" in slug_map:
            return slug_map["loan-processing"]
        if "quotation" in p and "quotation" in slug_map:
            return slug_map["quotation"]
        if ("visit" in p or "site" in p) and "site-survey" in slug_map:
            return slug_map["site-survey"]
        if "meeting" in p and "meeting-scheduled" in slug_map:
            return slug_map["meeting-scheduled"]
    return slug_map.get("new") or stages[0].id


def validate_sheet_import(
    db: Session,
    *,
    org_id: UUID,
    actor_id: UUID | None = None,
    actor_is_employee: bool = False,
    raw_bytes: bytes,
    worksheet_name: str,
    target_module: str,
    header_row_index: int,
    column_mapping: dict[str, str],
) -> dict:
    _, _, rows = _extract_sheet_rows(raw_bytes, worksheet_name, header_row_index)

    hash_query = (
        db.query(ImportRowLog.row_hash)
        .join(ImportBatch, ImportRowLog.batch_id == ImportBatch.id)
        .filter(
            ImportRowLog.organization_id == org_id,
            ImportRowLog.status.in_(["imported", "needs_review"]),
        )
    )
    if actor_id is not None:
        hash_query = hash_query.filter(ImportBatch.uploaded_by == actor_id)
    existing_hashes = {r[0] for r in hash_query.all()}

    existing_emp_travel_dates: set = set()
    if actor_is_employee and actor_id is not None and target_module == "travel_petrol":
        existing_emp_travel_dates = {
            r[0]
            for r in db.query(TravelLog.travel_date)
            .filter(
                TravelLog.organization_id == org_id,
                TravelLog.employee_id == actor_id,
            )
            .all()
        }
    seen_hashes: set[str] = set()
    previews: list[dict] = []

    counts = {
        "total_rows": 0,
        "valid_rows": 0,
        "duplicate_rows": 0,
        "error_rows": 0,
        "review_required_rows": 0,
        "skipped_rows": 0,
    }

    for row_num, raw_row in rows:
        mapped = _map_row(raw_row, column_mapping)
        # Skip blank template rows that only have serial number (e.g. December rows 26-40, Done rows 3-15)
        business_keys = {k: v for k, v in mapped.items() if k != "serial_no"}
        if not business_keys:
            counts["skipped_rows"] += 1
            continue

        counts["total_rows"] += 1
        rhash = _row_hash(target_module, mapped)
        status = "valid"
        warnings: list[str] = []

        if rhash in seen_hashes or rhash in existing_hashes:
            status = "duplicate"
            warnings.append("Duplicate row already exists in sheet or previous import batch.")
        else:
            seen_hashes.add(rhash)

            if target_module in ("follow_up", "leads", "pipeline_progress", "completed_work"):
                name = str(mapped.get("customer_name") or "").strip()
                if not name:
                    status = "error"
                    warnings.append("Missing customer name.")
                elif target_module in ("follow_up", "leads", "pipeline_progress"):
                    phone = mapped.get("phone") or mapped.get("contact_number")
                    if not phone:
                        status = "needs_review"
                        warnings.append("Missing contact phone number; flagged for admin review.")
                    elif not normalize_phone(str(phone)):
                        status = "needs_review"
                        warnings.append("Invalid phone format; flagged for admin review.")
                    if target_module == "follow_up" and not mapped.get("notes"):
                        status = "needs_review"
                        warnings.append("Follow-up note is blank; flagged for admin review.")
                elif target_module == "completed_work":
                    status = "needs_review"
                    warnings.append(
                        "Work type not specified in sheet (preserved as 'unspecified'); admin review recommended."
                    )

            elif target_module == "travel_petrol":
                parsed_date = parse_excel_date(mapped.get("travel_date"))
                if not parsed_date:
                    status = "error"
                    warnings.append("Invalid or missing travel date.")
                else:
                    try:
                        m_odo = int(float(mapped.get("morning_odometer", 0)))
                        e_odo = int(float(mapped.get("evening_odometer", 0)))
                    except (TypeError, ValueError):
                        status = "error"
                        warnings.append("Morning/evening odometer values must be numeric.")
                    else:
                        if e_odo < m_odo:
                            status = "error"
                            warnings.append("Evening odometer is lower than morning odometer.")
                        else:
                            calc_dist = e_odo - m_odo
                            rep_raw = mapped.get("reported_distance_km")
                            rep_dist = int(float(rep_raw)) if rep_raw is not None else None
                            if actor_is_employee and parsed_date in existing_emp_travel_dates:
                                status = "duplicate"
                                warnings.append(
                                    f"Travel entry for {parsed_date.isoformat()} already exists for your account."
                                )
                            else:
                                if actor_is_employee:
                                    existing_emp_travel_dates.add(parsed_date)
                                status = "needs_review" if not actor_is_employee else "valid"
                                if not actor_is_employee:
                                    warnings.append(
                                        "Employee not specified in sheet; admin must assign employee."
                                    )
                                if rep_dist is not None and rep_dist != calc_dist:
                                    status = "needs_review"
                                    warnings.append(
                                        f"Distance discrepancy: calculated {calc_dist} km vs sheet {rep_dist} km."
                                    )

        if status == "valid":
            counts["valid_rows"] += 1
        elif status == "duplicate":
            counts["duplicate_rows"] += 1
        elif status == "error":
            counts["error_rows"] += 1
        elif status == "needs_review":
            counts["review_required_rows"] += 1

        clean_raw = {k: v for k, v in raw_row.items() if not k.startswith("__merged_")}
        previews.append(
            {
                "row_number": row_num,
                "row_hash": rhash,
                "status": status,
                "error_message": " | ".join(warnings) if warnings else None,
                "raw_data": clean_raw,
                "mapped_data": mapped,
            }
        )

    return {**counts, "rows": previews}


def _norm_name_key(name: str | None) -> str:
    if not name:
        return ""
    cleaned = re.sub(r"\s+", " ", name.strip().lower())
    return cleaned.replace("ee", "i")


def _find_matching_lead(
    db: Session,
    *,
    org_id: UUID,
    actor_id: UUID,
    actor_is_employee: bool,
    norm_phone: str | None,
    required_kw,
    customer_name: str,
) -> Lead | None:
    from sqlalchemy import or_

    base_q = db.query(Lead).filter(Lead.organization_id == org_id)
    if actor_is_employee:
        base_q = base_q.filter(
            or_(Lead.created_by == actor_id, Lead.assigned_to == actor_id)
        )

    if norm_phone:
        candidates = base_q.filter(Lead.normalized_phone == norm_phone).all()
        if required_kw is not None:
            for c in candidates:
                if c.required_kw == required_kw:
                    return c
            for c in candidates:
                if c.required_kw is None:
                    return c
        elif candidates:
            return candidates[0]

    target_key = _norm_name_key(customer_name)
    if target_key:
        for c in base_q.all():
            if _norm_name_key(c.customer_name) == target_key:
                if required_kw is None or c.required_kw is None or c.required_kw == required_kw:
                    return c
    return None


def execute_sheet_import(
    db: Session,
    *,
    batch: ImportBatch,
    org_id: UUID,
    actor_id: UUID,
    actor_is_employee: bool = False,
    raw_bytes: bytes,
    worksheet_name: str,
    target_module: str,
    header_row_index: int,
    column_mapping: dict[str, str],
    skip_duplicates: bool = True,
    import_review_rows: bool = True,
    auto_link_lead_and_followup: bool = True,
    default_work_type: str = "installation",
) -> ImportBatch:
    validation = validate_sheet_import(
        db,
        org_id=org_id,
        actor_id=actor_id,
        actor_is_employee=actor_is_employee,
        raw_bytes=raw_bytes,
        worksheet_name=worksheet_name,
        target_module=target_module,
        header_row_index=header_row_index,
        column_mapping=column_mapping,
    )

    stages = (
        db.query(PipelineStage)
        .filter(PipelineStage.organization_id == org_id, PipelineStage.is_active.is_(True))
        .order_by(PipelineStage.sort_order.asc())
        .all()
    )
    completed_stage = next((s for s in stages if s.slug == "completed"), None)
    lead_seq = db.query(Lead).filter(Lead.organization_id == org_id).count()

    imported_count = 0
    skipped_count = validation["skipped_rows"]

    for row in validation["rows"]:
        rstatus = row["status"]
        mapped = row["mapped_data"] or {}
        raw_data = row["raw_data"]
        entity_type = None
        entity_id = None
        final_status = rstatus

        if rstatus == "error":
            skipped_count += 1
        elif rstatus == "duplicate" and skip_duplicates:
            skipped_count += 1
        elif rstatus == "needs_review" and not import_review_rows:
            skipped_count += 1
        else:
            if target_module == "follow_up":
                cust_name = str(mapped["customer_name"]).strip()
                phone_raw = mapped.get("contact_number")
                norm_phone = normalize_phone(str(phone_raw)) if phone_raw else None
                req_kw = parse_kw(mapped.get("required_kw"))
                note_text = str(
                    mapped.get("notes") or "Imported follow-up (no note in sheet)"
                ).strip()

                linked_lead = None
                if auto_link_lead_and_followup:
                    linked_lead = _find_matching_lead(
                        db,
                        org_id=org_id,
                        actor_id=actor_id,
                        actor_is_employee=actor_is_employee,
                        norm_phone=norm_phone,
                        required_kw=req_kw,
                        customer_name=cust_name,
                    )
                    if not linked_lead:
                        lead_seq += 1
                        linked_lead = Lead(
                            organization_id=org_id,
                            lead_number=f"TRZ-LD-{lead_seq:04d}",
                            customer_name=cust_name,
                            phone=str(phone_raw).strip() if phone_raw else None,
                            secondary_phone=str(mapped.get("secondary_phone")).strip()
                            if mapped.get("secondary_phone")
                            else None,
                            normalized_phone=norm_phone,
                            required_kw=req_kw,
                            lead_source=f"Excel: {worksheet_name.strip()}",
                            assigned_to=actor_id if actor_is_employee else None,
                            status="contacted",
                            pipeline_stage_id=_infer_stage_id(stages, note_text),
                            progress_notes=note_text,
                            needs_admin_review=not actor_is_employee,
                            raw_import_data=raw_data,
                            import_batch_id=batch.id,
                            created_by=actor_id,
                        )
                        db.add(linked_lead)
                        db.flush()
                        db.add(
                            LeadActivity(
                                organization_id=org_id,
                                lead_id=linked_lead.id,
                                actor_id=actor_id,
                                activity_type="imported",
                                summary=f"Lead created from '{worksheet_name.strip()}' follow-up sheet",
                            )
                        )

                fu = FollowUp(
                    organization_id=org_id,
                    lead_id=linked_lead.id if linked_lead else None,
                    customer_name=cust_name,
                    contact_number=str(phone_raw).strip() if phone_raw else None,
                    required_kw=req_kw,
                    assigned_to=actor_id if actor_is_employee else None,
                    notes=note_text,
                    status="pending",
                    needs_admin_review=not actor_is_employee,
                    raw_import_data=raw_data,
                    import_batch_id=batch.id,
                    created_by=actor_id,
                )
                db.add(fu)
                db.flush()
                entity_type = "follow_up"
                entity_id = fu.id
                final_status = "imported"
                imported_count += 1

            elif target_module in ("leads", "pipeline_progress"):
                cust_name = str(mapped["customer_name"]).strip()
                phone_raw = mapped.get("phone")
                norm_phone = normalize_phone(str(phone_raw)) if phone_raw else None
                req_kw = parse_kw(mapped.get("required_kw"))
                progress = str(mapped.get("progress_notes") or "").strip() or None
                chance_text, cmin, cmax = parse_chance_range(mapped.get("chance_text"))
                stage_id = _infer_stage_id(stages, progress)

                existing_lead = None
                if auto_link_lead_and_followup:
                    existing_lead = _find_matching_lead(
                        db,
                        org_id=org_id,
                        actor_id=actor_id,
                        actor_is_employee=actor_is_employee,
                        norm_phone=norm_phone,
                        required_kw=req_kw,
                        customer_name=cust_name,
                    )

                if existing_lead:
                    lead = existing_lead
                    if not lead.area and mapped.get("area"):
                        lead.area = str(mapped.get("area")).strip()
                    if not lead.required_kw and req_kw is not None:
                        lead.required_kw = req_kw
                    if not lead.secondary_phone and mapped.get("secondary_phone"):
                        lead.secondary_phone = str(mapped.get("secondary_phone")).strip()
                    if progress:
                        lead.progress_notes = progress
                    if chance_text:
                        lead.chance_text = chance_text
                        lead.chance_min = cmin
                        lead.chance_max = cmax
                    if target_module == "pipeline_progress":
                        lead.status = "qualified"
                    if stage_id:
                        lead.pipeline_stage_id = stage_id
                    db.add(
                        LeadActivity(
                            organization_id=org_id,
                            lead_id=lead.id,
                            actor_id=actor_id,
                            activity_type="imported",
                            summary=f"Updated from worksheet '{worksheet_name.strip()}'",
                        )
                    )
                else:
                    lead_seq += 1
                    lead = Lead(
                        organization_id=org_id,
                        lead_number=f"TRZ-LD-{lead_seq:04d}",
                        customer_name=cust_name,
                        phone=str(phone_raw).strip() if phone_raw else None,
                        secondary_phone=str(mapped.get("secondary_phone")).strip()
                        if mapped.get("secondary_phone")
                        else None,
                        normalized_phone=norm_phone,
                        area=str(mapped.get("area")).strip() if mapped.get("area") else None,
                        required_kw=req_kw,
                        lead_source=f"Excel: {worksheet_name.strip()}",
                        assigned_to=actor_id if actor_is_employee else None,
                        status="qualified" if target_module == "pipeline_progress" else "new",
                        pipeline_stage_id=stage_id,
                        progress_notes=progress,
                        chance_text=chance_text,
                        chance_min=cmin,
                        chance_max=cmax,
                        needs_admin_review=not actor_is_employee,
                        raw_import_data=raw_data,
                        import_batch_id=batch.id,
                        created_by=actor_id,
                    )
                    db.add(lead)
                    db.flush()
                    db.add(
                        LeadActivity(
                            organization_id=org_id,
                            lead_id=lead.id,
                            actor_id=actor_id,
                            activity_type="imported",
                            summary=f"Imported from worksheet '{worksheet_name.strip()}'",
                        )
                    )

                # Create a linked Follow-up when 'December' leads or progress sheets include follow-up/progress notes
                if auto_link_lead_and_followup and progress and target_module == "leads":
                    db.add(
                        FollowUp(
                            organization_id=org_id,
                            lead_id=lead.id,
                            customer_name=cust_name,
                            contact_number=str(phone_raw).strip() if phone_raw else None,
                            required_kw=req_kw,
                            assigned_to=actor_id if actor_is_employee else None,
                            notes=progress,
                            status="pending",
                            needs_admin_review=not actor_is_employee,
                            raw_import_data=raw_data,
                            import_batch_id=batch.id,
                            created_by=actor_id,
                        )
                    )

                entity_type = "lead"
                entity_id = lead.id
                final_status = "imported"
                imported_count += 1

            elif target_module == "travel_petrol":
                tdate = parse_excel_date(mapped.get("travel_date"))
                m_odo = int(float(mapped.get("morning_odometer", 0)))
                e_odo = int(float(mapped.get("evening_odometer", 0)))
                calc = e_odo - m_odo
                rep_raw = mapped.get("reported_distance_km")
                rep = int(float(rep_raw)) if rep_raw is not None else None
                tlog = TravelLog(
                    organization_id=org_id,
                    employee_id=actor_id if actor_is_employee else None,
                    travel_date=tdate,
                    morning_odometer=m_odo,
                    evening_odometer=e_odo,
                    calculated_distance_km=calc,
                    reported_distance_km=rep,
                    is_zero_reading=(m_odo == 0 and e_odo == 0),
                    has_distance_discrepancy=(rep is not None and rep != calc),
                    notes=str(mapped.get("notes")).strip() if mapped.get("notes") else None,
                    approval_status="pending",
                    needs_admin_review=not actor_is_employee or (rep is not None and rep != calc),
                    raw_import_data=raw_data,
                    import_batch_id=batch.id,
                    created_by=actor_id,
                )
                db.add(tlog)
                db.flush()
                entity_type = "travel_log"
                entity_id = tlog.id
                final_status = "imported"
                imported_count += 1

            elif target_module == "completed_work":
                cust_name = str(mapped["customer_name"]).strip()
                matched_lead = None
                if auto_link_lead_and_followup:
                    matched_lead = _find_matching_lead(
                        db,
                        org_id=org_id,
                        actor_id=actor_id,
                        actor_is_employee=actor_is_employee,
                        norm_phone=None,
                        required_kw=None,
                        customer_name=cust_name,
                    )
                    if matched_lead and completed_stage:
                        matched_lead.pipeline_stage_id = completed_stage.id
                        matched_lead.status = "converted"

                cw = CompletedWork(
                    organization_id=org_id,
                    lead_id=matched_lead.id if matched_lead else None,
                    customer_id=matched_lead.customer_id if matched_lead else None,
                    customer_name=cust_name,
                    assigned_employee_id=actor_id if actor_is_employee else None,
                    work_type=default_work_type or "installation",
                    completion_status=str(mapped.get("completion_status") or "Done").strip(),
                    verification_status="pending",
                    notes=str(mapped.get("notes")).strip() if mapped.get("notes") else None,
                    needs_admin_review=not actor_is_employee,
                    raw_import_data=raw_data,
                    import_batch_id=batch.id,
                    created_by=actor_id,
                )
                db.add(cw)
                db.flush()
                entity_type = "completed_work"
                entity_id = cw.id
                final_status = "imported"
                imported_count += 1

        db.add(
            ImportRowLog(
                organization_id=org_id,
                batch_id=batch.id,
                row_number=row["row_number"],
                row_hash=row["row_hash"],
                raw_data=raw_data,
                mapped_data=mapped,
                status=final_status,
                error_message=row["error_message"],
                target_entity_type=entity_type,
                target_entity_id=entity_id,
            )
        )

    batch.worksheet_name = worksheet_name
    batch.target_module = target_module
    batch.header_row_index = header_row_index
    batch.column_mapping = column_mapping
    batch.status = "completed"
    batch.total_rows = validation["total_rows"]
    batch.valid_rows = validation["valid_rows"]
    batch.imported_rows = imported_count
    batch.skipped_rows = skipped_count
    batch.duplicate_rows = validation["duplicate_rows"]
    batch.error_rows = validation["error_rows"]
    batch.review_required_rows = validation["review_required_rows"]
    batch.completed_at = datetime.now(timezone.utc)

    record_audit_log(
        db,
        organization_id=org_id,
        actor_id=actor_id,
        action="excel_import.confirm",
        entity_type="import_batch",
        entity_id=batch.id,
        changes={
            "worksheet": worksheet_name,
            "target_module": target_module,
            "imported_rows": imported_count,
            "duplicate_rows": validation["duplicate_rows"],
            "error_rows": validation["error_rows"],
        },
    )
    db.commit()
    db.refresh(batch)
    return batch

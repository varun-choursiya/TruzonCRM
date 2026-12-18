# Database Schema

Managed via Alembic migrations in `apps/api/alembic/versions/0001_initial_schema.py`.

## Core Tables

| Table | Purpose | Key Constraints & Indexes |
| --- | --- | --- |
| `organizations` | Multi-tenant organization root (`Truzon Solar`) | Unique `slug` |
| `users` | Employees, admins, and owner | Unique `(organization_id, email)`, `approval_status`, `role` |
| `pipeline_stages` | Configurable sales pipeline stages | Unique `(organization_id, slug)` |
| `customers` | Converted & direct solar customers | Unique `(organization_id, customer_code)`, indexed `normalized_phone` |
| `leads` | Solar inquiries, kW requirements, chance ranges | Unique `(organization_id, lead_number)`, `chance_text` + `chance_min`/`chance_max`, `raw_import_data` |
| `lead_activities` | Timeline of lead changes & stage moves | FK `lead_id` -> `leads.id` |
| `follow_ups` | Scheduled follow-up calls and preserved notes | Indexed `status`, `next_followup_at`, `assigned_to` |
| `attendance_records` | Daily selfie + GPS check-ins | Unique `(organization_id, employee_id, attendance_date)`, `suspicious_flags` JSON |
| `travel_logs` | Daily morning/evening odometer entries | Partial unique `(organization_id, employee_id, travel_date)` where `employee_id IS NOT NULL` |
| `petrol_rate_configs` | Historical & current ₹/KM rate policies | Indexed `effective_from` |
| `petrol_reimbursements` | Travel reimbursement claims & payout status | Snapshots `rate_per_km_snapshot`; separate `approval_status` & `payment_status` |
| `completed_works` | Verified completed work & imported `Done` rows | `work_type` defaults to `unspecified` for unverified imports |
| `import_batches` | Excel `.xlsx` import batch metadata & counts | `file_hash`, `column_mapping`, row counts |
| `import_row_logs` | Per-row import status, hash & error log | `row_hash` for duplicate re-import detection |
| `audit_logs` | Immutable administrative & operational log | Indexed `action`, `created_at`, `organization_id` |

# API Documentation (`/api/v1`)

Interactive OpenAPI/Swagger docs are served by FastAPI at `http://127.0.0.1:8000/docs` and ReDoc at `http://127.0.0.1:8000/redoc`.

## Endpoint Summary

- **Health**: `GET /health`
- **Authentication**:
  - `POST /api/v1/auth/signup` — Public employee registration (pending approval)
  - `POST /api/v1/auth/login` — JWT login (blocks pending/rejected/inactive users)
  - `GET /api/v1/auth/me`, `PATCH /api/v1/auth/me`, `POST /api/v1/auth/logout`
- **Dashboard**: `GET /api/v1/dashboard/summary`
- **Employees (Admin/Owner for management)**:
  - `GET /api/v1/employees`, `GET /api/v1/employees/pending`, `GET /api/v1/employees/{id}`
  - `POST /api/v1/employees/{id}/approval`, `PATCH /api/v1/employees/{id}`
- **Leads & Customers**:
  - `GET/POST /api/v1/leads`, `GET/PATCH /api/v1/leads/{id}`, `POST /api/v1/leads/{id}/convert`
  - `GET /api/v1/leads/export/csv`, `POST /api/v1/leads/import/csv`
  - `GET/POST /api/v1/customers`, `GET/PATCH /api/v1/customers/{id}`
- **Follow-ups**: `GET/POST /api/v1/follow-ups`, `PATCH/DELETE /api/v1/follow-ups/{id}`
- **Sales Pipeline**: `GET/POST /api/v1/pipeline/stages`, `PATCH /api/v1/pipeline/stages/{id}`, `GET /api/v1/pipeline/board`, `POST /api/v1/pipeline/leads/{id}/move`
- **Attendance**: `POST /api/v1/attendance/check-in` (multipart selfie + GPS), `GET /api/v1/attendance`, `GET /api/v1/attendance/{id}/selfie`, `POST /api/v1/attendance/{id}/verify`, `POST /api/v1/attendance/{id}/correct`
- **Travel & Petrol**:
  - `GET/POST /api/v1/travel`, `POST /api/v1/travel/{id}/assign`, `POST /api/v1/travel/{id}/approval`
  - `GET/POST /api/v1/petrol/rates`, `GET/POST /api/v1/petrol/reimbursements`
  - `POST /api/v1/petrol/reimbursements/{id}/approval`, `POST /api/v1/petrol/reimbursements/{id}/pay`, `GET /api/v1/petrol/export.xlsx`
- **Completed Work**: `GET/POST /api/v1/completed-work`, `PATCH /api/v1/completed-work/{id}`, `POST /api/v1/completed-work/{id}/verify`
- **Excel Imports (Admin/Owner)**:
  - `GET /api/v1/imports/batches`, `POST /api/v1/imports/upload`, `GET /api/v1/imports/{batch_id}/preview`
  - `POST /api/v1/imports/{batch_id}/validate`, `POST /api/v1/imports/{batch_id}/confirm`
  - `GET /api/v1/imports/{batch_id}/logs`, `GET /api/v1/imports/{batch_id}/errors.csv`
- **Reports & Admin**: `GET /api/v1/reports/overview`, `GET /api/v1/admin/audit-logs`, `GET/PATCH /api/v1/admin/organization`

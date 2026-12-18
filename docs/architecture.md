# Truzon Solar CRM — Architecture

## Overview

Truzon Solar CRM uses a **modular monolith** architecture inside a single pnpm/Python monorepo:

- **`apps/web`**: Next.js 15 (App Router, React 19, TypeScript, Tailwind CSS v4) responsive CRM UI.
- **`apps/api`**: FastAPI REST backend (`/api/v1`), SQLAlchemy 2.x ORM, Pydantic v2 validation, Alembic migrations, Argon2id password hashing, JWT authentication, and Pandas/OpenPyXL Excel import engine.
- **`apps/mobile`**: Expo / React Native TypeScript client sharing the REST API and `@truzon/shared-types`.
- **`packages/shared-types`**: Shared TypeScript interfaces for web and mobile.
- **`infrastructure/docker` & `docker-compose.yml`**: PostgreSQL 16 and Redis 7 containers (plus optional full-stack API/Web containers).

## Data & Security Architecture

1. **PostgreSQL Source of Truth**: All business entities are organization-scoped via `organization_id` foreign keys and audit timestamps (`created_at`, `updated_at`).
2. **Authentication & RBAC**:
   - Passwords are hashed using **Argon2id** (`argon2-cffi`, `Type.ID`).
   - JWT bearer tokens carry `sub` (user UUID), `org_id` (organization UUID), and `role`.
   - Public registration (`POST /api/v1/auth/signup`) always creates `role = "employee"` and `approval_status = "pending"`.
   - Only `owner` or `admin` users can approve/reject employees, verify attendance, approve travel/petrol claims, or run Excel imports.
   - Only `owner` can assign/modify `owner` accounts or rename the organization.
3. **Storage Abstraction**:
   - Attendance selfies and uploaded `.xlsx` workbooks are stored via `StorageBackend` (`LocalStorageBackend` in development under `./storage`), never as large DB blobs.
   - Selfies are served through authenticated API endpoints (`/api/v1/attendance/{id}/selfie`) with organization and role checks.
4. **Petrol Rate Snapshot Integrity**:
   - `petrol_rate_configs` stores dated rate policies (`rate_per_km`, `effective_from`).
   - `petrol_reimbursements` captures `rate_per_km_snapshot` at claim creation so updating future rates never alters historical claims.
   - Claim approval (`approval_status = "approved"`) and payout (`payment_status = "paid"`) are strictly separate actions.

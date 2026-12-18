# Truzon Solar CRM

Production-oriented Solar Sales, Field Operations, Attendance, Travel & Reimbursement CRM for **Truzon Solar**.

## Repository Structure

```text
SolarCRM/
  apps/
    web/            # Next.js 15 + React 19 + TypeScript + Tailwind CSS CRM UI
    api/            # FastAPI + SQLAlchemy 2.x + Alembic + Pydantic + Pandas/OpenPyXL
    mobile/         # Expo / React Native client foundation
  packages/
    shared-types/   # Shared TypeScript interfaces
  infrastructure/
    docker/         # API and Web Dockerfiles
  docs/             # Architecture, schema, API, and setup documentation
  data/             # Company Excel workbook (Customers Dataaaa.xlsx)
  docker-compose.yml
  .env.example
```

## Quick Start (Windows)

See [docs/setup-guide.md](docs/setup-guide.md) for full instructions.

1. Start PostgreSQL (port 5434) and Redis (port 6380):
   ```powershell
   docker compose up -d postgres redis
   ```
2. Run migrations & start FastAPI backend:
   ```powershell
   cd apps\api
   copy .env.example .env
   alembic upgrade head
   uvicorn app.main:app --reload
   ```
3. Start Next.js web app:
   ```powershell
   pnpm install
   copy apps\web\.env.example apps\web\.env.local
   pnpm --filter @truzon/web dev
   ```

## Default Seed Account

Configured via `apps/api/.env`:
- **Email**: `owner@truzonsolar.com`
- **Password**: `ChangeMe@12345` *(change immediately in non-local environments)*

## Test Commands

- **Backend (pytest)**:
  ```powershell
  C:\Users\chour\anaconda3\envs\solarcrm\python.exe -m pytest -v apps\api\tests
  ```
- **Frontend (Vitest)**:
  ```powershell
  pnpm --filter @truzon/web test
  ```
- **Frontend Production Build**:
  ```powershell
  pnpm --filter @truzon/web build
  ```

## Known Limitations & Production Checklist

- Local disk storage (`./storage`) is used for selfies and `.xlsx` uploads in development; configure an S3-compatible object storage backend before multi-instance production deployment.
- GPS coordinates and live camera selfies support verification but cannot alone guarantee physical presence without device attestation or geofencing policies.
- Before deploying to production, set a strong 64+ character `JWT_SECRET_KEY`, rotate `SEED_OWNER_PASSWORD`, enable HTTPS/TLS termination, and configure automated PostgreSQL backups.

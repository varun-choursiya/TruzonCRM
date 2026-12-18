Windows Setup & Operations Guide
1. Prerequisites
Windows 10 / 11
Docker Desktop (for PostgreSQL 16 on port 5434 and Redis on port 6380)
Python 3.12 (Anaconda / Miniconda environment solarcrm)
Node.js 20+ and pnpm
2. Start Database & Redis

From E:\SolarCRM:

powershell
docker compose up -d postgres redis
docker compose ps

PostgreSQL listens on 5434 (solarcrm / solarcrm_dev_password) so it will not collide with local PostgreSQL services on 5432/5433. Redis listens on 6380.

3. Backend API Setup
powershell
conda activate solarcrm
cd E:\SolarCRM\apps\api
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

On first startup, the API idempotently seeds:

Default organization: Truzon Solar
Default 10 sales pipeline stages
Initial Owner user from SEED_OWNER_EMAIL (owner@truzonsolar.com) and SEED_OWNER_PASSWORD (ChangeMe@12345). Change these in apps/api/.env before deployment.
4. Web Frontend Setup

In a second terminal from E:\SolarCRM:

powershell
pnpm install
copy apps\web\.env.example apps\web\.env.local
pnpm --filter @truzon/web dev

Open http://localhost:3000.

5. Excel Import Instructions (Customers Dataaaa.xlsx)
Sign in as Owner or Admin and navigate to Excel Imports (/imports).
Upload E:\SolarCRM\data\Customers Dataaaa.xlsx.
Select each of the five worksheets in turn:
Follow-upp -> maps to Follow-ups (preserves merged secondary phone & notes).
December -> maps to Leads (skips blank No-only template rows; flags missing phones for review).
petrol -> maps to Travel & Odometer (parses Excel serial dates, detects zero readings & distance discrepancies, leaves employee unassigned for admin assignment).
Progess -> maps to Sales Pipeline / Progress (preserves range chance text such as 50-60 and original progress notes; catches exact duplicates like duplicate akashy yadav rows).
Done -> maps to Completed Work (auto-detects header row 2; imports as work_type = unspecified for admin verification).
Click Validate & Preview Rows, review warnings, then click Confirm Import into CRM.
Re-importing the same worksheet safely detects duplicates via row_hash without creating duplicate records. Download row-level issues anytime via Errors CSV.
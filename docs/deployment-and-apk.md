# Free / Low-Cost 24x7 Deployment & Android APK Guide

## 1. Architecture for 24x7 Free Hosting

To run **Truzon Solar CRM** 24x7 with HTTPS (required for mobile Camera Selfie + GPS):

1. **PostgreSQL Database (Free 24x7)** — **Neon** (`neon.tech`) or **Supabase**
   - Create a free PostgreSQL project and copy the connection string (with `?sslmode=require`).
   - Run `alembic upgrade head` once against that `DATABASE_URL`.
2. **Redis (Free 24x7)** — **Upstash Redis** (`upstash.com`)
   - Free serverless Redis URL (`rediss://...`).
3. **Backend API (`apps/api`)** — Choose one:
   - **Option A: Oracle Cloud Always Free ARM VM** (True 24x7, zero cold starts, 24 GB RAM / 4 OCPUs free forever, persistent disk for `./storage`, Docker Compose ready).
   - **Option B: Hugging Face Spaces (Docker) or Koyeb / Render Free Tier**:
     - *Note on Render Free*: Spins down after 15 min of inactivity (~30–50s wake-up delay).
     - *Note on Ephemeral Disk*: On PaaS free tiers (Render/Koyeb), local disk resets on redeploy — integrate S3 / Cloudflare R2 (10 GB free) in `app/core/storage.py` before relying on persistent selfie storage in production.
4. **Frontend (`apps/web`)** — **Vercel** (Free Hobby Plan, 24x7 global HTTPS)
   - Import the repo on Vercel, set **Root Directory** to `apps/web`.
   - Set environment variable: `NEXT_PUBLIC_API_URL=https://<your-api-domain>/api/v1`.
   - Add the Vercel URL (`https://your-app.vercel.app`) to `CORS_ORIGINS` on your FastAPI backend.

---

## 2. Installable Mobile App & Android `.apk`

### Method A: Zero-Build PWA Install (Works Immediately After HTTPS Deploy)
`apps/web` now includes `/manifest.webmanifest` (`apps/web/app/manifest.ts`) and `/icon.svg`:
1. Open `https://your-app.vercel.app` in **Chrome (Android)** or **Safari (iPhone)**.
2. Tap **Add to Home Screen / Install App**.
3. It installs on the phone like a standalone app with full **Camera Selfie + GPS** support over HTTPS.

### Method B: Generate a Downloadable `.apk` File (Capacitor or TWA)
Once your Vercel URL (`https://your-app.vercel.app`) is live, you can package it into a real Android `.apk` that employees install directly:

#### Option 1 — Capacitor WebView Wrapper (Fastest `.apk`)
```powershell
mkdir truzon-apk
cd truzon-apk
npm init -y
npm install @capacitor/core @capacitor/cli @capacitor/android
npx cap init "Truzon Solar CRM" "com.truzonsolar.crm"
# Point capacitor.config.ts -> server: { url: "https://your-app.vercel.app" }
npx cap add android
npx cap open android
```
In Android Studio: **Build → Build Bundle(s) / APK(s) → Build APK(s)** (grant `CAMERA` and `ACCESS_FINE_LOCATION` permissions in `AndroidManifest.xml`). Share `app-debug.apk` or signed `app-release.apk` with your team.

#### Option 2 — Google Bubblewrap (Trusted Web Activity `.apk`)
```powershell
npm i -g @bubblewrap/cli
bubblewrap init --manifest https://your-app.vercel.app/manifest.webmanifest
bubblewrap build
```
This outputs a signed `.apk` pointing directly to your live 24x7 CRM.

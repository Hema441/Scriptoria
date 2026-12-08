# Scriptoria Production Deployment Guide (Vercel + Render + PostgreSQL)

## 1. Architecture
- **Frontend:** React + Vite deployed on **Vercel** (`frontend/vercel.json`).
- **Backend:** Flask + Gunicorn deployed on **Render** (`gunicorn -c gunicorn.conf.py wsgi:app`).
- **Database:** **PostgreSQL** in production (`DATABASE_URL`), **SQLite3** locally (`DATABASE_URL` unset).

---

## 2. Backend Deployment (Render)
1. Create a **PostgreSQL** database on Render and copy its **Internal/External Database URL**.
2. Create a **Web Service** on Render pointing to `backend/` with:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn -c gunicorn.conf.py wsgi:app`
3. Set these **Environment Variables** on Render (never commit `.env`):
   - `FLASK_ENV=production`
   - `SECRET_KEY=<strong-random-secret>`
   - `DATABASE_URL=<render-postgresql-url>`
   - `CORS_ORIGINS=https://<your-vercel-app>.vercel.app`
   - `SESSION_COOKIE_SECURE=true`
   - `SESSION_COOKIE_SAMESITE=None` *(required for cross-origin `vercel.app` ↔ `onrender.com` cookies; for Safari/strict third-party cookie blockers, a same-site custom domain such as `app.yourdomain.com` + `api.yourdomain.com` is recommended)*
   - `GROQ_API_KEY=<your-groq-key>`
   - `GROQ_MODEL=qwen/qwen3.8-27b`
   - `SARVAM_API_KEY=<your-sarvam-key>` *(optional)*
   - `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` *(optional, for OTP reset)*

---

## 3. Frontend Deployment (Vercel)
1. Import the repository in **Vercel** with Root Directory set to `frontend`.
2. Set Environment Variable in Vercel:
   - `VITE_API_BASE_URL=https://<your-render-service>.onrender.com/api`
3. Deploy (`npm run build` → `dist/`).

---

## 4. SQLite-to-PostgreSQL Migration Procedure
1. **Back up** `backend/data/scriptoria.db` before migrating:
   ```powershell
   Copy-Item backend\data\scriptoria.db backend\data\scriptoria.db.backup
   ```
2. Run the non-destructive migration script against your Render External PostgreSQL URL:
   ```powershell
   .\backend\venv\Scripts\python.exe backend\scripts\migrate_sqlite_to_postgres.py --postgres-url "postgresql://..."
   ```
3. Verify row counts in PostgreSQL match your SQLite backup.

---

## 5. File Uploads & Ephemeral Storage Note
Render's default container filesystem is **ephemeral** (restarts/redeploys clear local files).
- Generated PDFs are streamed in-memory (`send_file` / `BytesIO`) and are unaffected.
- Uploaded VFX videos (`VFX_UPLOAD_DIR`) require either a **Render Persistent Disk** mounted at `/var/data` (`VFX_UPLOAD_DIR=/var/data/uploads/vfx`) or external object storage (**Amazon S3** / **Cloudflare R2**) for long-term persistence.

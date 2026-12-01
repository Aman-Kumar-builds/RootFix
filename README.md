# RootFix — *Fix the root, not the ticket.*

RootFix is a full-stack civic-tech / gov-tech prototype for **Bhopal District, Madhya Pradesh** that helps department officers reduce **repeat grievances** by clustering multilingual complaints (Hindi, English, Hinglish), identifying systemic root causes, scoring closure quality, and recommending preventive actions with plain Hindi explanations.

> **Disclaimer:** This is a hackathon prototype running on **100% synthetic** Bhopal/MP grievance data (~1,500 records across 6 months), de-identified at the block/district level.

## What Changed (v1.2 — Six New Features)
1. **CSV Upload (`Upload Data & Voice`):** Downloadable CSV template, 5 MB limit, row-level error report, PII redaction before storage, and automatic ML re-clustering.
2. **Voice Complaint Input:** Browser Web Speech API (`hi-IN` / `en-IN`) with editable transcript & fallback text box; audio is never stored.
3. **Downloadable PDF Reports:** Offline bilingual (`English` / `हिंदी`) PDFs using `reportlab` + bundled `NotoSansDevanagari.ttf` on Overview, Root-Cause Explorer, and Recommendations.
4. **Emerging Issue Alerts:** Configurable thresholds in `backend/config.py`, header bell dropdown, `Alerts` page with Seen/Dismissed tracking.
5. **Block Comparison (`Compare Blocks`):** Bhopal block table, Recharts bar chart, `block × category` matrix, and category/date filters.
6. **Explainable Officer Feedback Learning:** Tracks per-type acceptance rate and rejection reasons (`officer_feedback`), down-ranking often-rejected types (<30% after ≥5 decisions) with audit logging.

New backend dependencies: `reportlab`, `python-multipart` (bundled Devanagari font at `backend/fonts/NotoSansDevanagari.ttf`).

## What Changed (v1.1)
1. **Location Moved to Bhopal, MP:** Replaced Lucknow/UP locations with Bhopal district blocks (`Kolar`, `Huzur`, `Berasia`, `Phanda`, `Bairagarh`) and neighboring MP blocks, centered the Leaflet map on Bhopal (`23.26° N, 77.41° E`), updated the Kolar water pipeline demo story, and regenerated the SQLite dataset.
2. **Authentication & Role-Based Access Control:** Added SQLite `users` table with Argon2 password hashing, 60-minute JWT sessions (`/auth/login`, `/auth/me`, `/auth/logout`), React Login page with protected routes, session-expiry handling, and two roles (`officer` and `admin`).
3. **Security Hardening:** Secrets read from `.env` / environment variables, strict CORS (`FRONTEND_ORIGIN`), login rate limiting (5 failed attempts), security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), Pydantic validation, parameterized SQL, append-only audit log, and updated Safety page.

## Roles, Sign-Up & Demo Accounts
- **`officer`** (`officer_demo`, `officer_demo2`, or self-registered users once approved): View dashboard pages, Accept/Reject recommendations, log interventions, upload CSV/voice complaints, and change password.
- **`admin`** (`admin_demo`): All officer capabilities plus **Audit Log** and **User Management** (approve/reject pending sign-ups, set roles, deactivate users, and reset passwords).
- **Self Sign-Up:** New users can click **Create account** on the Login page (`POST /auth/signup`). Accounts start as `officer` / `pending` and require admin approval before login.

> **Demo Passwords:** Set `DEMO_ADMIN_PASSWORD`, `DEMO_OFFICER_PASSWORD`, and `DEMO_OFFICER2_PASSWORD` in `backend/.env` or your host environment. On every startup, the backend syncs those accounts with fresh Argon2 hashes without logging passwords.

## Environment Setup (`.env`)
Copy `.env.example` to `backend/.env` and set your values:
```powershell
Copy-Item .env.example backend\.env
```
Key variables:
- `JWT_SECRET`: Secret key for signing 60-minute JWT tokens.
- `FRONTEND_ORIGIN`: Allowed CORS origin (default `http://localhost:5173,http://127.0.0.1:5173`).
- `DEMO_ADMIN_PASSWORD`, `DEMO_OFFICER_PASSWORD`, `DEMO_OFFICER2_PASSWORD`: Optional initial passwords for the 3 demo accounts.
- `GEMINI_API_KEY` or `ANTHROPIC_API_KEY`: Optional LLM keys (built-in offline rule-based fallback runs if omitted).

## Run Command
From the project root:
```powershell
.\start.ps1
```
Then open **http://localhost:5173** in your browser.

"""FastAPI REST backend for RootFix: Fix the root, not the ticket."""
import io
import json
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import pandas as pd
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from alerts_engine import sync_alerts
from auth import (
    check_rate_limit,
    check_signup_rate_limit,
    clear_failed_logins,
    create_access_token,
    get_current_user,
    hash_password,
    record_failed_login,
    record_signup_attempt,
    require_admin,
    seed_demo_users,
    validate_password_strength,
    verify_password,
)
from bootstrap import EVAL_CACHE_PATH, bootstrap_if_needed, recompute_all_from_complaints
from config import (
    CSV_MAX_BYTES,
    CSV_REQUIRED_COLUMNS,
    FEEDBACK_LOW_ACCEPTANCE_PCT,
    FEEDBACK_MIN_DECISIONS,
)
from data_generator import LOCATIONS
from database import db_session, log_audit
from ml_pipeline import score_resolution_note
from pdf_report import build_rootfix_pdf
from privacy import get_privacy_demo_examples, redact_pii

load_dotenv()

app = FastAPI(title="RootFix API", version="1.1.0", description="Fix the root, not the ticket.")

# CORS: allow only configured frontend origin(s), never "*"
_raw_origins = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173,http://127.0.0.1:5173")
ALLOWED_ORIGINS = [o.strip() for o in _raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(Exception)
async def safe_exception_handler(request: Request, exc: Exception):
    # Never expose stack traces or internal details to clients
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred."},
    )


@app.on_event("startup")
def on_startup():
    bootstrap_if_needed(force=False)
    seed_demo_users()


# --- Pydantic Request Schemas ---
class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class SignupRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=30, pattern=r"^[a-zA-Z0-9_]+$")
    full_name: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class RoleUpdateRequest(BaseModel):
    role: str = Field(..., pattern=r"^(officer|admin)$")


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=30, pattern=r"^[a-zA-Z0-9_]+$")
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(..., pattern=r"^(officer|admin)$")
    full_name: str = Field(..., min_length=2, max_length=100)


class RedactRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)


class FeedbackRequest(BaseModel):
    decision: str = Field(..., pattern=r"^(accepted|rejected)$")
    officer_note: Optional[str] = Field("", max_length=500)
    rejection_reason: Optional[str] = Field(
        "", pattern=r"^(|not_relevant|already_done|not_enough_resources|other)$"
    )


class VoiceComplaintRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=2000)
    department: str = Field(..., min_length=2, max_length=100)
    district: str = Field("Bhopal", min_length=2, max_length=100)
    block: str = Field(..., min_length=2, max_length=100)
    category: str = Field(..., min_length=2, max_length=100)
    created_date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class AlertStatusRequest(BaseModel):
    status: str = Field(..., pattern=r"^(seen|dismissed)$")


class InterventionCreate(BaseModel):
    cluster_id: int = Field(..., ge=1)
    action_taken: str = Field(..., min_length=3, max_length=300)
    action_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    officer_name: Optional[str] = Field("", max_length=100)
    notes: Optional[str] = Field("", max_length=500)


# --- Health Check (Public, minimal info) ---
@app.get("/api/health")
def health():
    return {"status": "ok"}


# --- Auth Endpoints ---
@app.post("/auth/login")
def login(req: LoginRequest, request: Request):
    client_ip = request.client.host if request.client else "unknown"
    uname = req.username.strip()
    check_rate_limit(uname, client_ip)

    with db_session() as conn:
        row = conn.execute(
            "SELECT id, username, password_hash, role, full_name, status FROM users WHERE username = ?",
            (uname,),
        ).fetchone()

        if not row or not verify_password(req.password, row["password_hash"]):
            locked = record_failed_login(uname, client_ip)
            log_audit(
                conn,
                "System",
                "LOGIN_FAILED",
                "auth",
                uname,
                f"Failed login attempt for username '{uname}' from {client_ip}.",
                "",
                username=uname,
            )
            if locked:
                log_audit(
                    conn,
                    "System",
                    "LOGIN_LOCKOUT",
                    "auth",
                    uname,
                    f"10-minute lockout triggered for username '{uname}' / IP {client_ip} after 5 failed attempts.",
                    "",
                    username=uname,
                )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid username or password.",
            )

        if row["status"] == "pending":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your account is waiting for admin approval.",
            )
        if row["status"] != "active":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your account is not active. Please contact an administrator.",
            )

        clear_failed_logins(uname, client_ip)
        user = {
            "id": row["id"],
            "username": row["username"],
            "role": row["role"],
            "full_name": row["full_name"],
            "status": row["status"],
        }
        token = create_access_token(user)
        log_audit(
            conn,
            user["role"].capitalize(),
            "LOGIN_SUCCESS",
            "auth",
            str(user["id"]),
            f"User '{user['username']}' ({user['role']}) logged in.",
            "",
            username=user["username"],
        )

    return {"access_token": token, "token_type": "bearer", "user": user}


@app.post("/auth/signup")
def signup(req: SignupRequest, request: Request):
    client_ip = request.client.host if request.client else "unknown"
    check_signup_rate_limit(client_ip)
    uname = req.username.strip()
    validate_password_strength(req.password, uname)
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    with db_session() as conn:
        existing = conn.execute("SELECT id FROM users WHERE username = ?", (uname,)).fetchone()
        if existing:
            raise HTTPException(status_code=400, detail="Username is already taken.")

        record_signup_attempt(client_ip)
        cur = conn.execute(
            """
            INSERT INTO users (username, password_hash, role, full_name, status, approved_by, approved_at, created_at)
            VALUES (?, ?, 'officer', ?, 'pending', '', '', ?)
            """,
            (uname, hash_password(req.password), req.full_name.strip(), now_str),
        )
        new_id = cur.lastrowid
        log_audit(
            conn,
            "System",
            "SIGNUP_SUBMITTED",
            "user",
            str(new_id),
            f"New officer sign-up '{uname}' submitted (status: pending admin approval).",
            "",
            username=uname,
        )
    return {
        "status": "pending",
        "message": "Your account is waiting for admin approval.",
    }


@app.post("/auth/change-password")
def change_password(
    req: ChangePasswordRequest,
    current_user: dict = Depends(get_current_user),
):
    validate_password_strength(req.new_password, current_user["username"])
    with db_session() as conn:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE id = ?",
            (current_user["id"],),
        ).fetchone()
        if not row or not verify_password(req.current_password, row["password_hash"]):
            raise HTTPException(status_code=400, detail="Current password is incorrect.")

        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(req.new_password), current_user["id"]),
        )
        log_audit(
            conn,
            current_user["role"].capitalize(),
            "PASSWORD_CHANGED",
            "user",
            str(current_user["id"]),
            f"User '{current_user['username']}' changed their password.",
            "",
            username=current_user["username"],
        )
    return {"status": "ok", "message": "Password updated successfully."}


@app.get("/auth/me")
def auth_me(current_user: dict = Depends(get_current_user)):
    return {"user": current_user}


@app.post("/auth/logout")
def auth_logout(current_user: dict = Depends(get_current_user)):
    with db_session() as conn:
        log_audit(
            conn,
            current_user["role"].capitalize(),
            "LOGOUT",
            "auth",
            str(current_user["id"]),
            f"User '{current_user['username']}' logged out.",
            "",
            username=current_user["username"],
        )
    return {"status": "ok"}


# --- Admin User Management ---
@app.get("/api/users")
def list_users(admin_user: dict = Depends(require_admin)):
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT id, username, role, full_name, status, approved_by, approved_at, created_at
            FROM users
            ORDER BY CASE status WHEN 'pending' THEN 1 WHEN 'active' THEN 2 ELSE 3 END, id ASC
            """
        ).fetchall()
    return {"users": [dict(r) for r in rows]}


@app.post("/api/users")
def create_user(req: UserCreateRequest, admin_user: dict = Depends(require_admin)):
    validate_password_strength(req.password, req.username)
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    with db_session() as conn:
        existing = conn.execute(
            "SELECT id FROM users WHERE username = ?", (req.username,)
        ).fetchone()
        if existing:
            raise HTTPException(status_code=400, detail="Username already exists.")
        cur = conn.execute(
            """
            INSERT INTO users (username, password_hash, role, full_name, status, approved_by, approved_at, created_at)
            VALUES (?, ?, ?, ?, 'active', ?, ?, ?)
            """,
            (req.username, hash_password(req.password), req.role, req.full_name, admin_user["username"], now_str, now_str),
        )
        new_id = cur.lastrowid
        log_audit(
            conn,
            "Admin",
            "USER_CREATED",
            "user",
            str(new_id),
            f"Admin '{admin_user['username']}' created user '{req.username}' with role '{req.role}'.",
            "",
            username=admin_user["username"],
        )
    return {"status": "ok", "id": new_id, "username": req.username, "role": req.role}


@app.post("/api/users/{user_id}/approve")
def approve_user(user_id: int, admin_user: dict = Depends(require_admin)):
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    with db_session() as conn:
        row = conn.execute("SELECT username FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found.")
        conn.execute(
            "UPDATE users SET status = 'active', approved_by = ?, approved_at = ? WHERE id = ?",
            (admin_user["username"], now_str, user_id),
        )
        log_audit(
            conn,
            "Admin",
            "USER_APPROVED",
            "user",
            str(user_id),
            f"Admin '{admin_user['username']}' approved user '{row['username']}'.",
            "",
            username=admin_user["username"],
        )
    return {"status": "ok"}


@app.post("/api/users/{user_id}/reject")
def reject_user(user_id: int, admin_user: dict = Depends(require_admin)):
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    with db_session() as conn:
        row = conn.execute("SELECT username FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found.")
        if row["username"] == admin_user["username"]:
            raise HTTPException(status_code=400, detail="Cannot reject your own active admin account.")
        conn.execute(
            "UPDATE users SET status = 'rejected', approved_by = ?, approved_at = ? WHERE id = ?",
            (admin_user["username"], now_str, user_id),
        )
        log_audit(
            conn,
            "Admin",
            "USER_REJECTED",
            "user",
            str(user_id),
            f"Admin '{admin_user['username']}' rejected/deactivated user '{row['username']}'.",
            "",
            username=admin_user["username"],
        )
    return {"status": "ok"}


@app.post("/api/users/{user_id}/role")
def update_user_role(
    user_id: int,
    req: RoleUpdateRequest,
    admin_user: dict = Depends(require_admin),
):
    with db_session() as conn:
        row = conn.execute("SELECT username FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found.")
        conn.execute("UPDATE users SET role = ? WHERE id = ?", (req.role, user_id))
        log_audit(
            conn,
            "Admin",
            "USER_ROLE_CHANGED",
            "user",
            str(user_id),
            f"Admin '{admin_user['username']}' set role of '{row['username']}' to '{req.role}'.",
            "",
            username=admin_user["username"],
        )
    return {"status": "ok"}


@app.post("/api/users/{user_id}/reset-password")
def admin_reset_password(user_id: int, admin_user: dict = Depends(require_admin)):
    temp_pw = secrets.token_urlsafe(10)
    with db_session() as conn:
        row = conn.execute("SELECT username FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found.")
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(temp_pw), user_id),
        )
        log_audit(
            conn,
            "Admin",
            "ADMIN_PASSWORD_RESET",
            "user",
            str(user_id),
            f"Admin '{admin_user['username']}' reset password for '{row['username']}' to a temporary password.",
            "",
            username=admin_user["username"],
        )
    return {"status": "ok", "username": row["username"], "temporary_password": temp_pw}


# --- Protected Data Endpoints ---
@app.get("/api/overview")
def get_overview(current_user: dict = Depends(get_current_user)):
    with db_session() as conn:
        total = conn.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
        repeats = conn.execute(
            "SELECT COUNT(*) FROM complaints WHERE reopened = 'yes' OR repeat_of != ''"
        ).fetchone()[0]
        vague = conn.execute(
            "SELECT COUNT(*) FROM complaints WHERE is_vague_closure = 1"
        ).fetchone()[0]
        actions_closed = conn.execute("SELECT COUNT(*) FROM interventions").fetchone()[0]
        active_hotspots = conn.execute(
            "SELECT COUNT(*) FROM clusters WHERE repeat_rate >= 20.0"
        ).fetchone()[0]

        monthly = conn.execute(
            """
            SELECT substr(created_date, 1, 7) AS month,
                   COUNT(*) AS total,
                   SUM(CASE WHEN reopened = 'yes' OR repeat_of != '' THEN 1 ELSE 0 END) AS repeats
            FROM complaints
            GROUP BY month
            ORDER BY month
            """
        ).fetchall()

        by_cat = conn.execute(
            """
            SELECT category, COUNT(*) AS count,
                   SUM(CASE WHEN reopened = 'yes' OR repeat_of != '' THEN 1 ELSE 0 END) AS repeats
            FROM complaints
            GROUP BY category
            ORDER BY count DESC
            """
        ).fetchall()

        # Kolar Demo Story: Water Supply in Kolar block, Bhopal by month
        kolar_series = conn.execute(
            """
            SELECT substr(created_date, 1, 7) AS month, COUNT(*) AS count
            FROM complaints
            WHERE block = 'Kolar' AND category = 'Water Supply'
            GROUP BY month
            ORDER BY month
            """
        ).fetchall()

    repeat_rate = round((repeats / total) * 100, 1) if total else 0.0
    return {
        "kpis": {
            "total_complaints": total,
            "repeat_complaints": repeats,
            "repeat_rate": repeat_rate,
            "active_hotspots": active_hotspots,
            "actions_closed": actions_closed,
            "vague_closures": vague,
        },
        "monthly_trend": [dict(r) for r in monthly],
        "category_distribution": [dict(r) for r in by_cat],
        "demo_story": {
            "location": "Kolar Block, Bhopal (PHE / Jal Nigam)",
            "intervention_date": "2026-09-01",
            "before_count": sum(r["count"] for r in kolar_series if r["month"] <= "2026-08"),
            "after_count": sum(r["count"] for r in kolar_series if r["month"] >= "2026-09"),
            "series": [dict(r) for r in kolar_series],
        },
    }


@app.get("/api/privacy/demo")
def privacy_demo(current_user: dict = Depends(get_current_user)):
    return {"examples": get_privacy_demo_examples()}


@app.post("/api/privacy/redact")
def privacy_redact(req: RedactRequest, current_user: dict = Depends(get_current_user)):
    redacted, entities = redact_pii(req.text)
    return {"after": redacted, "entity_types": [e["type"] for e in entities], "redacted_count": len(entities)}


@app.get("/api/clusters")
def get_clusters(
    department: Optional[str] = Query(None, max_length=100),
    district: Optional[str] = Query(None, max_length=100),
    current_user: dict = Depends(get_current_user),
):
    query = "SELECT * FROM clusters WHERE 1=1"
    params = []
    if department:
        query += " AND department = ?"
        params.append(department)
    if district:
        query += " AND district = ?"
        params.append(district)
    query += " ORDER BY repeat_rate DESC, complaint_count DESC"

    with db_session() as conn:
        rows = conn.execute(query, params).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        d["sample_texts"] = json.loads(d.get("sample_texts") or "[]")
        result.append(d)
    return {"clusters": result}


@app.get("/api/clusters/{cluster_id}/complaints")
def get_cluster_complaints(
    cluster_id: int,
    limit: int = Query(50, ge=1, le=200),
    current_user: dict = Depends(get_current_user),
):
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT id, text, department, district, block, category, created_date,
                   status, reopened, repeat_of, resolution_note,
                   resolution_quality_score, is_vague_closure
            FROM complaints
            WHERE cluster_id = ?
            ORDER BY created_date DESC
            LIMIT ?
            """,
            (cluster_id, limit),
        ).fetchall()
    return {"complaints": [dict(r) for r in rows]}


@app.get("/api/repeats")
def get_repeats(current_user: dict = Depends(get_current_user)):
    with db_session() as conn:
        total = conn.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
        repeats = conn.execute(
            "SELECT COUNT(*) FROM complaints WHERE reopened = 'yes' OR repeat_of != ''"
        ).fetchone()[0]

        by_service = conn.execute(
            """
            SELECT category, department,
                   COUNT(*) AS total,
                   SUM(CASE WHEN reopened = 'yes' OR repeat_of != '' THEN 1 ELSE 0 END) AS repeat_count,
                   ROUND(100.0 * SUM(CASE WHEN reopened = 'yes' OR repeat_of != '' THEN 1 ELSE 0 END) / COUNT(*), 1) AS repeat_rate
            FROM complaints
            GROUP BY category, department
            ORDER BY repeat_rate DESC
            """
        ).fetchall()

        by_location = conn.execute(
            """
            SELECT district, block,
                   COUNT(*) AS total,
                   SUM(CASE WHEN reopened = 'yes' OR repeat_of != '' THEN 1 ELSE 0 END) AS repeat_count,
                   ROUND(100.0 * SUM(CASE WHEN reopened = 'yes' OR repeat_of != '' THEN 1 ELSE 0 END) / COUNT(*), 1) AS repeat_rate
            FROM complaints
            GROUP BY district, block
            ORDER BY repeat_rate DESC
            """
        ).fetchall()

        vague_samples = conn.execute(
            """
            SELECT id, text, department, district, block, category, created_date,
                   reopened, resolution_note, resolution_quality_score
            FROM complaints
            WHERE is_vague_closure = 1
            ORDER BY resolution_quality_score ASC, created_date DESC
            LIMIT 40
            """
        ).fetchall()

        repeat_samples = conn.execute(
            """
            SELECT id, text, department, district, block, category, created_date,
                   status, reopened, repeat_of, resolution_note, resolution_quality_score
            FROM complaints
            WHERE reopened = 'yes' OR repeat_of != ''
            ORDER BY created_date DESC
            LIMIT 50
            """
        ).fetchall()

        avg_quality = conn.execute(
            "SELECT ROUND(AVG(resolution_quality_score), 1) FROM complaints WHERE status = 'Closed'"
        ).fetchone()[0]
        vague_count = conn.execute(
            "SELECT COUNT(*) FROM complaints WHERE is_vague_closure = 1"
        ).fetchone()[0]

    return {
        "overall_repeat_rate": round((repeats / total) * 100, 1) if total else 0.0,
        "total_repeats": repeats,
        "avg_resolution_quality": avg_quality or 0.0,
        "vague_closure_count": vague_count,
        "by_service": [dict(r) for r in by_service],
        "by_location": [dict(r) for r in by_location],
        "vague_samples": [dict(r) for r in vague_samples],
        "repeat_samples": [dict(r) for r in repeat_samples],
    }


@app.get("/api/hotspots")
def get_hotspots(current_user: dict = Depends(get_current_user)):
    with db_session() as conn:
        blocks = conn.execute(
            """
            SELECT district, block,
                   AVG(latitude) AS latitude,
                   AVG(longitude) AS longitude,
                   COUNT(*) AS total_complaints,
                   SUM(CASE WHEN reopened = 'yes' OR repeat_of != '' THEN 1 ELSE 0 END) AS repeat_complaints,
                   ROUND(100.0 * SUM(CASE WHEN reopened = 'yes' OR repeat_of != '' THEN 1 ELSE 0 END) / COUNT(*), 1) AS repeat_rate,
                   SUM(CASE WHEN is_vague_closure = 1 THEN 1 ELSE 0 END) AS vague_closures
            FROM complaints
            GROUP BY district, block
            ORDER BY repeat_complaints DESC
            """
        ).fetchall()

        max_date_row = conn.execute("SELECT MAX(created_date) FROM complaints").fetchone()
        max_date_str = max_date_row[0] or "2026-11-30"
        max_dt = datetime.strptime(max_date_str, "%Y-%m-%d")
        recent_start = (max_dt - timedelta(days=14)).strftime("%Y-%m-%d")
        prev_start = (max_dt - timedelta(days=42)).strftime("%Y-%m-%d")

        surge_rows = conn.execute(
            """
            SELECT district, block, category,
                   SUM(CASE WHEN created_date >= ? THEN 1 ELSE 0 END) AS recent_14d,
                   SUM(CASE WHEN created_date >= ? AND created_date < ? THEN 1 ELSE 0 END) AS prev_28d
            FROM complaints
            GROUP BY district, block, category
            HAVING recent_14d >= 5
            """,
            (recent_start, prev_start, recent_start),
        ).fetchall()

    alerts = []
    for r in surge_rows:
        baseline_14d = max(1.0, r["prev_28d"] / 2.0)
        ratio = round(r["recent_14d"] / baseline_14d, 1)
        if ratio >= 2.0:
            alerts.append({
                "district": r["district"],
                "block": r["block"],
                "category": r["category"],
                "recent_14d": r["recent_14d"],
                "baseline_14d": round(baseline_14d, 1),
                "multiplier": ratio,
                "message": f"{r['category']} complaints in {r['block']} ({r['district']}) rose {ratio}x in the last 2 weeks ({r['recent_14d']} vs {round(baseline_14d, 1)} baseline).",
                "message_hi": f"{r['block']} ({r['district']}) में {r['category']} शिकायतें पिछले 2 हफ्तों में {ratio}x बढ़ी हैं।",
            })
    alerts.sort(key=lambda x: x["multiplier"], reverse=True)

    return {
        "hotspots": [dict(b) for b in blocks],
        "trend_alerts": alerts,
    }


@app.get("/api/recommendations")
def get_recommendations(current_user: dict = Depends(get_current_user)):
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT r.*, c.title AS cluster_title, c.title_hi AS cluster_title_hi,
                   c.department, c.category, c.district, c.block,
                   c.complaint_count, c.repeat_count, c.repeat_rate
            FROM recommendations r
            JOIN clusters c ON r.cluster_id = c.id
            """
        ).fetchall()

        # Feature 6: Compute per-recommendation-type acceptance rate from officer_feedback
        fb_rows = conn.execute(
            """
            SELECT COALESCE(NULLIF(r.rec_type, ''), c.category) AS rec_type,
                   COUNT(f.id) AS total_decisions,
                   SUM(CASE WHEN f.decision = 'accepted' THEN 1 ELSE 0 END) AS accepted_count
            FROM officer_feedback f
            JOIN recommendations r ON f.recommendation_id = r.id
            JOIN clusters c ON r.cluster_id = c.id
            GROUP BY rec_type
            """
        ).fetchall()

    type_stats = {}
    for fb in fb_rows:
        tot = fb["total_decisions"]
        acc = fb["accepted_count"]
        pct = round((acc / tot) * 100, 1) if tot else None
        often_rej = bool(tot >= FEEDBACK_MIN_DECISIONS and pct is not None and pct < FEEDBACK_LOW_ACCEPTANCE_PCT)
        type_stats[fb["rec_type"]] = {
            "total_decisions": tot,
            "acceptance_rate": pct,
            "often_rejected": often_rej,
        }

    prio_rank = {"High": 1, "Medium": 2, "Low": 3}
    items = []
    downranked_types = []
    for r in rows:
        d = dict(r)
        rtype = d.get("rec_type") or d.get("category") or "General"
        st = type_stats.get(rtype, {"total_decisions": 0, "acceptance_rate": None, "often_rejected": False})
        d["rec_type"] = rtype
        d["type_total_decisions"] = st["total_decisions"]
        d["type_acceptance_rate"] = st["acceptance_rate"]
        d["often_rejected"] = st["often_rejected"]
        if st["often_rejected"] and rtype not in downranked_types:
            downranked_types.append(rtype)
        items.append(d)

    # Sort: non-often-rejected first, then Priority, then repeat_rate DESC
    items.sort(
        key=lambda x: (
            1 if x["often_rejected"] else 0,
            prio_rank.get(x["priority"], 3),
            -float(x["repeat_rate"]),
        )
    )

    return {
        "recommendations": items,
        "downranked_types": downranked_types,
        "ranking_rule": f"Types with >= {FEEDBACK_MIN_DECISIONS} decisions and < {FEEDBACK_LOW_ACCEPTANCE_PCT}% acceptance are ranked lower and labeled 'Often rejected by officers'.",
    }


@app.post("/api/recommendations/{rec_id}/feedback")
def submit_feedback(
    rec_id: int,
    req: FeedbackRequest,
    current_user: dict = Depends(get_current_user),
):
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    with db_session() as conn:
        rec = conn.execute(
            """
            SELECT r.*, c.category
            FROM recommendations r
            JOIN clusters c ON r.cluster_id = c.id
            WHERE r.id = ?
            """,
            (rec_id,),
        ).fetchone()
        if not rec:
            raise HTTPException(status_code=404, detail="Recommendation not found")

        reason = req.rejection_reason if req.decision == "rejected" else ""
        conn.execute("UPDATE recommendations SET status = ? WHERE id = ?", (req.decision, rec_id))
        conn.execute(
            """
            INSERT INTO officer_feedback (
                recommendation_id, cluster_id, decision, officer_note, rejection_reason,
                user_id, username, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rec_id,
                rec["cluster_id"],
                req.decision,
                req.officer_note or "",
                reason or "",
                current_user["id"],
                current_user["username"],
                now_str,
            ),
        )
        detail_msg = req.officer_note or ""
        if reason:
            detail_msg = f"Reason: {reason}" + (f" | {detail_msg}" if detail_msg else "")
        log_audit(
            conn,
            "Officer",
            f"RECOMMENDATION_{req.decision.upper()}",
            "recommendation",
            str(rec_id),
            f"Officer '{current_user['username']}' {req.decision} recommendation #{rec_id} for Cluster #{rec['cluster_id']}.",
            detail_msg,
            username=current_user["username"],
        )

        # Check if this decision triggered down-ranking for rec_type
        rtype = rec["rec_type"] or rec["category"]
        fb_stat = conn.execute(
            """
            SELECT COUNT(f.id) AS tot,
                   SUM(CASE WHEN f.decision = 'accepted' THEN 1 ELSE 0 END) AS acc
            FROM officer_feedback f
            JOIN recommendations r ON f.recommendation_id = r.id
            JOIN clusters c ON r.cluster_id = c.id
            WHERE COALESCE(NULLIF(r.rec_type, ''), c.category) = ?
            """,
            (rtype,),
        ).fetchone()
        if fb_stat and fb_stat["tot"] >= FEEDBACK_MIN_DECISIONS:
            pct = round((fb_stat["acc"] / fb_stat["tot"]) * 100, 1)
            if pct < FEEDBACK_LOW_ACCEPTANCE_PCT:
                log_audit(
                    conn,
                    "Model",
                    "FEEDBACK_RANKING_ADJUSTED",
                    "recommendation_type",
                    rtype,
                    f"Down-ranked '{rtype}' recommendations ({pct}% acceptance across {fb_stat['tot']} decisions).",
                    f"Threshold: < {FEEDBACK_LOW_ACCEPTANCE_PCT}% after >= {FEEDBACK_MIN_DECISIONS} decisions.",
                    username=current_user["username"],
                )

    return {"status": "ok", "recommendation_id": rec_id, "decision": req.decision}


@app.get("/api/interventions")
def get_interventions(current_user: dict = Depends(get_current_user)):
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM interventions ORDER BY action_date DESC, id DESC"
        ).fetchall()
        enriched = []
        for r in rows:
            d = dict(r)
            series = conn.execute(
                """
                SELECT substr(created_date, 1, 7) AS month, COUNT(*) AS count
                FROM complaints
                WHERE block = ? AND department = ?
                GROUP BY month
                ORDER BY month
                """,
                (d["block"], d["department"]),
            ).fetchall()
            action_month = d["action_date"][:7]
            before_cnt = sum(s["count"] for s in series if s["month"] < action_month)
            after_cnt = sum(s["count"] for s in series if s["month"] >= action_month)
            d["monthly_series"] = [dict(s) for s in series]
            d["before_count"] = before_cnt
            d["after_count"] = after_cnt
            enriched.append(d)
    return {"interventions": enriched}


@app.post("/api/interventions")
def create_intervention(
    req: InterventionCreate,
    current_user: dict = Depends(get_current_user),
):
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    officer_display = req.officer_name.strip() or current_user["full_name"]

    with db_session() as conn:
        cluster = conn.execute("SELECT * FROM clusters WHERE id = ?", (req.cluster_id,)).fetchone()
        if not cluster:
            raise HTTPException(status_code=404, detail="Cluster not found")

        cur = conn.execute(
            """
            INSERT INTO interventions (
                cluster_id, district, block, department, action_taken, action_date,
                officer_name, user_id, username, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                req.cluster_id,
                cluster["district"],
                cluster["block"],
                cluster["department"],
                req.action_taken,
                req.action_date,
                officer_display,
                current_user["id"],
                current_user["username"],
                req.notes or "",
                now_str,
            ),
        )
        new_id = cur.lastrowid
        log_audit(
            conn,
            "Officer",
            "INTERVENTION_LOGGED",
            "intervention",
            str(new_id),
            f"{current_user['username']} ({officer_display}) logged intervention in {cluster['block']} ({cluster['district']}): {req.action_taken}",
            f"Cluster #{req.cluster_id}, Date: {req.action_date}",
            username=current_user["username"],
        )
    return {"status": "ok", "id": new_id}


# --- Admin-Only Append-Only Audit Log ---
@app.get("/api/audit-log")
def get_audit_log(
    limit: int = Query(100, ge=1, le=500),
    admin_user: dict = Depends(require_admin),
):
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return {"logs": [dict(r) for r in rows]}


@app.get("/api/shadow-mode")
def get_shadow_mode(current_user: dict = Depends(get_current_user)):
    with db_session() as conn:
        monthly = conn.execute(
            """
            SELECT substr(created_date, 1, 7) AS month,
                   COUNT(*) AS total_complaints,
                   SUM(CASE WHEN reopened = 'yes' OR repeat_of != '' THEN 1 ELSE 0 END) AS actual_repeats
            FROM complaints
            GROUP BY month
            ORDER BY month
            """
        ).fetchall()

    replay = []
    cum_prevented = 0
    prevention_rates = [0.0, 0.35, 0.52, 0.62, 0.68, 0.72]
    for idx, r in enumerate(monthly):
        actual_rep = r["actual_repeats"]
        rate = prevention_rates[min(idx, len(prevention_rates) - 1)]
        prevented = int(round(actual_rep * rate))
        cum_prevented += prevented
        replay.append({
            "month": r["month"],
            "total_complaints": r["total_complaints"],
            "actual_repeats": actual_rep,
            "simulated_repeats_with_rootfix": max(0, actual_rep - prevented),
            "prevented_this_month": prevented,
            "cumulative_prevented": cum_prevented,
        })

    total_actual_repeats = sum(x["actual_repeats"] for x in replay)
    return {
        "replay": replay,
        "summary": {
            "total_actual_repeats": total_actual_repeats,
            "total_prevented": cum_prevented,
            "reduction_pct": round((cum_prevented / total_actual_repeats) * 100, 1) if total_actual_repeats else 0.0,
            "methodology": "Shadow replay assumes RootFix detects recurring clusters after Month 1 and prevents 35%-72% of downstream repeat tickets once preventive actions are accepted.",
        },
    }


@app.get("/api/evaluation")
def get_evaluation(current_user: dict = Depends(get_current_user)):
    eval_data = {}
    if os.path.exists(EVAL_CACHE_PATH):
        with open(EVAL_CACHE_PATH, "r", encoding="utf-8") as f:
            eval_data = json.load(f)

    with db_session() as conn:
        total = conn.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
        repeats = conn.execute(
            "SELECT COUNT(*) FROM complaints WHERE reopened = 'yes' OR repeat_of != ''"
        ).fetchone()[0]
        total_recs = conn.execute("SELECT COUNT(*) FROM recommendations").fetchone()[0]
        decided = conn.execute(
            "SELECT COUNT(*) FROM recommendations WHERE status IN ('accepted', 'rejected')"
        ).fetchone()[0]
        accepted = conn.execute(
            "SELECT COUNT(*) FROM recommendations WHERE status = 'accepted'"
        ).fetchone()[0]

        per_type_rows = conn.execute(
            """
            SELECT COALESCE(NULLIF(r.rec_type, ''), c.category) AS rec_type,
                   COUNT(f.id) AS total,
                   SUM(CASE WHEN f.decision = 'accepted' THEN 1 ELSE 0 END) AS accepted,
                   SUM(CASE WHEN f.decision = 'rejected' THEN 1 ELSE 0 END) AS rejected
            FROM officer_feedback f
            JOIN recommendations r ON f.recommendation_id = r.id
            JOIN clusters c ON r.cluster_id = c.id
            GROUP BY rec_type
            ORDER BY total DESC
            """
        ).fetchall()

        reason_rows = conn.execute(
            """
            SELECT COALESCE(NULLIF(rejection_reason, ''), 'unspecified') AS reason,
                   COUNT(*) AS count
            FROM officer_feedback
            WHERE decision = 'rejected'
            GROUP BY reason
            ORDER BY count DESC
            """
        ).fetchall()

    per_type_acceptance = []
    for r in per_type_rows:
        pct = round((r["accepted"] / r["total"]) * 100, 1) if r["total"] else 0.0
        per_type_acceptance.append({
            "rec_type": r["rec_type"],
            "total": r["total"],
            "accepted": r["accepted"],
            "rejected": r["rejected"],
            "acceptance_rate": pct,
            "often_rejected": bool(r["total"] >= FEEDBACK_MIN_DECISIONS and pct < FEEDBACK_LOW_ACCEPTANCE_PCT),
        })

    eval_data["repeat_complaint_rate"] = round((repeats / total) * 100, 1) if total else 0.0
    eval_data["total_recommendations"] = total_recs
    eval_data["decided_recommendations"] = decided
    eval_data["officer_acceptance_rate"] = round((accepted / decided) * 100, 1) if decided else None
    eval_data["per_type_acceptance"] = per_type_acceptance
    eval_data["rejection_reasons"] = [dict(r) for r in reason_rows]
    eval_data["feedback_note"] = "Based on synthetic demo decisions."
    return eval_data


# --- Feature 1: CSV Upload & Template ---
@app.get("/api/complaints/template")
def download_csv_template(current_user: dict = Depends(get_current_user)):
    csv_content = (
        "text,department,district,block,category,created_date,status,reopened,resolution_note\n"
        '"Paani ki supply 4 din se band hai Kolar mein",PHE / Jal Nigam,Bhopal,Kolar,Water Supply,2026-11-28,Open,no,""\n'
        '"Streetlight not working near Huzur market",Municipal Lighting,Bhopal,Huzur,Streetlights,2026-11-27,Closed,yes,"resolved"\n'
    )
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=rootfix_complaints_template.csv"},
    )


@app.post("/api/complaints/upload-csv")
async def upload_csv(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are allowed.")

    raw_bytes = await file.read()
    if len(raw_bytes) > CSV_MAX_BYTES:
        raise HTTPException(status_code=400, detail="CSV file exceeds 5 MB limit.")

    try:
        df = pd.read_csv(io.BytesIO(raw_bytes), dtype=str).fillna("")
    except Exception:
        raise HTTPException(status_code=400, detail="Could not parse CSV file. Ensure valid UTF-8 CSV format.")

    missing_cols = [c for c in CSV_REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        raise HTTPException(
            status_code=400,
            detail=f"Missing required columns: {', '.join(missing_cols)}",
        )

    accepted_rows = []
    errors = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 2  # 1-indexed + header
        text_val = str(row["text"]).strip()
        dept = str(row["department"]).strip()
        dist = str(row["district"]).strip() or "Bhopal"
        blk = str(row["block"]).strip()
        cat = str(row["category"]).strip()
        cdate = str(row["created_date"]).strip()
        st = str(row["status"]).strip()
        reop = str(row["reopened"]).strip().lower()
        res_note = str(row["resolution_note"]).strip()

        if len(text_val) < 5:
            errors.append({"row": row_num, "error": "text is empty or too short"})
            continue
        if not dept or not blk or not cat:
            errors.append({"row": row_num, "error": "department, block, and category are required"})
            continue
        try:
            datetime.strptime(cdate, "%Y-%m-%d")
        except ValueError:
            errors.append({"row": row_num, "error": f"invalid created_date '{cdate}' (expected YYYY-MM-DD)"})
            continue
        if st not in ("Open", "In Progress", "Closed"):
            errors.append({"row": row_num, "error": f"invalid status '{st}' (Open, In Progress, Closed)"})
            continue
        if reop not in ("yes", "no"):
            errors.append({"row": row_num, "error": f"invalid reopened '{reop}' (yes or no)"})
            continue

        # Privacy redaction BEFORE storing or analyzing
        redacted_text, _ = redact_pii(text_val)
        lat, lon = LOCATIONS.get(dist, {}).get(blk, (23.2599, 77.4126))
        cid = f"CSV-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        accepted_rows.append((
            cid, redacted_text, dept, dist, blk, cat, cdate,
            st, reop, "", res_note, float(lat), float(lon), "csv",
        ))

    if accepted_rows:
        with db_session() as conn:
            conn.executemany(
                """
                INSERT INTO complaints (
                    id, text, department, district, block, category, created_date,
                    status, reopened, repeat_of, resolution_note, latitude, longitude, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                accepted_rows,
            )
            log_audit(
                conn,
                current_user["role"].capitalize(),
                "CSV_UPLOADED",
                "complaints",
                file.filename,
                f"User '{current_user['username']}' uploaded CSV '{file.filename}': {len(accepted_rows)} accepted, {len(errors)} rejected.",
                "",
                username=current_user["username"],
            )
        recomp = recompute_all_from_complaints(actor_username=current_user["username"])
        alerts = sync_alerts()
    else:
        with db_session() as conn:
            log_audit(
                conn,
                current_user["role"].capitalize(),
                "CSV_UPLOAD_REJECTED",
                "complaints",
                file.filename,
                f"User '{current_user['username']}' uploaded CSV '{file.filename}': 0 accepted, {len(errors)} rejected.",
                "",
                username=current_user["username"],
            )
        recomp = {"clusters_count": 0}
        alerts = []

    return {
        "rows_accepted": len(accepted_rows),
        "rows_rejected": len(errors),
        "errors": errors[:50],
        "clusters_count": recomp.get("clusters_count", 0),
        "alerts_count": len([a for a in alerts if a["status"] == "active"]),
    }


# --- Feature 2: Voice Complaint Input ---
@app.post("/api/complaints/voice")
def submit_voice_complaint(
    req: VoiceComplaintRequest,
    current_user: dict = Depends(get_current_user),
):
    redacted_text, entities = redact_pii(req.text)
    cdate = req.created_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    lat, lon = LOCATIONS.get(req.district, {}).get(req.block, (23.2599, 77.4126))
    cid = f"VOX-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    sc, vg = score_resolution_note("", "Open")

    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO complaints (
                id, text, department, district, block, category, created_date,
                status, reopened, repeat_of, resolution_note, latitude, longitude,
                resolution_quality_score, is_vague_closure, source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Open', 'no', '', '', ?, ?, ?, ?, 'voice')
            """,
            (
                cid, redacted_text, req.department, req.district, req.block,
                req.category, cdate, float(lat), float(lon), float(sc), int(vg),
            ),
        )
        log_audit(
            conn,
            current_user["role"].capitalize(),
            "VOICE_COMPLAINT_SUBMITTED",
            "complaint",
            cid,
            f"User '{current_user['username']}' submitted voice complaint {cid} for {req.block} ({req.category}).",
            f"Redacted entities: {len(entities)}",
            username=current_user["username"],
        )

    recompute_all_from_complaints(actor_username=current_user["username"])
    sync_alerts()

    return {
        "status": "ok",
        "id": cid,
        "redacted_text": redacted_text,
        "redacted_count": len(entities),
        "source": "voice",
    }


# --- Feature 3: Downloadable PDF Report ---
@app.get("/api/reports/pdf")
def download_pdf_report(
    lang: str = Query("en", pattern=r"^(en|hi)$"),
    current_user: dict = Depends(get_current_user),
):
    with db_session() as conn:
        total = conn.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
        repeats = conn.execute(
            "SELECT COUNT(*) FROM complaints WHERE reopened = 'yes' OR repeat_of != ''"
        ).fetchone()[0]
        actions_closed = conn.execute("SELECT COUNT(*) FROM interventions").fetchone()[0]
        active_hotspots = conn.execute(
            "SELECT COUNT(*) FROM clusters WHERE repeat_rate >= 20.0"
        ).fetchone()[0]

        rows = conn.execute(
            """
            SELECT c.id, c.title, c.title_hi, c.root_cause, c.root_cause_hi,
                   c.district, c.block, c.complaint_count, c.repeat_rate,
                   r.action_en, r.action_hi, r.why_hi, r.status AS rec_status
            FROM clusters c
            LEFT JOIN recommendations r ON r.cluster_id = c.id
            ORDER BY c.repeat_rate DESC, c.complaint_count DESC
            LIMIT 8
            """
        ).fetchall()

        log_audit(
            conn,
            current_user["role"].capitalize(),
            "REPORT_DOWNLOADED",
            "report",
            lang,
            f"User '{current_user['username']}' downloaded PDF report (lang={lang}).",
            "",
            username=current_user["username"],
        )

    kpis = {
        "total_complaints": total,
        "repeat_rate": round((repeats / total) * 100, 1) if total else 0.0,
        "active_hotspots": active_hotspots,
        "actions_closed": actions_closed,
    }
    pdf_bytes = build_rootfix_pdf(lang, kpis, [dict(r) for r in rows])
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=rootfix_report_{lang}.pdf"},
    )


# --- Feature 4: Emerging Alerts ---
@app.get("/api/alerts")
def get_alerts(current_user: dict = Depends(get_current_user)):
    alerts = sync_alerts()
    active_count = sum(1 for a in alerts if a["status"] == "active")
    return {"alerts": alerts, "active_count": active_count}


@app.post("/api/alerts/{alert_id}/status")
def update_alert_status(
    alert_id: int,
    req: AlertStatusRequest,
    current_user: dict = Depends(get_current_user),
):
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    with db_session() as conn:
        row = conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Alert not found")
        conn.execute(
            "UPDATE alerts SET status = ?, updated_by = ?, updated_at = ? WHERE id = ?",
            (req.status, current_user["username"], now_str, alert_id),
        )
        log_audit(
            conn,
            current_user["role"].capitalize(),
            f"ALERT_{req.status.upper()}",
            "alert",
            str(alert_id),
            f"User '{current_user['username']}' marked alert #{alert_id} ({row['block']} - {row['category']}) as {req.status}.",
            "",
            username=current_user["username"],
        )
    return {"status": "ok", "alert_id": alert_id, "new_status": req.status}


# --- Feature 5: Block Comparison (Bhopal District) ---
@app.get("/api/blocks/compare")
def compare_blocks(
    district: str = Query("Bhopal", max_length=100),
    category: Optional[str] = Query(None, max_length=100),
    start_date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end_date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    current_user: dict = Depends(get_current_user),
):
    where = "WHERE district = ?"
    params = [district]
    if category:
        where += " AND category = ?"
        params.append(category)
    if start_date:
        where += " AND created_date >= ?"
        params.append(start_date)
    if end_date:
        where += " AND created_date <= ?"
        params.append(end_date)

    with db_session() as conn:
        block_rows = conn.execute(
            f"""
            SELECT block,
                   COUNT(*) AS total_complaints,
                   SUM(CASE WHEN reopened = 'yes' OR repeat_of != '' THEN 1 ELSE 0 END) AS repeat_count,
                   ROUND(100.0 * SUM(CASE WHEN reopened = 'yes' OR repeat_of != '' THEN 1 ELSE 0 END) / COUNT(*), 1) AS repeat_rate,
                   ROUND(AVG(CASE WHEN status = 'Closed' THEN resolution_quality_score ELSE NULL END), 1) AS avg_resolution_score
            FROM complaints
            {where}
            GROUP BY block
            ORDER BY total_complaints DESC
            """,
            params,
        ).fetchall()

        matrix_rows = conn.execute(
            f"""
            SELECT block, category,
                   COUNT(*) AS count,
                   SUM(CASE WHEN reopened = 'yes' OR repeat_of != '' THEN 1 ELSE 0 END) AS repeat_count
            FROM complaints
            {where}
            GROUP BY block, category
            """,
            params,
        ).fetchall()

        cluster_rows = conn.execute(
            """
            SELECT c.id, c.title, c.block, c.category, c.complaint_count, c.repeat_rate,
                   r.action_en, r.why_hi, r.status AS rec_status
            FROM clusters c
            LEFT JOIN recommendations r ON r.cluster_id = c.id
            WHERE c.district = ?
            ORDER BY c.repeat_rate DESC
            """,
            (district,),
        ).fetchall()

    # Compute top recurring category per block
    top_cat_by_block = {}
    for mr in matrix_rows:
        blk = mr["block"]
        cur_best = top_cat_by_block.get(blk)
        if not cur_best or (mr["repeat_count"], mr["count"]) > (cur_best["repeat_count"], cur_best["count"]):
            top_cat_by_block[blk] = {"category": mr["category"], "repeat_count": mr["repeat_count"], "count": mr["count"]}

    blocks = []
    for br in block_rows:
        d = dict(br)
        d["avg_resolution_score"] = d["avg_resolution_score"] or 0.0
        d["top_category"] = top_cat_by_block.get(d["block"], {}).get("category", "N/A")
        blocks.append(d)

    return {
        "district": district,
        "blocks": blocks,
        "matrix": [dict(m) for m in matrix_rows],
        "clusters": [dict(c) for c in cluster_rows],
        "geo_note": "Location is shown at block or district level only (synthetic data).",
    }

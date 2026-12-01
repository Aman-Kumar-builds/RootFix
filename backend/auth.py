"""Authentication, JWT, role-based access control, and login rate limiting for RootFix."""
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext

from database import db_session, log_audit

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)

JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 60

# Read JWT_SECRET from environment; if unset, generate an ephemeral secret for this process
_RUNTIME_JWT_SECRET: Optional[str] = None


def get_jwt_secret() -> str:
    global _RUNTIME_JWT_SECRET
    env_secret = os.getenv("JWT_SECRET", "").strip()
    if env_secret:
        return env_secret
    if _RUNTIME_JWT_SECRET is None:
        _RUNTIME_JWT_SECRET = secrets.token_urlsafe(32)
        print("[RootFix Security] JWT_SECRET not set in environment; generated ephemeral session secret.")
    return _RUNTIME_JWT_SECRET


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    return pwd_context.verify(plain_password, password_hash)


def create_access_token(user: Dict) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user["id"]),
        "username": user["username"],
        "role": user["role"],
        "full_name": user["full_name"],
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=JWT_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)


# In-memory login rate limiter: (username, ip) -> [failed_timestamps, locked_until]
_FAILED_LOGINS: Dict[Tuple[str, str], Dict] = {}
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 180


def check_rate_limit(username: str, client_ip: str) -> None:
    key = (username.lower(), client_ip)
    rec = _FAILED_LOGINS.get(key)
    if not rec:
        return
    now = time.time()
    if rec.get("locked_until", 0) > now:
        remaining = int(rec["locked_until"] - now)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed login attempts. Try again in {remaining} seconds.",
        )


def record_failed_login(username: str, client_ip: str) -> None:
    key = (username.lower(), client_ip)
    now = time.time()
    rec = _FAILED_LOGINS.setdefault(key, {"attempts": [], "locked_until": 0})
    # Keep attempts within last 5 minutes
    rec["attempts"] = [t for t in rec["attempts"] if now - t < 300]
    rec["attempts"].append(now)
    if len(rec["attempts"]) >= MAX_FAILED_ATTEMPTS:
        rec["locked_until"] = now + LOCKOUT_SECONDS
        rec["attempts"] = []


def clear_failed_logins(username: str, client_ip: str) -> None:
    _FAILED_LOGINS.pop((username.lower(), client_ip), None)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Dict:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
        )
    token = credentials.credentials
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
        user_id = int(payload["sub"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please log in again.",
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )

    with db_session() as conn:
        row = conn.execute(
            "SELECT id, username, role, full_name, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
        )
    return dict(row)


def require_admin(user: Dict = Depends(get_current_user)) -> Dict:
    if user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required for this resource.",
        )
    return user


def seed_demo_users() -> None:
    """Seed 3 hackathon demo accounts if users table is empty."""
    with db_session() as conn:
        cnt = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if cnt > 0:
            return

        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        accounts = [
            ("admin_demo", "admin", "Dr. A. Sharma (District Admin)", "DEMO_ADMIN_PASSWORD"),
            ("officer_demo", "officer", "R. K. Patel (Block Officer)", "DEMO_OFFICER_PASSWORD"),
            ("officer_demo2", "officer", "S. Verma (Field Officer)", "DEMO_OFFICER2_PASSWORD"),
        ]
        generated_notices: List[str] = []
        for uname, role, full_name, env_var in accounts:
            pw = os.getenv(env_var, "").strip()
            if not pw:
                pw = secrets.token_urlsafe(10)
                generated_notices.append(f"  {uname} ({role}): {pw}")
            conn.execute(
                """
                INSERT INTO users (username, password_hash, role, full_name, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (uname, hash_password(pw), role, full_name, now_str),
            )

        log_audit(
            conn,
            "System",
            "DEMO_USERS_SEEDED",
            "users",
            "1-3",
            "Seeded 3 hackathon demo accounts (admin_demo, officer_demo, officer_demo2).",
            "Passwords hashed with Argon2.",
            username="system",
        )

        if generated_notices:
            print("\n[RootFix Demo Accounts Created — Save These One-Time Passwords]")
            for line in generated_notices:
                print(line)
            print("")

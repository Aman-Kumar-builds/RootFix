"""Authentication, JWT, role-based access control, password rules, and rate limiting for RootFix."""
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext

from database import db_session, log_audit

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)

JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 60

_RUNTIME_JWT_SECRET: Optional[str] = None

COMMON_PASSWORDS = {
    "password",
    "12345678",
    "123456789",
    "1234567890",
    "qwerty123",
    "admin123",
    "rootfix123",
    "letmein123",
    "welcome123",
    "password123",
    "abc12345",
    "iloveyou",
    "monkey123",
    "pass1234",
}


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


def validate_password_strength(password: str, username: str) -> None:
    """Enforce >=8 chars, must not contain username, and reject common passwords."""
    if len(password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 8 characters long.",
        )
    if username and username.lower() in password.lower():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must not contain your username.",
        )
    if password.strip().lower() in COMMON_PASSWORDS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password is too common. Please choose a stronger password.",
        )


# --- Login Rate Limiter (5 failed attempts per username OR IP -> 10-min lockout) ---
_FAILED_BY_USER: Dict[str, Dict] = {}
_FAILED_BY_IP: Dict[str, Dict] = {}
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 600  # 10 minutes


def check_rate_limit(username: str, client_ip: str) -> None:
    now = time.time()
    for store, key in ((_FAILED_BY_USER, username.lower()), (_FAILED_BY_IP, client_ip)):
        rec = store.get(key)
        if rec and rec.get("locked_until", 0) > now:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed login attempts. Please try again in 10 minutes.",
            )


def record_failed_login(username: str, client_ip: str) -> bool:
    """Record a failed attempt for username and IP. Returns True if lockout was triggered."""
    now = time.time()
    triggered = False
    for store, key in ((_FAILED_BY_USER, username.lower()), (_FAILED_BY_IP, client_ip)):
        rec = store.setdefault(key, {"attempts": [], "locked_until": 0})
        rec["attempts"] = [t for t in rec["attempts"] if now - t < LOCKOUT_SECONDS]
        rec["attempts"].append(now)
        if len(rec["attempts"]) >= MAX_FAILED_ATTEMPTS:
            rec["locked_until"] = now + LOCKOUT_SECONDS
            rec["attempts"] = []
            triggered = True
    return triggered


def clear_failed_logins(username: str, client_ip: str) -> None:
    _FAILED_BY_USER.pop(username.lower(), None)
    _FAILED_BY_IP.pop(client_ip, None)


# --- Signup Rate Limiter (5 per hour per IP) ---
_SIGNUPS_BY_IP: Dict[str, List[float]] = {}
MAX_SIGNUPS_PER_HOUR = 5


def check_signup_rate_limit(client_ip: str) -> None:
    now = time.time()
    attempts = [t for t in _SIGNUPS_BY_IP.get(client_ip, []) if now - t < 3600]
    _SIGNUPS_BY_IP[client_ip] = attempts
    if len(attempts) >= MAX_SIGNUPS_PER_HOUR:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many sign-up requests from this IP. Please try again later.",
        )


def record_signup_attempt(client_ip: str) -> None:
    now = time.time()
    attempts = [t for t in _SIGNUPS_BY_IP.get(client_ip, []) if now - t < 3600]
    attempts.append(now)
    _SIGNUPS_BY_IP[client_ip] = attempts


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
            "SELECT id, username, role, full_name, status, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    if not row or row["status"] != "active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is inactive or not found.",
        )
    return dict(row)


def require_admin(user: Dict = Depends(get_current_user)) -> Dict:
    if user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required for this resource.",
        )
    return user


def _clean_env_secret(val: str) -> str:
    cleaned = (val or "").strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ('"', "'"):
        cleaned = cleaned[1:-1].strip()
    return cleaned


def seed_demo_users() -> None:
    """
    On every startup:
    - If DEMO_*_PASSWORD is set (and not a placeholder), create the demo user if missing
      or UPDATE its password_hash with a fresh Argon2 hash and ensure status='active'.
    - If not set and user is missing, create with a random temporary hash.
    - Never print or log passwords or hashes.
    """
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    accounts = [
        ("admin_demo", "admin", "Dr. A. Sharma (District Admin)", "DEMO_ADMIN_PASSWORD"),
        ("officer_demo", "officer", "R. K. Patel (Block Officer)", "DEMO_OFFICER_PASSWORD"),
        ("officer_demo2", "officer", "S. Verma (Field Officer)", "DEMO_OFFICER2_PASSWORD"),
    ]

    with db_session() as conn:
        for uname, role, full_name, env_var in accounts:
            env_pw = _clean_env_secret(os.getenv(env_var, ""))
            is_real_env_pw = bool(env_pw) and not env_pw.startswith("replace-with-")
            existing = conn.execute("SELECT id FROM users WHERE username = ?", (uname,)).fetchone()

            if existing:
                if is_real_env_pw:
                    conn.execute(
                        "UPDATE users SET password_hash = ?, status = 'active', role = ? WHERE id = ?",
                        (hash_password(env_pw), role, existing["id"]),
                    )
            else:
                pw_to_hash = env_pw if is_real_env_pw else secrets.token_urlsafe(16)
                conn.execute(
                    """
                    INSERT INTO users (username, password_hash, role, full_name, status, approved_by, approved_at, created_at)
                    VALUES (?, ?, ?, ?, 'active', 'system', ?, ?)
                    """,
                    (uname, hash_password(pw_to_hash), role, full_name, now_str, now_str),
                )

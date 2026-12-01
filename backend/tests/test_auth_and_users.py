"""Tests for strict auth, demo env sync, signup approval, password rules, change password, lockout, and RBAC."""
import asyncio
import os
import sys

import httpx
import pytest

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import auth  # noqa: E402
import database  # noqa: E402
import main  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_auth.db")
    monkeypatch.setattr(database, "DB_PATH", db_file)
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret-key-for-pytest-only")
    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", ' "AdminStrong!99" ')
    monkeypatch.setenv("DEMO_OFFICER_PASSWORD", "OfficerStrong!99")
    monkeypatch.setenv("DEMO_OFFICER2_PASSWORD", "Officer2Strong!99")
    auth._FAILED_BY_USER.clear()
    auth._FAILED_BY_IP.clear()
    auth._SIGNUPS_BY_IP.clear()
    database.init_db()
    auth.seed_demo_users()
    yield db_file


def test_demo_sync_and_signup_approval_change_pw_lockout():
    async def _run():
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Unauthenticated access -> 401
            assert (await client.get("/api/overview")).status_code == 401
            assert (await client.get("/api/users")).status_code == 401

            # 2. Password strength rules on signup
            assert (await client.post("/auth/signup", json={"username": "new_off", "full_name": "Test", "password": "short"})).status_code == 422
            assert (await client.post("/auth/signup", json={"username": "new_off", "full_name": "Test", "password": "new_off_password"})).status_code == 400
            assert (await client.post("/auth/signup", json={"username": "new_off", "full_name": "Test", "password": "password123"})).status_code == 400

            # 3. Valid signup -> officer + pending
            rs = await client.post("/auth/signup", json={"username": "priya_off", "full_name": "Priya Sharma", "password": "ValidPass!2026"})
            assert rs.status_code == 200 and rs.json()["status"] == "pending"

            # 4. Pending user cannot log in -> 403
            rp = await client.post("/auth/login", json={"username": "priya_off", "password": "ValidPass!2026"})
            assert rp.status_code == 403
            assert "approval" in rp.json()["detail"].lower()

            # 5. Officer cannot open User Management -> 403
            ro = await client.post("/auth/login", json={"username": "officer_demo", "password": "OfficerStrong!99"})
            assert ro.status_code == 200
            off_hdr = {"Authorization": f"Bearer {ro.json()['access_token']}"}
            assert (await client.get("/api/users", headers=off_hdr)).status_code == 403

            # 6. Admin logs in (quotes & spaces stripped from env var), approves priya_off
            ra = await client.post("/auth/login", json={"username": "admin_demo", "password": "AdminStrong!99"})
            assert ra.status_code == 200
            adm_hdr = {"Authorization": f"Bearer {ra.json()['access_token']}"}
            users = (await client.get("/api/users", headers=adm_hdr)).json()["users"]
            priya = next(u for u in users if u["username"] == "priya_off")
            assert priya["role"] == "officer" and priya["status"] == "pending"
            assert (await client.post(f"/api/users/{priya['id']}/approve", headers=adm_hdr)).status_code == 200

            # 7. Approved user logs in and changes password
            rl = await client.post("/auth/login", json={"username": "priya_off", "password": "ValidPass!2026"})
            assert rl.status_code == 200
            p_hdr = {"Authorization": f"Bearer {rl.json()['access_token']}"}
            rc = await client.post(
                "/auth/change-password",
                headers=p_hdr,
                json={"current_password": "ValidPass!2026", "new_password": "NewStrong!2026"},
            )
            assert rc.status_code == 200
            assert (await client.post("/auth/login", json={"username": "priya_off", "password": "ValidPass!2026"})).status_code == 401
            assert (await client.post("/auth/login", json={"username": "priya_off", "password": "NewStrong!2026"})).status_code == 200

            # 8. Admin resets priya_off password -> temporary password works
            rr = await client.post(f"/api/users/{priya['id']}/reset-password", headers=adm_hdr)
            assert rr.status_code == 200
            temp_pw = rr.json()["temporary_password"]
            assert (await client.post("/auth/login", json={"username": "priya_off", "password": temp_pw})).status_code == 200

            # 9. 5 failed logins cause lockout (429)
            for _ in range(5):
                assert (await client.post("/auth/login", json={"username": "officer_demo2", "password": "Wrong!Pass1"})).status_code == 401
            assert (await client.post("/auth/login", json={"username": "officer_demo2", "password": "Officer2Strong!99"})).status_code == 429

            # 10. Audit log recorded events without any password
            logs = (await client.get("/api/audit-log", headers=adm_hdr)).json()["logs"]
            event_types = {l["event_type"] for l in logs}
            for expected in ["SIGNUP_SUBMITTED", "USER_APPROVED", "PASSWORD_CHANGED", "ADMIN_PASSWORD_RESET", "LOGIN_SUCCESS", "LOGIN_FAILED", "LOGIN_LOCKOUT"]:
                assert expected in event_types
            all_text = str(logs)
            assert "AdminStrong!99" not in all_text and "NewStrong!2026" not in all_text and temp_pw not in all_text

    asyncio.run(_run())

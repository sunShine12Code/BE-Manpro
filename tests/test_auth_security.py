import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models.user_model import User
from tests.conftest import login_and_get_token


@pytest.mark.asyncio
async def test_health_check_is_public(client):
    resp = await client.get(f"{settings.API_V1_PREFIX}/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["status"] == "healthy"


@pytest.mark.asyncio
async def test_unauthenticated_access_rejected_401(client):
    """SAC-05 / AC-02: Protected endpoints must reject unauthenticated requests."""
    protected_paths = [
        ("GET", f"{settings.API_V1_PREFIX}/auth/me"),
        ("GET", f"{settings.API_V1_PREFIX}/ingredients"),
        ("GET", f"{settings.API_V1_PREFIX}/batches"),
        ("GET", f"{settings.API_V1_PREFIX}/batches/monitoring"),
        ("GET", f"{settings.API_V1_PREFIX}/reminder-settings"),
        ("GET", f"{settings.API_V1_PREFIX}/audit-logs"),
    ]
    for method, path in protected_paths:
        resp = await client.request(method, path)
        assert resp.status_code == 401, f"{method} {path} returned {resp.status_code}"
        body = resp.json()
        assert body["success"] is False
        assert body["error"]["code"] == "UNAUTHORIZED"


@pytest.mark.asyncio
async def test_login_valid_and_bcrypt_hash_no_leak(client, db_session):
    """AC-01 / SAC-05: Valid login returns JWT; hashed_password is stored as bcrypt and never leaked."""
    user = (
        await db_session.execute(
            select(User).where(User.username == settings.PEMILIK_USERNAME)
        )
    ).scalar_one()
    assert user.hashed_password != settings.PEMILIK_PASSWORD
    assert user.hashed_password.startswith("$2")

    login_resp = await client.post(
        f"{settings.API_V1_PREFIX}/auth/login",
        data={
            "username": settings.PEMILIK_USERNAME,
            "password": settings.PEMILIK_PASSWORD,
        },
        headers={"X-Forwarded-For": "10.0.1.1"},
    )
    assert login_resp.status_code == 200
    login_body = login_resp.json()
    assert "access_token" in login_body
    assert login_body["token_type"] == "bearer"
    assert "hashed_password" not in login_body["user"]

    token = await login_and_get_token(
        client,
        settings.KARYAWAN_USERNAME,
        settings.KARYAWAN_PASSWORD,
        client_ip="10.0.1.2",
    )
    me_resp = await client.get(
        f"{settings.API_V1_PREFIX}/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_resp.status_code == 200
    me_data = me_resp.json()["data"]
    assert me_data["username"] == settings.KARYAWAN_USERNAME
    assert me_data["role"] == "karyawan"
    assert "hashed_password" not in me_data


@pytest.mark.asyncio
async def test_brute_force_lockout_after_5_failed_attempts(client):
    """SAC-01: 5 consecutive failed logins lock account with 403 ACCOUNT_LOCKED."""
    for attempt in range(1, settings.MAX_LOGIN_ATTEMPTS):
        resp = await client.post(
            f"{settings.API_V1_PREFIX}/auth/login",
            data={
                "username": settings.KARYAWAN_USERNAME,
                "password": "WrongPassword!",
            },
            headers={"X-Forwarded-For": f"10.0.2.{attempt}"},
        )
        assert resp.status_code == 401
        assert resp.json()["error"]["code"] == "UNAUTHORIZED"

    # 5th failed attempt triggers lockout
    lock_resp = await client.post(
        f"{settings.API_V1_PREFIX}/auth/login",
        data={
            "username": settings.KARYAWAN_USERNAME,
            "password": "WrongPassword!",
        },
        headers={"X-Forwarded-For": "10.0.2.99"},
    )
    assert lock_resp.status_code == 403
    assert lock_resp.json()["error"]["code"] == "ACCOUNT_LOCKED"

    # Even with the correct password, locked account stays rejected
    valid_while_locked = await client.post(
        f"{settings.API_V1_PREFIX}/auth/login",
        data={
            "username": settings.KARYAWAN_USERNAME,
            "password": settings.KARYAWAN_PASSWORD,
        },
        headers={"X-Forwarded-For": "10.0.2.100"},
    )
    assert valid_while_locked.status_code == 403
    assert valid_while_locked.json()["error"]["code"] == "ACCOUNT_LOCKED"


@pytest.mark.asyncio
async def test_rate_limiting_blocks_login_spam(client):
    """SAC-06: Exceeding RATE_LIMIT_LOGIN_PER_MINUTE from same IP returns 429."""
    spam_ip = "192.168.99.99"
    for _ in range(settings.RATE_LIMIT_LOGIN_PER_MINUTE):
        resp = await client.post(
            f"{settings.API_V1_PREFIX}/auth/login",
            data={"username": "nonexistent_user", "password": "bad"},
            headers={"X-Forwarded-For": spam_ip},
        )
        assert resp.status_code == 401

    blocked = await client.post(
        f"{settings.API_V1_PREFIX}/auth/login",
        data={"username": "nonexistent_user", "password": "bad"},
        headers={"X-Forwarded-For": spam_ip},
    )
    assert blocked.status_code == 429
    body = blocked.json()
    assert body["success"] is False
    assert body["error"]["code"] == "RATE_LIMIT_EXCEEDED"

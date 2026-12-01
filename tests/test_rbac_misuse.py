from datetime import date, timedelta

import pytest

from app.core.config import settings
from tests.conftest import login_and_get_token


@pytest.mark.asyncio
async def test_karyawan_forbidden_on_owner_only_endpoints(client):
    """SAC-07 / M-04 / AC-06 / AC-13: Karyawan receives 403 FORBIDDEN on owner-only routes."""
    pemilik_token = await login_and_get_token(
        client,
        settings.PEMILIK_USERNAME,
        settings.PEMILIK_PASSWORD,
        client_ip="10.1.0.1",
    )
    karyawan_token = await login_and_get_token(
        client,
        settings.KARYAWAN_USERNAME,
        settings.KARYAWAN_PASSWORD,
        client_ip="10.1.0.2",
    )

    # Seed one ingredient and one batch as karyawan (allowed)
    ing_resp = await client.post(
        f"{settings.API_V1_PREFIX}/ingredients",
        json={"name": "Gula Pasir", "unit": "kg", "description": "Pemanis"},
        headers={"Authorization": f"Bearer {karyawan_token}"},
    )
    assert ing_resp.status_code == 201
    ing_id = ing_resp.json()["data"]["id"]

    batch_resp = await client.post(
        f"{settings.API_V1_PREFIX}/batches",
        json={
            "ingredient_id": ing_id,
            "batch_code": "GP-01",
            "quantity": 10.0,
            "expiry_date": (date.today() + timedelta(days=30)).isoformat(),
        },
        headers={"Authorization": f"Bearer {karyawan_token}"},
    )
    assert batch_resp.status_code == 201
    batch_id = batch_resp.json()["data"]["id"]

    # Karyawan attempts owner-only endpoints -> all must return 403 FORBIDDEN
    karyawan_headers = {"Authorization": f"Bearer {karyawan_token}"}
    forbidden_calls = [
        ("DELETE", f"{settings.API_V1_PREFIX}/ingredients/{ing_id}", None),
        ("DELETE", f"{settings.API_V1_PREFIX}/batches/{batch_id}", None),
        (
            "PUT",
            f"{settings.API_V1_PREFIX}/reminder-settings",
            {"reminder_days_threshold": 10},
        ),
        ("GET", f"{settings.API_V1_PREFIX}/audit-logs", None),
    ]
    for method, path, payload in forbidden_calls:
        resp = await client.request(method, path, json=payload, headers=karyawan_headers)
        assert resp.status_code == 403, f"{method} {path} returned {resp.status_code}"
        assert resp.json()["error"]["code"] == "FORBIDDEN"

    # Pemilik CAN access all of them
    pemilik_headers = {"Authorization": f"Bearer {pemilik_token}"}
    assert (
        await client.get(
            f"{settings.API_V1_PREFIX}/audit-logs", headers=pemilik_headers
        )
    ).status_code == 200
    assert (
        await client.delete(
            f"{settings.API_V1_PREFIX}/batches/{batch_id}", headers=pemilik_headers
        )
    ).status_code == 200
    assert (
        await client.delete(
            f"{settings.API_V1_PREFIX}/ingredients/{ing_id}", headers=pemilik_headers
        )
    ).status_code == 200

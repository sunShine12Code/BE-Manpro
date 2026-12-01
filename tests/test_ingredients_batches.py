from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.core.config import settings
from tests.conftest import login_and_get_token


def _local_today():
    return datetime.now(ZoneInfo(settings.APP_TIMEZONE)).date()


@pytest.mark.asyncio
async def test_ingredient_crud_and_case_insensitive_uniqueness(client):
    """AC-03..05: Create, duplicate conflict (409), search, update, and detail."""
    token = await login_and_get_token(
        client,
        settings.KARYAWAN_USERNAME,
        settings.KARYAWAN_PASSWORD,
        client_ip="10.2.0.1",
    )
    headers = {"Authorization": f"Bearer {token}"}

    create_resp = await client.post(
        f"{settings.API_V1_PREFIX}/ingredients",
        json={"name": "Tepung Terigu", "unit": "kg", "description": "Bahan adonan"},
        headers=headers,
    )
    assert create_resp.status_code == 201
    ing_id = create_resp.json()["data"]["id"]

    # Case-insensitive duplicate check -> 409 RESOURCE_CONFLICT
    dup_resp = await client.post(
        f"{settings.API_V1_PREFIX}/ingredients",
        json={"name": "  tepung terigu ", "unit": "kg"},
        headers=headers,
    )
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"]["code"] == "RESOURCE_CONFLICT"

    # Update
    upd_resp = await client.put(
        f"{settings.API_V1_PREFIX}/ingredients/{ing_id}",
        json={"description": "Tepung protein sedang"},
        headers=headers,
    )
    assert upd_resp.status_code == 200
    assert upd_resp.json()["data"]["description"] == "Tepung protein sedang"

    # List with search
    list_resp = await client.get(
        f"{settings.API_V1_PREFIX}/ingredients?search=tepung",
        headers=headers,
    )
    assert list_resp.status_code == 200
    assert list_resp.json()["data"]["total"] == 1


@pytest.mark.asyncio
async def test_boundary_validation_rejects_invalid_inputs(client):
    """SAC-03 / SAC-08 / AC-07 / AC-12: Reject negative qty, bad dates, XSS, negative threshold."""
    pemilik_token = await login_and_get_token(
        client,
        settings.PEMILIK_USERNAME,
        settings.PEMILIK_PASSWORD,
        client_ip="10.2.0.2",
    )
    headers = {"Authorization": f"Bearer {pemilik_token}"}

    # XSS in ingredient name -> 422
    xss_resp = await client.post(
        f"{settings.API_V1_PREFIX}/ingredients",
        json={"name": "<script>alert(1)</script>", "unit": "kg"},
        headers=headers,
    )
    assert xss_resp.status_code == 422
    assert xss_resp.json()["error"]["code"] == "VALIDATION_ERROR"

    # Create valid ingredient
    ing_resp = await client.post(
        f"{settings.API_V1_PREFIX}/ingredients",
        json={"name": "Susu UHT", "unit": "liter"},
        headers=headers,
    )
    ing_id = ing_resp.json()["data"]["id"]

    valid_date = (_local_today() + timedelta(days=10)).isoformat()

    # Negative quantity -> 422
    neg_qty = await client.post(
        f"{settings.API_V1_PREFIX}/batches",
        json={"ingredient_id": ing_id, "quantity": -1.5, "expiry_date": valid_date},
        headers=headers,
    )
    assert neg_qty.status_code == 422

    # Invalid calendar date -> 422
    bad_cal_date = await client.post(
        f"{settings.API_V1_PREFIX}/batches",
        json={"ingredient_id": ing_id, "quantity": 5, "expiry_date": "2026-02-30"},
        headers=headers,
    )
    assert bad_cal_date.status_code == 422

    # Non-ISO date format -> 422
    non_iso = await client.post(
        f"{settings.API_V1_PREFIX}/batches",
        json={"ingredient_id": ing_id, "quantity": 5, "expiry_date": "15-12-2026"},
        headers=headers,
    )
    assert non_iso.status_code == 422

    # Too-old historical date (> 1 year ago) -> 400 BAD_REQUEST
    too_old = await client.post(
        f"{settings.API_V1_PREFIX}/batches",
        json={
            "ingredient_id": ing_id,
            "quantity": 5,
            "expiry_date": (_local_today() - timedelta(days=400)).isoformat(),
        },
        headers=headers,
    )
    assert too_old.status_code == 400
    assert too_old.json()["error"]["code"] == "BAD_REQUEST"

    # Negative, float, and boolean reminder_days_threshold -> 422
    for invalid_threshold in [-1, 2.5, True, "abc"]:
        resp = await client.put(
            f"{settings.API_V1_PREFIX}/reminder-settings",
            json={"reminder_days_threshold": invalid_threshold},
            headers=headers,
        )
        assert resp.status_code == 422


@pytest.mark.asyncio
async def test_separate_batches_monitoring_and_dynamic_threshold(client):
    """AC-08 / AC-09 / AC-10 / AC-11: Separate batches & dynamic status reclassification."""
    pemilik_token = await login_and_get_token(
        client,
        settings.PEMILIK_USERNAME,
        settings.PEMILIK_PASSWORD,
        client_ip="10.2.0.3",
    )
    headers = {"Authorization": f"Bearer {pemilik_token}"}
    today = _local_today()

    ing_resp = await client.post(
        f"{settings.API_V1_PREFIX}/ingredients",
        json={"name": "Keju Cheddar", "unit": "kg"},
        headers=headers,
    )
    ing_id = ing_resp.json()["data"]["id"]

    # Create 4 separate batches: -1 (KEDALUWARSA), +2 (MENDEKATI), +5 (AMAN->MENDEKATI), +15 (AMAN)
    batch_offsets = [
        ("KC-EXP", -1),
        ("KC-NEAR", 2),
        ("KC-MID", 5),
        ("KC-SAFE", 15),
    ]
    for code, offset in batch_offsets:
        resp = await client.post(
            f"{settings.API_V1_PREFIX}/batches",
            json={
                "ingredient_id": ing_id,
                "batch_code": code,
                "quantity": 2.5,
                "expiry_date": (today + timedelta(days=offset)).isoformat(),
            },
            headers=headers,
        )
        assert resp.status_code == 201

    # With default threshold = 3
    mon1 = (
        await client.get(f"{settings.API_V1_PREFIX}/batches/monitoring", headers=headers)
    ).json()["data"]
    assert mon1["reminder_days_threshold"] == 3
    assert mon1["summary"] == {
        "total_batches": 4,
        "aman_count": 2,
        "mendekati_kedaluwarsa_count": 1,
        "kedaluwarsa_count": 1,
    }

    # Pemilik updates reminder_days_threshold to 7
    upd_rem = await client.put(
        f"{settings.API_V1_PREFIX}/reminder-settings",
        json={"reminder_days_threshold": 7},
        headers=headers,
    )
    assert upd_rem.status_code == 200

    # KC-MID (+5 days) must dynamically move from AMAN to MENDEKATI_KEDALUWARSA
    mon2 = (
        await client.get(f"{settings.API_V1_PREFIX}/batches/monitoring", headers=headers)
    ).json()["data"]
    assert mon2["reminder_days_threshold"] == 7
    assert mon2["summary"] == {
        "total_batches": 4,
        "aman_count": 1,
        "mendekati_kedaluwarsa_count": 2,
        "kedaluwarsa_count": 1,
    }


@pytest.mark.asyncio
async def test_audit_logs_recorded_for_all_mutations(client):
    """SAC-04: CREATE, UPDATE, and DELETE operations must be recorded in audit_logs."""
    pemilik_token = await login_and_get_token(
        client,
        settings.PEMILIK_USERNAME,
        settings.PEMILIK_PASSWORD,
        client_ip="10.2.0.4",
    )
    headers = {"Authorization": f"Bearer {pemilik_token}"}

    # Create ingredient
    c_resp = await client.post(
        f"{settings.API_V1_PREFIX}/ingredients",
        json={"name": "Mentega", "unit": "kg"},
        headers=headers,
    )
    ing_id = c_resp.json()["data"]["id"]

    # Update ingredient
    await client.put(
        f"{settings.API_V1_PREFIX}/ingredients/{ing_id}",
        json={"unit": "gram"},
        headers=headers,
    )

    # Delete ingredient
    await client.delete(
        f"{settings.API_V1_PREFIX}/ingredients/{ing_id}",
        headers=headers,
    )

    logs_resp = await client.get(
        f"{settings.API_V1_PREFIX}/audit-logs?entity_type=ingredient",
        headers=headers,
    )
    assert logs_resp.status_code == 200
    items = logs_resp.json()["data"]["items"]
    actions = {item["action"] for item in items}
    assert {"CREATE", "UPDATE", "DELETE"}.issubset(actions)

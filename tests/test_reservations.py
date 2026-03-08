"""
Tests for the reservations router.

Endpoints covered:
- POST /api/v1/reservations
- POST /api/v1/reservations/release
- GET  /api/v1/reservations/me
"""
import pytest
from datetime import datetime, timedelta


FUTURE_START = (datetime.now() + timedelta(hours=1)).isoformat()
FUTURE_END = (datetime.now() + timedelta(hours=3)).isoformat()


@pytest.mark.asyncio
async def test_create_reservation_without_auth(client, test_parking):
    """POST /reservations sans authentification → 401."""
    response = await client.post(
        "/api/v1/reservations",
        json={
            "parking_id": test_parking.id,
            "start_time": FUTURE_START,
            "end_time": FUTURE_END,
        },
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_reservation_parking_not_found(client, auth_headers):
    """POST /reservations avec un parking inexistant → 404."""
    response = await client.post(
        "/api/v1/reservations",
        headers=auth_headers,
        json={
            "parking_id": 9999,
            "start_time": FUTURE_START,
            "end_time": FUTURE_END,
        },
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_create_reservation_success(client, test_parking, auth_headers):
    """POST /reservations avec parking disponible → 201, statut 'reserved'."""
    response = await client.post(
        "/api/v1/reservations",
        headers=auth_headers,
        json={
            "parking_id": test_parking.id,
            "start_time": FUTURE_START,
            "end_time": FUTURE_END,
            "notes": "Test note",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["parking_id"] == test_parking.id
    assert data["status"] == "reserved"
    assert data["notes"] == "Test note"


@pytest.mark.asyncio
async def test_create_reservation_parking_not_available(client, test_parking, auth_headers):
    """POST /reservations deux fois sur le même parking → 400 au second appel."""
    # Première réservation — réussit et passe le parking en OCCUPIED
    await client.post(
        "/api/v1/reservations",
        headers=auth_headers,
        json={
            "parking_id": test_parking.id,
            "start_time": FUTURE_START,
            "end_time": FUTURE_END,
        },
    )

    # Deuxième réservation sur le même parking → 400
    response = await client.post(
        "/api/v1/reservations",
        headers=auth_headers,
        json={
            "parking_id": test_parking.id,
            "start_time": FUTURE_START,
            "end_time": FUTURE_END,
        },
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_release_reservation(client, test_parking, auth_headers):
    """POST /reservations/release → 200, statut 'completed', parking redevient AVAILABLE."""
    # Créer une réservation
    await client.post(
        "/api/v1/reservations",
        headers=auth_headers,
        json={
            "parking_id": test_parking.id,
            "start_time": FUTURE_START,
            "end_time": FUTURE_END,
        },
    )

    # Libérer la place
    response = await client.post(
        "/api/v1/reservations/release",
        headers=auth_headers,
        json={"parking_id": test_parking.id},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"
    assert data["parking_id"] == test_parking.id


@pytest.mark.asyncio
async def test_release_reservation_not_found(client, test_parking, auth_headers):
    """POST /reservations/release sans réservation active → 404."""
    response = await client.post(
        "/api/v1/reservations/release",
        headers=auth_headers,
        json={"parking_id": test_parking.id},
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_my_reservations_empty(client, auth_headers):
    """GET /reservations/me sans réservation active → liste vide."""
    response = await client.get("/api/v1/reservations/me", headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_get_my_reservations(client, test_parking, auth_headers):
    """GET /reservations/me avec une réservation active → liste avec 1 élément."""
    await client.post(
        "/api/v1/reservations",
        headers=auth_headers,
        json={
            "parking_id": test_parking.id,
            "start_time": FUTURE_START,
            "end_time": FUTURE_END,
        },
    )

    response = await client.get("/api/v1/reservations/me", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["parking_id"] == test_parking.id
    assert data[0]["status"] == "reserved"


@pytest.mark.asyncio
async def test_get_my_reservations_without_auth(client):
    """GET /reservations/me sans authentification → 401."""
    response = await client.get("/api/v1/reservations/me")
    assert response.status_code == 401

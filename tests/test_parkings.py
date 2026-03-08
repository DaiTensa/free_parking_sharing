"""
Tests for the parkings router.

Endpoints covered:
- GET    /api/v1/parkings
- GET    /api/v1/parkings/{id}
- POST   /api/v1/parkings
- PUT    /api/v1/parkings/{id}
- DELETE /api/v1/parkings/{id}
"""
import pytest


@pytest.mark.asyncio
async def test_get_parkings(client):
    """GET /parkings → 200, champs total et parkings présents."""
    response = await client.get("/api/v1/parkings")
    assert response.status_code == 200
    data = response.json()
    assert "total" in data
    assert "parkings" in data
    assert isinstance(data["parkings"], list)


@pytest.mark.asyncio
async def test_get_parkings_with_filters(client):
    """GET /parkings avec filtres géospatiaux → 200."""
    response = await client.get(
        "/api/v1/parkings",
        params={
            "latitude": 48.8566,
            "longitude": 2.3522,
            "radius": 10,
            "status": "available",
        },
    )
    assert response.status_code == 200
    assert "parkings" in response.json()


@pytest.mark.asyncio
async def test_create_parking_without_auth(client):
    """POST /parkings sans authentification → 401."""
    response = await client.post(
        "/api/v1/parkings",
        json={
            "latitude": 48.8566,
            "longitude": 2.3522,
            "address": "Test Address",
            "city": "Paris",
            "status": "available",
        },
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_parking_with_auth(client, auth_headers):
    """POST /parkings authentifié → 201, données correctes."""
    response = await client.post(
        "/api/v1/parkings",
        headers=auth_headers,
        json={
            "latitude": 48.8566,
            "longitude": 2.3522,
            "address": "Test Address",
            "city": "Paris",
            "postal_code": "75001",
            "status": "available",
            "description": "Test parking spot",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["latitude"] == 48.8566
    assert data["longitude"] == 2.3522
    assert data["status"] == "available"


@pytest.mark.asyncio
async def test_get_parking_by_id(client, test_parking):
    """GET /parkings/{id} → 200, données du parking."""
    response = await client.get(f"/api/v1/parkings/{test_parking.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == test_parking.id
    assert data["city"] == test_parking.city


@pytest.mark.asyncio
async def test_get_parking_not_found(client):
    """GET /parkings/{id} inexistant → 404."""
    response = await client.get("/api/v1/parkings/9999")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_update_parking(client, auth_headers):
    """PUT /parkings/{id} par le propriétaire → 200, statut mis à jour."""
    create_response = await client.post(
        "/api/v1/parkings",
        headers=auth_headers,
        json={
            "latitude": 48.8566,
            "longitude": 2.3522,
            "address": "Test Address",
            "city": "Paris",
            "postal_code": "75001",
            "status": "available",
        },
    )
    assert create_response.status_code == 201
    parking_id = create_response.json()["id"]

    response = await client.put(
        f"/api/v1/parkings/{parking_id}",
        headers=auth_headers,
        json={"status": "occupied"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "occupied"


@pytest.mark.asyncio
async def test_update_parking_wrong_user(client, auth_headers):
    """PUT /parkings/{id} par un autre utilisateur non-admin non-propriétaire → 403."""
    # test_user crée un parking
    create_response = await client.post(
        "/api/v1/parkings",
        headers=auth_headers,
        json={
            "latitude": 48.8566,
            "longitude": 2.3522,
            "address": "Test Address",
            "city": "Paris",
            "postal_code": "75001",
            "status": "available",
        },
    )
    parking_id = create_response.json()["id"]

    # Second utilisateur (autre USER) tente de modifier le parking
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "other@example.com",
            "password": "Other123!",
            "full_name": "Other User",
        },
    )
    login_response = await client.post(
        "/api/v1/auth/login",
        data={"username": "other@example.com", "password": "Other123!"},
    )
    other_headers = {"Authorization": f"Bearer {login_response.json()['access_token']}"}

    response = await client.put(
        f"/api/v1/parkings/{parking_id}",
        headers=other_headers,
        json={"status": "occupied"},
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_delete_parking(client, auth_headers, admin_headers):
    """DELETE /parkings/{id} par un admin → 204."""
    create_response = await client.post(
        "/api/v1/parkings",
        headers=auth_headers,
        json={
            "latitude": 48.8566,
            "longitude": 2.3522,
            "address": "Test Address",
            "city": "Paris",
            "postal_code": "75001",
            "status": "available",
        },
    )
    parking_id = create_response.json()["id"]

    response = await client.delete(
        f"/api/v1/parkings/{parking_id}",
        headers=admin_headers,
    )
    assert response.status_code == 204


@pytest.mark.asyncio
async def test_delete_parking_without_auth(client, test_parking):
    """DELETE /parkings/{id} sans authentification → 401."""
    response = await client.delete(f"/api/v1/parkings/{test_parking.id}")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_invalid_coordinates(client, auth_headers):
    """POST /parkings avec latitude invalide → 422 (validation Pydantic)."""
    response = await client.post(
        "/api/v1/parkings",
        headers=auth_headers,
        json={
            "latitude": 200,
            "longitude": 2.3522,
            "status": "available",
        },
    )
    assert response.status_code == 422

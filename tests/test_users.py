"""
Tests for the users router.

Endpoints covered:
- GET  /api/v1/users/me/profile
- PUT  /api/v1/users/me/profile
- GET  /api/v1/users/{user_id}/profile
"""
import pytest


@pytest.mark.asyncio
async def test_get_my_profile(client, test_user, auth_headers):
    """GET /users/me/profile → 200, données du compte connecté."""
    response = await client.get("/api/v1/users/me/profile", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == test_user["email"]
    assert data["full_name"] == test_user["full_name"]
    assert "hashed_password" not in data


@pytest.mark.asyncio
async def test_get_my_profile_without_auth(client):
    """GET /users/me/profile sans authentification → 401."""
    response = await client.get("/api/v1/users/me/profile")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_update_my_profile(client, auth_headers):
    """PUT /users/me/profile → 200, champs mis à jour."""
    response = await client.put(
        "/api/v1/users/me/profile",
        headers=auth_headers,
        json={
            "full_name": "Nom Modifié",
            "phone": "0600000000",
            "bio": "Ma nouvelle bio",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["full_name"] == "Nom Modifié"
    assert data["phone"] == "0600000000"
    assert data["bio"] == "Ma nouvelle bio"


@pytest.mark.asyncio
async def test_update_my_profile_partial(client, auth_headers):
    """PUT /users/me/profile avec un seul champ → 200, seul ce champ est mis à jour."""
    response = await client.put(
        "/api/v1/users/me/profile",
        headers=auth_headers,
        json={"bio": "Bio partielle"},
    )
    assert response.status_code == 200
    assert response.json()["bio"] == "Bio partielle"


@pytest.mark.asyncio
async def test_update_my_profile_without_auth(client):
    """PUT /users/me/profile sans authentification → 401."""
    response = await client.put(
        "/api/v1/users/me/profile",
        json={"full_name": "Hack"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_user_profile(client, test_user):
    """GET /users/{id}/profile → 200, profil public sans données sensibles."""
    response = await client.get(f"/api/v1/users/{test_user['id']}/profile")
    assert response.status_code == 200
    data = response.json()
    assert data["full_name"] == test_user["full_name"]
    assert "hashed_password" not in data
    assert "email" not in data


@pytest.mark.asyncio
async def test_get_user_profile_not_found(client):
    """GET /users/{id}/profile avec un ID inexistant → 404."""
    response = await client.get("/api/v1/users/9999/profile")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_user_profile_shows_rating(client, test_admin, auth_headers):
    """GET /users/{id}/profile expose average_rating et total_reviews."""
    response = await client.get(f"/api/v1/users/{test_admin['id']}/profile")
    assert response.status_code == 200
    data = response.json()
    assert "average_rating" in data
    assert "total_reviews" in data

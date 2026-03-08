"""
Tests for the reviews router.

Endpoints covered:
- POST   /api/v1/reviews
- GET    /api/v1/reviews/{review_id}
- PUT    /api/v1/reviews/{review_id}
- DELETE /api/v1/reviews/{review_id}
- GET    /api/v1/users/{user_id}/reviews
"""
import pytest


@pytest.mark.asyncio
async def test_create_review_without_auth(client, test_admin):
    """POST /reviews sans authentification → 401."""
    response = await client.post(
        "/api/v1/reviews",
        json={
            "reviewed_user_id": test_admin["id"],
            "rating": 5,
            "comment": "Super !",
        },
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_review_self(client, test_user, auth_headers):
    """POST /reviews sur soi-même → 400."""
    response = await client.post(
        "/api/v1/reviews",
        headers=auth_headers,
        json={
            "reviewed_user_id": test_user["id"],
            "rating": 5,
        },
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_create_review_user_not_found(client, auth_headers):
    """POST /reviews avec un utilisateur inexistant → 404."""
    response = await client.post(
        "/api/v1/reviews",
        headers=auth_headers,
        json={
            "reviewed_user_id": 9999,
            "rating": 4,
        },
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_create_review_success(client, test_admin, auth_headers):
    """POST /reviews → 201, champs corrects."""
    response = await client.post(
        "/api/v1/reviews",
        headers=auth_headers,
        json={
            "reviewed_user_id": test_admin["id"],
            "rating": 4,
            "comment": "Très bien !",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["reviewed_user_id"] == test_admin["id"]
    assert data["rating"] == 4
    assert data["comment"] == "Très bien !"


@pytest.mark.asyncio
async def test_create_review_invalid_rating(client, test_admin, auth_headers):
    """POST /reviews avec rating hors plage (0 ou 6) → 422."""
    response = await client.post(
        "/api/v1/reviews",
        headers=auth_headers,
        json={
            "reviewed_user_id": test_admin["id"],
            "rating": 0,
        },
    )
    assert response.status_code == 422

    response = await client.post(
        "/api/v1/reviews",
        headers=auth_headers,
        json={
            "reviewed_user_id": test_admin["id"],
            "rating": 6,
        },
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_review(client, test_admin, auth_headers):
    """GET /reviews/{id} → 200, données correctes."""
    create_response = await client.post(
        "/api/v1/reviews",
        headers=auth_headers,
        json={
            "reviewed_user_id": test_admin["id"],
            "rating": 3,
            "comment": "Correct",
        },
    )
    review_id = create_response.json()["id"]

    response = await client.get(f"/api/v1/reviews/{review_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == review_id
    assert data["rating"] == 3


@pytest.mark.asyncio
async def test_get_review_not_found(client):
    """GET /reviews/{id} inexistant → 404."""
    response = await client.get("/api/v1/reviews/9999")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_update_review(client, test_admin, auth_headers):
    """PUT /reviews/{id} par le créateur → 200, données mises à jour."""
    create_response = await client.post(
        "/api/v1/reviews",
        headers=auth_headers,
        json={
            "reviewed_user_id": test_admin["id"],
            "rating": 3,
            "comment": "Bien",
        },
    )
    review_id = create_response.json()["id"]

    response = await client.put(
        f"/api/v1/reviews/{review_id}",
        headers=auth_headers,
        json={"rating": 5, "comment": "Excellent !"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["rating"] == 5
    assert data["comment"] == "Excellent !"


@pytest.mark.asyncio
async def test_update_review_wrong_user(client, test_user, test_admin, auth_headers, admin_headers):
    """PUT /reviews/{id} par un autre utilisateur → 403."""
    # test_user crée un avis sur test_admin
    create_response = await client.post(
        "/api/v1/reviews",
        headers=auth_headers,
        json={
            "reviewed_user_id": test_admin["id"],
            "rating": 3,
        },
    )
    review_id = create_response.json()["id"]

    # test_admin tente de modifier l'avis → 403
    response = await client.put(
        f"/api/v1/reviews/{review_id}",
        headers=admin_headers,
        json={"rating": 1},
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_delete_review(client, test_admin, auth_headers):
    """DELETE /reviews/{id} par le créateur → 204."""
    create_response = await client.post(
        "/api/v1/reviews",
        headers=auth_headers,
        json={
            "reviewed_user_id": test_admin["id"],
            "rating": 5,
        },
    )
    review_id = create_response.json()["id"]

    response = await client.delete(
        f"/api/v1/reviews/{review_id}",
        headers=auth_headers,
    )
    assert response.status_code == 204

    # Vérification : l'avis n'existe plus
    get_response = await client.get(f"/api/v1/reviews/{review_id}")
    assert get_response.status_code == 404


@pytest.mark.asyncio
async def test_delete_review_wrong_user(client, test_admin, auth_headers, admin_headers):
    """DELETE /reviews/{id} par un autre utilisateur → 403."""
    create_response = await client.post(
        "/api/v1/reviews",
        headers=auth_headers,
        json={
            "reviewed_user_id": test_admin["id"],
            "rating": 4,
        },
    )
    review_id = create_response.json()["id"]

    response = await client.delete(
        f"/api/v1/reviews/{review_id}",
        headers=admin_headers,
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_get_user_reviews(client, test_user, test_admin, auth_headers):
    """GET /users/{id}/reviews → 200, liste des avis reçus."""
    # test_user laisse un avis sur test_admin
    await client.post(
        "/api/v1/reviews",
        headers=auth_headers,
        json={
            "reviewed_user_id": test_admin["id"],
            "rating": 5,
            "comment": "Parfait",
        },
    )

    response = await client.get(f"/api/v1/users/{test_admin['id']}/reviews")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["rating"] == 5
    assert data[0]["reviewer_id"] == test_user["id"]


@pytest.mark.asyncio
async def test_get_user_reviews_not_found(client):
    """GET /users/{id}/reviews avec un utilisateur inexistant → 404."""
    response = await client.get("/api/v1/users/9999/reviews")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_review_updates_user_rating(client, test_admin, auth_headers):
    """Créer un avis met à jour average_rating et total_reviews de l'utilisateur évalué."""
    await client.post(
        "/api/v1/reviews",
        headers=auth_headers,
        json={
            "reviewed_user_id": test_admin["id"],
            "rating": 4,
        },
    )

    profile_response = await client.get(f"/api/v1/users/{test_admin['id']}/profile")
    assert profile_response.status_code == 200
    profile = profile_response.json()
    assert profile["average_rating"] == 4.0
    assert profile["total_reviews"] == 1

"""
API router for user profiles.
"""
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List
import shutil
import os
from pathlib import Path

from app.database import get_db
from app.models import User, Review
from app.schemas.profile import ProfileUpdate, ProfileResponse, PublicProfileResponse
from app.schemas.review import ReviewWithReviewerResponse
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/users", tags=["users"])

# Dossier où sont stockées les photos de profil uploadées
# Créé automatiquement au démarrage si inexistant
UPLOAD_DIR = Path("uploads/profile_pictures")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@router.get("/me/profile", response_model=ProfileResponse)
async def get_my_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get current user's profile."""
    # L'utilisateur est déjà chargé par le middleware JWT — on retourne direct
    return current_user


@router.put("/me/profile", response_model=ProfileResponse)
async def update_my_profile(
    profile_update: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update current user's profile."""
    # On met à jour uniquement les champs fournis (None = non modifié)
    if profile_update.full_name is not None:
        current_user.full_name = profile_update.full_name
    if profile_update.phone is not None:
        current_user.phone = profile_update.phone
    if profile_update.bio is not None:
        current_user.bio = profile_update.bio

    await db.commit()
    await db.refresh(current_user)

    return current_user


@router.post("/me/profile/picture", response_model=ProfileResponse)
async def upload_profile_picture(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Upload profile picture."""
    # On accepte tous les types image/* (jpeg, png, webp, etc.)
    if not file.content_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be an image"
        )

    # Limite à 2MB — on se positionne à la fin du fichier pour obtenir sa taille
    file.file.seek(0, 2)
    file_size = file.file.tell()
    file.file.seek(0)  # On revient au début avant de lire

    if file_size > 2 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size must be less than 2MB"
        )

    # Nom de fichier unique : user_<id>_<timestamp>.<ext>
    # Le timestamp évite les collisions si l'utilisateur change plusieurs fois sa photo
    import time
    ext = file.filename.split(".")[-1] if "." in file.filename else "jpg"
    filename = f"user_{current_user.id}_{int(time.time())}.{ext}"
    file_path = UPLOAD_DIR / filename

    # Copie en streaming — pas de chargement en RAM
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # On stocke le chemin relatif (pas l'URL absolue) pour être indépendant du domaine
    current_user.profile_picture = f"uploads/profile_pictures/{filename}"
    await db.commit()
    await db.refresh(current_user)

    return current_user


@router.get("/{user_id}/profile", response_model=PublicProfileResponse)
async def get_user_profile(
    user_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get public profile of a user."""
    # PublicProfileResponse ne renvoie pas l'email ni le mot de passe — que le profil public
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    return user


@router.get("/{user_id}/reviews", response_model=List[ReviewWithReviewerResponse])
async def get_user_reviews(
    user_id: int,
    skip: int = 0,
    limit: int = 20,
    db: AsyncSession = Depends(get_db)
):
    """Get reviews for a user."""
    # On vérifie que l'utilisateur cible existe avant de chercher ses avis
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    # JOIN pour récupérer les infos du rédacteur en une seule requête
    query = (
        select(Review, User)
        .join(User, Review.reviewer_id == User.id)
        .where(Review.reviewed_user_id == user_id)
        .order_by(Review.created_at.desc())  # Les plus récents en premier
        .offset(skip)
        .limit(limit)
    )

    result = await db.execute(query)
    reviews_with_users = result.all()

    # On construit manuellement la réponse pour inclure les infos du rédacteur
    # (nom + photo) sans exposer toutes ses données
    reviews_response = []
    for review, reviewer in reviews_with_users:
        reviews_response.append(ReviewWithReviewerResponse(
            id=review.id,
            reviewer_id=review.reviewer_id,
            reviewer_name=reviewer.full_name,
            reviewer_picture=reviewer.profile_picture,
            parking_id=review.parking_id,
            rating=review.rating,
            comment=review.comment,
            created_at=review.created_at
        ))

    return reviews_response

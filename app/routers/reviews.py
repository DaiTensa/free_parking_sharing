"""
API router for reviews.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from datetime import datetime, timedelta

from app.database import get_db
from app.models import User, Review
from app.schemas.review import ReviewCreate, ReviewUpdate, ReviewResponse
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.post("", response_model=ReviewResponse, status_code=status.HTTP_201_CREATED)
async def create_review(
    review_data: ReviewCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create a new review."""
    # Règle anti-abus : on ne peut pas s'auto-noter pour gonfler sa réputation
    if review_data.reviewed_user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot review yourself"
        )

    # On vérifie que la cible existe avant de créer l'avis
    result = await db.execute(
        select(User).where(User.id == review_data.reviewed_user_id)
    )
    reviewed_user = result.scalar_one_or_none()

    if not reviewed_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reviewed user not found"
        )

    review = Review(
        reviewer_id=current_user.id,
        reviewed_user_id=review_data.reviewed_user_id,
        parking_id=review_data.parking_id,  # Optionnel : lier l'avis à une place spécifique
        rating=review_data.rating,
        comment=review_data.comment
    )

    db.add(review)
    # flush() persiste l'avis en base sans committer — on peut encore l'annuler si le recalcul échoue
    await db.flush()

    # Recalcul immédiat de la note moyenne après chaque nouvel avis
    # AVG() et COUNT() en une seule requête pour éviter deux allers-retours en BDD
    result = await db.execute(
        select(func.avg(Review.rating), func.count(Review.id))
        .where(Review.reviewed_user_id == review_data.reviewed_user_id)
    )
    avg_rating, total_reviews = result.one()

    reviewed_user.average_rating = float(avg_rating) if avg_rating else 0.0
    reviewed_user.total_reviews = total_reviews

    await db.commit()
    await db.refresh(review)

    return review


@router.get("/{review_id}", response_model=ReviewResponse)
async def get_review(
    review_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a review by ID."""
    result = await db.execute(select(Review).where(Review.id == review_id))
    review = result.scalar_one_or_none()

    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review not found"
        )

    return review


@router.put("/{review_id}", response_model=ReviewResponse)
async def update_review(
    review_id: int,
    review_update: ReviewUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update a review (only within 24 hours of creation)."""
    result = await db.execute(select(Review).where(Review.id == review_id))
    review = result.scalar_one_or_none()

    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review not found"
        )

    # Seul le rédacteur peut modifier son propre avis
    if review.reviewer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only update your own reviews"
        )

    # Fenêtre de modification de 24h — après ça, l'avis est figé
    # replace(tzinfo=None) nécessaire car SQLite stocke sans timezone
    if datetime.now() - review.created_at.replace(tzinfo=None) > timedelta(hours=24):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reviews can only be updated within 24 hours of creation"
        )

    # Mise à jour partielle : seuls les champs fournis sont modifiés
    if review_update.rating is not None:
        review.rating = review_update.rating
    if review_update.comment is not None:
        review.comment = review_update.comment

    await db.flush()

    # Recalcul de la note moyenne après modification (la note a peut-être changé)
    result = await db.execute(
        select(func.avg(Review.rating), func.count(Review.id))
        .where(Review.reviewed_user_id == review.reviewed_user_id)
    )
    avg_rating, total_reviews = result.one()

    result = await db.execute(
        select(User).where(User.id == review.reviewed_user_id)
    )
    reviewed_user = result.scalar_one()
    reviewed_user.average_rating = float(avg_rating) if avg_rating else 0.0
    reviewed_user.total_reviews = total_reviews

    await db.commit()
    await db.refresh(review)

    return review


@router.delete("/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_review(
    review_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Delete a review (only within 24 hours of creation)."""
    result = await db.execute(select(Review).where(Review.id == review_id))
    review = result.scalar_one_or_none()

    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review not found"
        )

    # Même règle que pour la modification : seul le rédacteur peut supprimer
    if review.reviewer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only delete your own reviews"
        )

    # Fenêtre de suppression de 24h — même contrainte que pour la modification
    if datetime.now() - review.created_at.replace(tzinfo=None) > timedelta(hours=24):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reviews can only be deleted within 24 hours of creation"
        )

    # On sauvegarde l'ID avant suppression pour recalculer la note après
    reviewed_user_id = review.reviewed_user_id

    await db.delete(review)
    await db.flush()

    # Recalcul après suppression — si c'était le seul avis, la moyenne revient à 0
    result = await db.execute(
        select(func.avg(Review.rating), func.count(Review.id))
        .where(Review.reviewed_user_id == reviewed_user_id)
    )
    avg_rating, total_reviews = result.one()

    result = await db.execute(
        select(User).where(User.id == reviewed_user_id)
    )
    reviewed_user = result.scalar_one()
    reviewed_user.average_rating = float(avg_rating) if avg_rating else 0.0
    reviewed_user.total_reviews = total_reviews if total_reviews else 0

    await db.commit()

    return None

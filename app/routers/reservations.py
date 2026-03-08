from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.database import get_db
from app.models.reservation import Reservation
from app.models.parking import Parking, ParkingStatus
from app.models.user import User
from app.schemas.reservation import ReservationCreate, ReservationResponse, ReservationRelease, ReservationWithParking
from app.core.dependencies import get_current_active_user

router = APIRouter(prefix="/reservations", tags=["Reservations"])


@router.post("", response_model=ReservationResponse, status_code=status.HTTP_201_CREATED)
async def create_reservation(
    reservation_data: ReservationCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new reservation.

    Args:
        reservation_data: Reservation data
        current_user: Current authenticated user
        db: Database session

    Returns:
        Created reservation

    Raises:
        HTTPException: If parking not found or not available
    """
    # On vérifie d'abord que la place existe vraiment dans la BDD
    result = await db.execute(select(Parking).where(Parking.id == reservation_data.parking_id))
    parking = result.scalar_one_or_none()

    if not parking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Parking with id {reservation_data.parking_id} not found"
        )

    # Règle métier : on ne peut réserver que les places "available"
    # Les places "reserved" ou "occupied" sont déjà prises
    if parking.status != ParkingStatus.AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Parking is not available (status: {parking.status})"
        )

    # Création de la réservation avec statut "reserved" (pas "active" pour éviter la confusion)
    new_reservation = Reservation(
        user_id=current_user.id,
        parking_id=reservation_data.parking_id,
        start_time=reservation_data.start_time,
        end_time=reservation_data.end_time,
        notes=reservation_data.notes,
        status="reserved"
    )

    db.add(new_reservation)

    # On met la place à "occupied" immédiatement — pas besoin d'attendre start_time
    # Logique simplifiée : réserver = occuper
    parking.status = ParkingStatus.OCCUPIED

    await db.commit()
    await db.refresh(new_reservation)

    return new_reservation


@router.post("/release", response_model=ReservationResponse)
async def release_reservation(
    release_data: ReservationRelease,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Release a parking spot (complete the reservation).

    Args:
        release_data: Release data containing parking_id
        current_user: Current authenticated user
        db: Database session

    Returns:
        Updated reservation

    Raises:
        HTTPException: If active reservation not found
    """
    # On cherche UNE réservation active pour CET utilisateur sur CETTE place
    # On ne peut pas libérer la place de quelqu'un d'autre
    query = select(Reservation).where(
        Reservation.user_id == current_user.id,
        Reservation.parking_id == release_data.parking_id,
        Reservation.status == "reserved"
    )
    result = await db.execute(query)
    reservation = result.scalars().first()

    if not reservation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active reservation found for this parking spot"
        )

    # "completed" signifie que la place a été rendue — pas annulée
    reservation.status = "completed"
    # cancelled_at sert ici de timestamp de libération (champ réutilisé)
    reservation.cancelled_at = func.now()

    # On remet la place à "available" pour que les autres puissent la prendre
    parking_result = await db.execute(select(Parking).where(Parking.id == release_data.parking_id))
    parking = parking_result.scalar_one_or_none()

    if parking:
        parking.status = ParkingStatus.AVAILABLE

    await db.commit()
    await db.refresh(reservation)

    return reservation


@router.get("/me", response_model=list[ReservationWithParking])
async def get_my_reservations(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get current user's active reservations.

    Args:
        current_user: Current authenticated user
        db: Database session

    Returns:
        List of active reservations with parking details
    """
    from sqlalchemy.orm import joinedload

    # joinedload charge les données du parking en une seule requête SQL (évite le N+1)
    query = select(Reservation).options(
        joinedload(Reservation.parking)
    ).where(
        Reservation.user_id == current_user.id,
        Reservation.status == "reserved"  # On ne montre que les réservations actives
    ).order_by(Reservation.created_at.desc())

    result = await db.execute(query)
    reservations = result.scalars().all()

    return reservations

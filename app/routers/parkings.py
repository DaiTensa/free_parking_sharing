from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import joinedload
from typing import Optional, List
from app.database import get_db
from app.models.parking import Parking, ParkingStatus
from app.models.reservation import Reservation
from app.models.user import User, UserRole
from app.schemas.parking import (
    ParkingCreate,
    ParkingUpdate,
    ParkingResponse,
    ParkingListResponse
)
from app.core.dependencies import get_current_active_user, require_admin
from app.utils.geolocation import haversine_distance, is_within_radius

router = APIRouter(prefix="/parkings", tags=["Parkings"])


@router.get("", response_model=ParkingListResponse)
async def get_parkings(
    latitude: Optional[float] = Query(None, ge=-90, le=90, description="Center latitude for radius search"),
    longitude: Optional[float] = Query(None, ge=-180, le=180, description="Center longitude for radius search"),
    radius: Optional[float] = Query(None, gt=0, description="Search radius in kilometers"),
    status: Optional[ParkingStatus] = Query(None, description="Filter by parking status"),
    limit: int = Query(50, ge=1, le=100, description="Maximum number of results"),
    offset: int = Query(0, ge=0, description="Number of results to skip"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get list of parking spots with optional filters.
    
    Supports geolocation-based filtering and status filtering.
    
    Args:
        latitude: Center latitude for radius search
        longitude: Center longitude for radius search
        radius: Search radius in kilometers
        status: Filter by parking status
        limit: Maximum number of results
        offset: Pagination offset
        db: Database session
        
    Returns:
        List of parking spots matching the criteria
    """
    # joinedload charge le créateur et les réservations en une seule requête SQL (évite le N+1)
    query = select(Parking).options(
        joinedload(Parking.creator),
        joinedload(Parking.reservations).joinedload(Reservation.user)
    )

    if status:
        query = query.where(Parking.status == status)

    # Count séparé pour la pagination — on ne veut pas le count après filtre géo
    # car le filtre géo est fait en Python (pas en SQL)
    count_query = select(func.count()).select_from(Parking)
    if status:
        count_query = count_query.where(Parking.status == status)

    total_result = await db.execute(count_query)
    total = total_result.scalar()

    query = query.offset(offset).limit(limit)

    result = await db.execute(query)
    # unique() est nécessaire à cause des joinedload qui peuvent dupliquer les lignes
    parkings = result.unique().scalars().all()

    # Filtre géographique en Python avec la formule Haversine
    # On ne fait pas ça en SQL car PostGIS n'est pas activé ici — solution simple et efficace
    if latitude is not None and longitude is not None and radius is not None:
        parkings = [
            p for p in parkings
            if is_within_radius(latitude, longitude, p.latitude, p.longitude, radius)
        ]

    # Ces champs ne sont pas dans le modèle SQLAlchemy — on les injecte dynamiquement
    # pour éviter des requêtes supplémentaires côté Streamlit
    for p in parkings:
        p.creator_name = p.creator.full_name if p.creator else None
        # On cherche la réservation active (une seule à la fois par place)
        reserved_user_name = None
        for reservation in p.reservations:
            if reservation.status == "reserved":
                reserved_user_name = reservation.user.full_name if reservation.user else None
                break
        p.reserved_by_user_name = reserved_user_name

    return ParkingListResponse(total=total, parkings=parkings)


@router.get("/{parking_id}", response_model=ParkingResponse)
async def get_parking(
    parking_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Get details of a specific parking spot.
    
    Args:
        parking_id: ID of the parking spot
        db: Database session
        
    Returns:
        Parking spot details
        
    Raises:
        HTTPException: If parking not found
    """
    result = await db.execute(
        select(Parking)
        .options(
            joinedload(Parking.creator),
            joinedload(Parking.reservations).joinedload(Reservation.user)
        )
        .where(Parking.id == parking_id)
    )
    parking = result.unique().scalar_one_or_none()

    if not parking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Parking with id {parking_id} not found"
        )

    # Même enrichissement que pour la liste — champs calculés injectés dynamiquement
    parking.creator_name = parking.creator.full_name if parking.creator else None
    reserved_user_name = None
    for reservation in parking.reservations:
        if reservation.status == "reserved":
            reserved_user_name = reservation.user.full_name if reservation.user else None
            break
    parking.reserved_by_user_name = reserved_user_name

    return parking


@router.post("", response_model=ParkingResponse, status_code=status.HTTP_201_CREATED)
async def create_parking(
    parking_data: ParkingCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new parking spot.
    
    Requires authentication.
    
    Args:
        parking_data: Parking spot data
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Created parking spot
    """
    new_parking = Parking(
        latitude=parking_data.latitude,
        longitude=parking_data.longitude,
        address=parking_data.address,
        city=parking_data.city,
        postal_code=parking_data.postal_code,
        status=parking_data.status,
        description=parking_data.description,
        created_by_user_id=current_user.id
    )
    
    db.add(new_parking)
    await db.commit()
    await db.refresh(new_parking)
    
    return new_parking


@router.put("/{parking_id}", response_model=ParkingResponse)
async def update_parking(
    parking_id: int,
    parking_data: ParkingUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Update a parking spot.
    
    Requires authentication. Users can only update their own parking spots,
    unless they are admins.
    
    Args:
        parking_id: ID of the parking spot
        parking_data: Updated parking data
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Updated parking spot
        
    Raises:
        HTTPException: If parking not found or user not authorized
    """
    result = await db.execute(select(Parking).where(Parking.id == parking_id))
    parking = result.scalar_one_or_none()
    
    if not parking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Parking with id {parking_id} not found"
        )
    
    # Seul le propriétaire ou un admin peut modifier la place
    # Les autres utilisateurs voient un 403 (pas un 404 — on ne cache pas l'existence)
    if parking.created_by_user_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this parking spot"
        )

    # exclude_unset=True : on ne met à jour que les champs explicitement fournis dans la requête
    # Ça permet des PATCH partiels même avec une route PUT
    update_data = parking_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(parking, field, value)
    
    await db.commit()
    await db.refresh(parking)
    
    return parking


@router.delete("/{parking_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_parking(
    parking_id: int,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a parking spot.
    
    Requires admin role.
    
    Args:
        parking_id: ID of the parking spot
        current_user: Current authenticated admin user
        db: Database session
        
    Raises:
        HTTPException: If parking not found
    """
    result = await db.execute(select(Parking).where(Parking.id == parking_id))
    parking = result.scalar_one_or_none()
    
    if not parking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Parking with id {parking_id} not found"
        )
    
    await db.delete(parking)
    await db.commit()

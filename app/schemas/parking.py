from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime
from enum import Enum


class ParkingStatus(str, Enum):
    """Parking status enumeration."""
    AVAILABLE = "available"
    OCCUPIED = "occupied"
    RESERVED = "reserved"
    INACTIVE = "inactive"


class ParkingBase(BaseModel):
    """Base schema for parking with common fields."""
    latitude: float = Field(..., ge=-90, le=90, description="Latitude coordinate")
    longitude: float = Field(..., ge=-180, le=180, description="Longitude coordinate")
    address: Optional[str] = Field(None, max_length=255)
    city: Optional[str] = Field(None, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    description: Optional[str] = Field(None, max_length=500)
    
    @field_validator('latitude')
    @classmethod
    def validate_latitude(cls, v):
        if not -90 <= v <= 90:
            raise ValueError('Latitude must be between -90 and 90')
        return v
    
    @field_validator('longitude')
    @classmethod
    def validate_longitude(cls, v):
        if not -180 <= v <= 180:
            raise ValueError('Longitude must be between -180 and 180')
        return v


class ParkingCreate(ParkingBase):
    """Schema for creating a new parking spot."""
    status: ParkingStatus = Field(default=ParkingStatus.AVAILABLE)


class ParkingUpdate(BaseModel):
    """Schema for updating a parking spot."""
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    address: Optional[str] = Field(None, max_length=255)
    city: Optional[str] = Field(None, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    status: Optional[ParkingStatus] = None
    description: Optional[str] = Field(None, max_length=500)


class ParkingResponse(ParkingBase):
    """
    Schema de réponse pour une place de parking.
    creator_name et reserved_by_user_name sont des champs calculés —
    ils ne viennent pas directement de la table parkings mais des JOINs
    effectués dans le router (voir parkings.py).
    """
    id: int
    status: ParkingStatus
    creator_name: Optional[str] = None           # Nom du créateur (depuis users.full_name)
    reserved_by_user_name: Optional[str] = None  # Nom du réservant actuel (si occupé)
    created_at: datetime

    class Config:
        from_attributes = True


class ParkingListResponse(BaseModel):
    """Schema for paginated parking list response."""
    total: int
    parkings: list[ParkingResponse]
    
    class Config:
        from_attributes = True

"""
Pydantic schemas for reservations.
"""
from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class ReservationCreate(BaseModel):
    """Schema for creating a reservation."""
    parking_id: int
    start_time: datetime
    end_time: datetime
    notes: Optional[str] = None
    
    class Config:
        from_attributes = True


class ReservationResponse(BaseModel):
    """Schema for reservation response."""
    id: int
    user_id: int
    parking_id: int
    start_time: datetime
    end_time: datetime
    status: str
    notes: Optional[str]
    created_at: datetime
    cancelled_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class ReservationRelease(BaseModel):
    """Schema for releasing a reservation."""
    parking_id: int


from app.schemas.parking import ParkingResponse

class ReservationWithParking(ReservationResponse):
    """Schema for reservation with parking details."""
    parking: ParkingResponse

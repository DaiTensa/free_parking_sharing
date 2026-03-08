from sqlalchemy import Column, Integer, String, Float, DateTime, Enum as SQLEnum, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
from typing import Optional
from app.database import Base


class ParkingStatus(str, enum.Enum):
    """
    Statuts possibles d'une place de parking.
    - AVAILABLE : libre, peut être réservée
    - OCCUPIED  : quelqu'un l'utilise (via une réservation active)
    - RESERVED  : marquée comme réservée (non utilisé actuellement — OCCUPIED prend ce rôle)
    - INACTIVE  : désactivée par l'admin ou le propriétaire
    """
    AVAILABLE = "available"
    OCCUPIED = "occupied"
    RESERVED = "reserved"
    INACTIVE = "inactive"


class Parking(Base):
    """
    SQLAlchemy model for parking spots.
    
    Represents a parking spot with geolocation and status information.
    """
    __tablename__ = "parkings"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    
    # Geolocation
    latitude = Column(Float, nullable=False, index=True)
    longitude = Column(Float, nullable=False, index=True)
    
    # Address information
    address = Column(String(255), nullable=True)
    city = Column(String(100), nullable=True)
    postal_code = Column(String(20), nullable=True)
    
    # Parking details
    status = Column(
        SQLEnum(ParkingStatus),
        default=ParkingStatus.AVAILABLE,
        nullable=False,
        index=True
    )
    description = Column(String(500), nullable=True)
    
    # User who created the parking spot
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    
    # Relationships
    creator = relationship("User", back_populates="parkings", foreign_keys=[created_by_user_id])
    reviews = relationship("Review", back_populates="parking")
    reservations = relationship("Reservation", back_populates="parking")
    
    
    def __repr__(self):
        return f"<Parking(id={self.id}, address={self.address}, status={self.status})>"

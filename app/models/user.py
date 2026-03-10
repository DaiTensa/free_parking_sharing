"""
User model for authentication and user management.
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Float, Text, Enum as SAEnum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.database import Base


class UserRole:
    """
    Rôles utilisateur — simple classe de constantes (pas un enum SQLAlchemy).
    - USER  : accès normal (créer/modifier ses propres parkings, réserver)
    - ADMIN : accès total (supprimer n'importe quelle place, voir tout)
    """
    USER = "USER"
    ADMIN = "ADMIN"


class User(Base):
    """User model for authentication and profiles."""
    
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=True)
    
    # Profile fields
    phone = Column(String(20), nullable=True)
    bio = Column(Text, nullable=True)
    profile_picture = Column(String(255), nullable=True)  # URL or path to profile picture
    
    # Rating statistics
    average_rating = Column(Float, default=0.0, nullable=False)
    total_reviews = Column(Integer, default=0, nullable=False)
    
    # User status and role
    role = Column(SAEnum('USER', 'ADMIN', name='userrole', create_type=False), default=UserRole.USER, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    parkings = relationship("Parking", back_populates="creator", foreign_keys="Parking.created_by_user_id")
    reservations = relationship("Reservation", back_populates="user")
    reviews_given = relationship("Review", foreign_keys="Review.reviewer_id", back_populates="reviewer")
    reviews_received = relationship("Review", foreign_keys="Review.reviewed_user_id", back_populates="reviewed_user")
    
    def __repr__(self):
        return f"<User(id={self.id}, email={self.email}, role={self.role})>"

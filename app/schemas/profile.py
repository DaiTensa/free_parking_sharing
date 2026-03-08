"""
Pydantic schemas for user profiles.
"""
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime


class ProfileUpdate(BaseModel):
    """Schema for updating user profile."""
    full_name: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=20)
    bio: Optional[str] = Field(None, max_length=500)
    
    class Config:
        from_attributes = True


class ProfileResponse(BaseModel):
    """Schema for user profile response."""
    id: int
    email: EmailStr
    full_name: Optional[str]
    phone: Optional[str]
    bio: Optional[str]
    profile_picture: Optional[str]
    average_rating: float
    total_reviews: int
    role: str
    created_at: datetime
    
    class Config:
        from_attributes = True


class PublicProfileResponse(BaseModel):
    """Schema for public user profile (limited information)."""
    id: int
    full_name: Optional[str]
    bio: Optional[str]
    profile_picture: Optional[str]
    average_rating: float
    total_reviews: int
    created_at: datetime
    
    class Config:
        from_attributes = True

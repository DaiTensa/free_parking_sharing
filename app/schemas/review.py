"""
Pydantic schemas for reviews.
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class ReviewCreate(BaseModel):
    """Schema for creating a review."""
    reviewed_user_id: int
    parking_id: Optional[int] = None
    rating: int = Field(..., ge=1, le=5, description="Rating from 1 to 5 stars")
    comment: Optional[str] = Field(None, max_length=500)
    
    class Config:
        from_attributes = True


class ReviewUpdate(BaseModel):
    """Schema for updating a review."""
    rating: Optional[int] = Field(None, ge=1, le=5)
    comment: Optional[str] = Field(None, max_length=500)
    
    class Config:
        from_attributes = True


class ReviewResponse(BaseModel):
    """Schema for review response."""
    id: int
    reviewer_id: int
    reviewed_user_id: int
    parking_id: Optional[int]
    rating: int
    comment: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class ReviewWithReviewerResponse(BaseModel):
    """Schema for review with reviewer information."""
    id: int
    reviewer_id: int
    reviewer_name: Optional[str]
    reviewer_picture: Optional[str]
    parking_id: Optional[int]
    rating: int
    comment: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True

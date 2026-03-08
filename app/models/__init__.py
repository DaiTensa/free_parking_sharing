# Import all models here for easier access
from app.models.user import User, UserRole
from app.models.parking import Parking, ParkingStatus
from app.models.review import Review
from app.models.reservation import Reservation
from app.models.pbf_metadata import PBFMetadata

__all__ = ["User", "UserRole", "Parking", "ParkingStatus", "Review", "Reservation", "PBFMetadata"]

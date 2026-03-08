import pytest
from app.utils.geolocation import haversine_distance, is_within_radius, validate_coordinates


def test_haversine_distance():
    """Test Haversine distance calculation."""
    # Distance between Paris and Lyon (approx 392 km)
    paris_lat, paris_lon = 48.8566, 2.3522
    lyon_lat, lyon_lon = 45.7640, 4.8357
    
    distance = haversine_distance(paris_lat, paris_lon, lyon_lat, lyon_lon)
    
    # Should be approximately 392 km
    assert 390 < distance < 395


def test_haversine_same_point():
    """Test Haversine distance for same point."""
    distance = haversine_distance(48.8566, 2.3522, 48.8566, 2.3522)
    assert distance == 0


def test_is_within_radius_true():
    """Test point within radius."""
    # Two points in Paris, about 2 km apart
    result = is_within_radius(48.8566, 2.3522, 48.8606, 2.3376, 5)
    assert result is True


def test_is_within_radius_false():
    """Test point outside radius."""
    # Paris to Lyon with 10 km radius
    result = is_within_radius(48.8566, 2.3522, 45.7640, 4.8357, 10)
    assert result is False


def test_validate_coordinates_valid():
    """Test valid coordinates."""
    is_valid, message = validate_coordinates(48.8566, 2.3522)
    assert is_valid is True
    assert message == ""


def test_validate_coordinates_invalid_latitude():
    """Test invalid latitude."""
    is_valid, message = validate_coordinates(100, 2.3522)
    assert is_valid is False
    assert "Latitude" in message


def test_validate_coordinates_invalid_longitude():
    """Test invalid longitude."""
    is_valid, message = validate_coordinates(48.8566, 200)
    assert is_valid is False
    assert "Longitude" in message

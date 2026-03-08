"""
Geocoding service using self-hosted Nominatim server.
Provides forward and reverse geocoding functionality.
"""
import os
import requests
from typing import Optional, Dict, Any

# Configuration
NOMINATIM_BASE_URL = os.environ.get("NOMINATIM_URL", "http://localhost:8082")
TIMEOUT = 5  # seconds


def reverse_geocode(lat: float, lon: float) -> Optional[Dict[str, Any]]:
    """
    Convert GPS coordinates to address (reverse geocoding).
    
    Args:
        lat: Latitude
        lon: Longitude
        
    Returns:
        Dictionary with address components:
        - street_number: House number
        - street_name: Street name
        - city: City name
        - postal_code: Postal code
        - display_name: Full formatted address
        - latitude: Latitude (from response)
        - longitude: Longitude (from response)
        
        Returns None if geocoding fails.
    """
    try:
        url = f"{NOMINATIM_BASE_URL}/reverse"
        params = {
            "lat": lat,
            "lon": lon,
            "format": "json",
            "addressdetails": 1
        }
        
        response = requests.get(url, params=params, timeout=TIMEOUT)
        
        if not response.ok:
            raise Exception(f"HTTP error! status: {response.status_code}")
        
        data = response.json()
        address = data.get("address", {})
        
        return {
            "street_number": address.get("house_number", ""),
            "street_name": address.get("road", ""),
            "city": address.get("city") or address.get("town") or address.get("village", ""),
            "postal_code": address.get("postcode", ""),
            "display_name": data.get("display_name", ""),
            "latitude": float(data.get("lat", lat)),
            "longitude": float(data.get("lon", lon))
        }
        
    except requests.exceptions.Timeout:
        raise Exception("Le serveur de géocodage ne répond pas (timeout)")
    except requests.exceptions.ConnectionError:
        raise Exception("Impossible de se connecter au serveur de géocodage. Vérifiez que le serveur Nominatim est démarré.")
    except Exception as e:
        raise Exception(f"Erreur de géocodage inverse: {str(e)}")


def geocode_address(query: str) -> Optional[Dict[str, Any]]:
    """
    Convert address to GPS coordinates (forward geocoding).
    
    Args:
        query: Address string to geocode (e.g., "Place de la République, Lille, France")
        
    Returns:
        Dictionary with:
        - lat: Latitude
        - lon: Longitude
        - display_name: Full formatted address
        
        Returns None if no results found.
    """
    try:
        url = f"{NOMINATIM_BASE_URL}/search"
        params = {
            "limit": 1,
            "countrycodes": "fr",
            "format": "json",
            "q": query,
            "addressdetails": 1
        }
        
        response = requests.get(url, params=params, timeout=TIMEOUT)
        
        if not response.ok:
            raise Exception(f"HTTP error! status: {response.status_code}")
        
        data = response.json()
        
        if data and len(data) > 0:
            # Return first result
            result = data[0]
            return {
                "lat": float(result["lat"]),
                "lon": float(result["lon"]),
                "display_name": result.get("display_name", "")
            }
        
        return None
        
    except requests.exceptions.Timeout:
        raise Exception("Le serveur de géocodage ne répond pas (timeout)")
    except requests.exceptions.ConnectionError:
        raise Exception("Impossible de se connecter au serveur de géocodage. Vérifiez que le serveur Nominatim est démarré.")
    except Exception as e:
        raise Exception(f"Erreur de géocodage: {str(e)}")

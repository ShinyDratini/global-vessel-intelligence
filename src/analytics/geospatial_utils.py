"""
Global Vessel Intelligence System (GVIS)

Geospatial utility functions for maritime
trajectory and movement analytics.
"""

import math


EARTH_RADIUS_KM = 6371.0088
KM_PER_NAUTICAL_MILE = 1.852


def validate_coordinates(latitude, longitude):
    """Validate geographic coordinates."""

    if not math.isfinite(latitude):
        raise ValueError("Latitude must be finite.")

    if not math.isfinite(longitude):
        raise ValueError("Longitude must be finite.")

    if not -90 <= latitude <= 90:
        raise ValueError("Latitude must be between -90 and 90.")

    if not -180 <= longitude <= 180:
        raise ValueError("Longitude must be between -180 and 180.")


def haversine_distance_km(lat1, lon1, lat2, lon2):
    """Calculate great-circle distance in kilometres."""

    validate_coordinates(lat1, lon1)
    validate_coordinates(lat2, lon2)

    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)

    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1_rad)
        * math.cos(lat2_rad)
        * math.sin(delta_lon / 2) ** 2
    )

    # Protect against floating-point rounding errors
    a = max(0.0, min(1.0, a))

    c = 2 * math.asin(math.sqrt(a))

    return EARTH_RADIUS_KM * c


def haversine_distance_nm(lat1, lon1, lat2, lon2):
    """Calculate great-circle distance in nautical miles."""

    distance_km = haversine_distance_km(
        lat1, lon1, lat2, lon2
    )

    return distance_km / KM_PER_NAUTICAL_MILE


def calculate_implied_speed(distance_nm, elapsed_hours):
    """Calculate implied speed in knots."""

    if not math.isfinite(distance_nm) or distance_nm < 0:
        raise ValueError("Distance must be finite and non-negative.")

    if not math.isfinite(elapsed_hours) or elapsed_hours <= 0:
        raise ValueError("Elapsed time must be finite and positive.")

    return distance_nm / elapsed_hours


def calculate_initial_bearing(lat1, lon1, lat2, lon2):
    """Calculate initial bearing in degrees clockwise from north."""

    validate_coordinates(lat1, lon1)
    validate_coordinates(lat2, lon2)

    if haversine_distance_km(lat1, lon1, lat2, lon2) < 1e-9:
        return None

    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lon = math.radians(lon2 - lon1)

    x = math.sin(delta_lon) * math.cos(lat2_rad)

    y = (
        math.cos(lat1_rad) * math.sin(lat2_rad)
        - math.sin(lat1_rad)
        * math.cos(lat2_rad)
        * math.cos(delta_lon)
    )

    if math.hypot(x, y) < 1e-12:
        return None

    bearing = math.degrees(math.atan2(x, y))

    return (bearing + 360) % 360
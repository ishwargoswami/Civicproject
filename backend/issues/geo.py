"""Distance maths that behaves the same on PostgreSQL and SQLite (no PostGIS)."""
import math

METERS_PER_DEGREE = 111_000.0


def haversine_meters(lat1, lng1, lat2, lng2):
    """Great-circle distance between two points in meters."""
    earth_radius_m = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return earth_radius_m * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def bounding_box(lat, lng, radius_m):
    """Return ORM filters for the square that contains the search circle."""
    lat_delta = radius_m / METERS_PER_DEGREE
    cos_lat = max(abs(math.cos(math.radians(lat))), 0.01)
    lng_delta = radius_m / (METERS_PER_DEGREE * cos_lat)
    return {
        'latitude__range': (lat - lat_delta, lat + lat_delta),
        'longitude__range': (lng - lng_delta, lng + lng_delta),
    }

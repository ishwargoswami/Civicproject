"""Local first: which issues belong to a place on the map.

A place is a point and a radius, never a name: Gujarat alone has two Mandvis.
"""
import math

from django.db.models import Count, F, FloatField, Q
from django.db.models.functions import Abs, Cast
from rest_framework.exceptions import ValidationError

from .geo import METERS_PER_DEGREE, bounding_box

MAX_RADIUS_KM = 100
DEFAULT_RADIUS_KM = 25
# "Your area" grows through these until it holds enough to be worth reading.
RADIUS_STEPS_KM = (10, 25, 50, 100)
ENOUGH_ISSUES = 5


def parse_point(params):
    """Read lat/lng from query parameters or raise a 400."""
    try:
        lat, lng = float(params['lat']), float(params['lng'])
    except (KeyError, TypeError, ValueError):
        raise ValidationError({'detail': 'lat and lng must be valid numbers.'})
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise ValidationError(
            {'detail': 'Latitude must be -90..90 and longitude must be -180..180.'}
        )
    return lat, lng


def parse_radius(raw, *, maximum):
    try:
        radius = float(raw)
    except (TypeError, ValueError):
        radius = math.nan
    if not 0 < radius <= maximum:
        raise ValidationError({'detail': f'The radius must be between 1 and {maximum:g}.'})
    return radius


def parse_area(params):
    """``(lat, lng, radius_km)``, or None when the whole country is wanted.

    Rounded to about a kilometre, so neighbours share one cached answer.
    """
    if not (params.get('lat') and params.get('lng')):
        return None
    lat, lng = parse_point(params)
    radius = parse_radius(params.get('radius', DEFAULT_RADIUS_KM), maximum=MAX_RADIUS_KM)
    return round(lat, 2), round(lng, 2), radius


def area_filters(area, prefix=''):
    if area is None:
        return {}
    lat, lng, radius_km = area
    return {f'{prefix}{key}': value
            for key, value in bounding_box(lat, lng, radius_km * 1000).items()}


def service_area(holder):
    """The part of the map an official or organisation serves; None is everywhere."""
    if holder.area_latitude is None or holder.area_longitude is None:
        return None
    return holder.area_latitude, holder.area_longitude, holder.area_radius_km


def serving(queryset, issue):
    """Officials or organisations whose service area contains the issue."""
    point = issue.coordinates
    if point is None:
        return queryset
    lat, lng = point['latitude'], point['longitude']
    reach = Cast('area_radius_km', FloatField()) * 1000 / METERS_PER_DEGREE
    cos_lat = max(abs(math.cos(math.radians(lat))), 0.01)
    return queryset.annotate(
        lat_gap=Abs(F('area_latitude') - lat),
        lng_gap=Abs(F('area_longitude') - lng) * cos_lat,
        reach=reach,
    ).filter(
        Q(area_latitude=None) | Q(area_longitude=None)
        | Q(lat_gap__lte=F('reach'), lng_gap__lte=F('reach'))
    )


def suggest_radius(queryset, lat, lng):
    """The smallest radius with enough issues, and how many it holds."""
    counts = queryset.aggregate(**{
        f'within_{km}': Count('pk', filter=Q(**bounding_box(lat, lng, km * 1000)))
        for km in RADIUS_STEPS_KM
    })
    for km in RADIUS_STEPS_KM:
        if counts[f'within_{km}'] >= ENOUGH_ISSUES:
            break
    return {'radius': km, 'count': counts[f'within_{km}']}

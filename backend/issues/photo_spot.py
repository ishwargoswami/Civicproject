"""Every photo is taken live at the place of the problem.

The app opens the camera itself and offers no gallery. With each photo it sends
where the phone was at that moment (``photo_spot``: "latitude,longitude,accuracy
in metres"). That position is compared with the pin and then forgotten. A changed
app could still invent one, so this makes old pictures harder to use, not
impossible; the reporter's own check of the repair stays the real proof.
"""
from rest_framework.exceptions import ValidationError

from .constants import MAX_PHOTO_DISTANCE_M, MAX_PHOTO_INACCURACY_M
from .geo import haversine_meters
from .uploads import validate_uploaded_image

NOT_LIVE = 'Take the photo with the camera in this app, with location switched on.'


def _parse(spot):
    try:
        latitude, longitude, accuracy = (float(part) for part in str(spot).split(','))
    except ValueError:
        raise ValidationError(NOT_LIVE)
    # Comparisons with "nan" are false, so it is refused here too.
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180 and accuracy >= 0):
        raise ValidationError(NOT_LIVE)
    return latitude, longitude, accuracy


def check_spots(photo_count, spots, *, latitude, longitude):
    """Refuse photos without a position, or taken too far from the pin."""
    if len(spots) != photo_count:
        raise ValidationError(NOT_LIVE)
    for spot in spots:
        photo_latitude, photo_longitude, accuracy = _parse(spot)
        if accuracy > MAX_PHOTO_INACCURACY_M:
            raise ValidationError(
                'Your phone does not know exactly where you are. Switch on GPS, step '
                'outside and take the photo again.')
        if latitude is None or longitude is None:
            continue  # an old report without a pin: there is nothing to compare with
        distance = haversine_meters(
            float(latitude), float(longitude), photo_latitude, photo_longitude)
        if distance - accuracy > MAX_PHOTO_DISTANCE_M:
            away = f'{distance / 1000:.1f} km' if distance >= 1000 else f'{distance:.0f} m'
            raise ValidationError(
                f'This photo was taken about {away} from the pin. Take it at the place itself.')


def photo_at(issue, request, field='photo'):
    """The checked photo sent with an answer about ``issue``, or None."""
    photo = request.FILES.get(field)
    if photo is None:
        return None
    check_spots(
        1, request.data.getlist('photo_spot'),
        latitude=issue.latitude, longitude=issue.longitude)
    return validate_uploaded_image(photo, field_name=field)

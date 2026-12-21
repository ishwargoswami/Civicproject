"""Core-loop business logic for issues: SLA, status history, support, verification, nearby."""
import math
import os
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Count
from django.utils import timezone
from PIL import Image, UnidentifiedImageError
from rest_framework.exceptions import PermissionDenied, ValidationError

from .constants import (
    ALLOWED_IMAGE_EXTENSIONS,
    ALLOWED_IMAGE_FORMATS,
    CANONICAL_CATEGORY_SPECS,
    DEFAULT_SLA_DAYS,
    LEGACY_CATEGORY_ID_MAP,
    LEGACY_CATEGORY_SLUG_MAP,
    MAX_UPLOAD_SIZE_BYTES,
    OFFICIAL_ROLES,
    OPEN_STATUSES,
    SLA_DAYS_BY_CATEGORY,
)
from .models import (
    Issue,
    IssueCategory,
    IssueImage,
    IssueStatusHistory,
    IssueSubscription,
    IssueSupport,
    IssueTimeline,
    IssueVerification,
)


def is_official_or_admin(user):
    """Return True if user is an admin/staff/superuser or a verified official."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff or user.is_superuser or getattr(user, 'role', None) == 'admin':
        return True
    return getattr(user, 'role', None) == 'official' and bool(getattr(user, 'is_verified', False))


def get_sla_days(category_slug):
    """Return SLA days for a canonical category slug."""
    return SLA_DAYS_BY_CATEGORY.get(category_slug, DEFAULT_SLA_DAYS)


def compute_sla_due_at(category_slug, from_time=None):
    """Compute SLA deadline timestamp from creation time and category SLA."""
    base = from_time or timezone.now()
    return base + timedelta(days=get_sla_days(category_slug))


def resolve_category(raw_value):
    """Resolve a canonical slug, legacy slug, or ID to a canonical IssueCategory."""
    if isinstance(raw_value, IssueCategory):
        if raw_value.slug in CANONICAL_CATEGORY_SPECS:
            return raw_value
        mapped_slug = LEGACY_CATEGORY_SLUG_MAP.get(raw_value.slug)
        if mapped_slug:
            canonical = IssueCategory.objects.filter(slug=mapped_slug).first()
            if canonical:
                return canonical
        return raw_value

    if raw_value is None or str(raw_value).strip() == '':
        raise ValidationError('Please select a valid issue category.')

    text = str(raw_value).strip()
    lower = text.lower()

    if lower in CANONICAL_CATEGORY_SPECS:
        cat = IssueCategory.objects.filter(slug=lower).first()
        if cat:
            return cat

    if lower in LEGACY_CATEGORY_SLUG_MAP:
        mapped_slug = LEGACY_CATEGORY_SLUG_MAP[lower]
        cat = IssueCategory.objects.filter(slug=mapped_slug).first()
        if cat:
            return cat

    if text.isdigit():
        pk = int(text)
        cat = IssueCategory.objects.filter(pk=pk).first()
        if cat:
            if cat.slug in CANONICAL_CATEGORY_SPECS:
                return cat
            mapped_slug = LEGACY_CATEGORY_SLUG_MAP.get(cat.slug)
            if mapped_slug:
                canonical = IssueCategory.objects.filter(slug=mapped_slug).first()
                if canonical:
                    return canonical
            return cat
        mapped_slug = LEGACY_CATEGORY_ID_MAP.get(pk)
        if mapped_slug:
            canonical = IssueCategory.objects.filter(slug=mapped_slug).first()
            if canonical:
                return canonical

    raise ValidationError(
        'Please select a valid issue category (road_pothole, garbage, water_drainage, or streetlight).'
    )


def validate_uploaded_image(uploaded_file, field_name='photo'):
    """Validate uploaded image size, extension, and actual image payload."""
    if uploaded_file is None:
        return None

    size = getattr(uploaded_file, 'size', None)
    if size is not None and size > MAX_UPLOAD_SIZE_BYTES:
        raise ValidationError(
            {field_name: 'Photo must be 5 MB or smaller.'}
        )

    filename = getattr(uploaded_file, 'name', '') or ''
    ext = os.path.splitext(filename)[1].lower()
    if ext and ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            {field_name: 'Please upload a JPEG, PNG, or WebP image.'}
        )

    try:
        import warnings as py_warnings
        from ai.photo_quality import SAFE_MAX_IMAGE_PIXELS, strip_exif_from_image_file

        uploaded_file.seek(0)
        with py_warnings.catch_warnings():
            py_warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(uploaded_file) as img:
                img_format = (img.format or '').upper()
                raw_w, raw_h = img.size
                if raw_w <= 0 or raw_h <= 0 or (raw_w * raw_h) > SAFE_MAX_IMAGE_PIXELS:
                    raise ValidationError(
                        {field_name: 'Photo dimensions exceed the 40-megapixel safety limit.'}
                    )
                img.verify()
        uploaded_file.seek(0)
    except ValidationError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ValidationError(
            {field_name: 'Photo dimensions exceed the 40-megapixel safety limit.'}
        )
    except (UnidentifiedImageError, OSError, ValueError):
        raise ValidationError(
            {field_name: 'The uploaded file is not a valid image.'}
        )

    if img_format not in ALLOWED_IMAGE_FORMATS:
        raise ValidationError(
            {field_name: 'Please upload a JPEG, PNG, or WebP image.'}
        )

    return strip_exif_from_image_file(uploaded_file, field_name=field_name)


@transaction.atomic
def create_issue_with_history(
    *,
    reported_by,
    category,
    title,
    description,
    priority='medium',
    latitude=None,
    longitude=None,
    accuracy_m=None,
    area='',
    address='',
    before_photo=None,
    images=None,
    tags=None,
):
    """Create an issue in 'reported' status with SLA and initial history row."""
    resolved_category = resolve_category(category)
    sla_due_at = compute_sla_due_at(resolved_category.slug)

    if (
        latitude is not None
        and longitude is not None
        and float(latitude) == 0.0
        and float(longitude) == 0.0
    ):
        latitude = None
        longitude = None
        accuracy_m = None

    issue = Issue.objects.create(
        title=title,
        description=description,
        category=resolved_category,
        priority=priority,
        status='reported',
        latitude=latitude,
        longitude=longitude,
        accuracy_m=accuracy_m,
        area=area or '',
        address=address or '',
        before_photo=before_photo,
        reported_by=reported_by,
        sla_due_at=sla_due_at,
        tags=tags if tags is not None else [],
    )

    for image_file in images or []:
        if hasattr(image_file, 'seek'):
            image_file.seek(0)
        IssueImage.objects.create(
            issue=issue,
            image=image_file,
            uploaded_by=reported_by,
        )

    IssueStatusHistory.objects.create(
        issue=issue,
        from_status=None,
        to_status='reported',
        actor=reported_by,
        note='Issue reported',
    )

    IssueTimeline.objects.create(
        issue=issue,
        event_type='created',
        description=f'Issue "{issue.title}" was reported',
        user=reported_by,
    )

    IssueSubscription.objects.get_or_create(
        issue=issue,
        user=reported_by,
    )

    return issue


@transaction.atomic
def transition_issue_status(
    issue,
    *,
    to_status,
    actor=None,
    note='',
    assigned_to=None,
    official_token=None,
    after_photo=None,
):
    """Perform a validated status transition and always record IssueStatusHistory."""
    valid_statuses = dict(Issue.STATUS_CHOICES)
    if to_status not in valid_statuses:
        raise ValidationError(
            f'Invalid status "{to_status}". Choose one of: {", ".join(valid_statuses)}.'
        )

    old_status = issue.status
    issue.status = to_status

    if to_status in ('resolved', 'closed'):
        issue.resolved_at = timezone.now()
    elif to_status == 'reopened':
        issue.resolved_at = None

    if assigned_to is not None:
        issue.assigned_to = assigned_to
    if official_token is not None:
        issue.official_token = official_token
    if after_photo is not None:
        issue.after_photo = after_photo

    issue.save()

    history_note = (note or '').strip() or f'Status changed from {old_status} to {to_status}'
    history = IssueStatusHistory.objects.create(
        issue=issue,
        from_status=old_status,
        to_status=to_status,
        actor=actor,
        note=history_note,
    )

    if actor is not None:
        IssueTimeline.objects.create(
            issue=issue,
            event_type='status_changed',
            description=history_note,
            user=actor,
            metadata={'old_status': old_status, 'new_status': to_status},
        )

    return history


def support_issue(issue, user):
    """Idempotently record a user's support for an issue."""
    try:
        with transaction.atomic():
            _, created = IssueSupport.objects.get_or_create(issue=issue, user=user)
    except IntegrityError:
        created = False
    supporter_count = IssueSupport.objects.filter(issue=issue).count()
    return created, supporter_count


def unsupport_issue(issue, user):
    """Remove only the requesting user's support for an issue."""
    deleted, _ = IssueSupport.objects.filter(issue=issue, user=user).delete()
    supporter_count = IssueSupport.objects.filter(issue=issue).count()
    return deleted > 0, supporter_count


@transaction.atomic
def verify_issue_resolution(
    issue,
    *,
    user,
    actually_fixed,
    photo=None,
    note='',
):
    """Record citizen verification on a resolved issue and apply status rules.

    Rules:
    - Only allowed when issue.status == 'resolved' (400 otherwise).
    - Only the reporter or an existing supporter can verify (403 otherwise).
    - One verification per user per resolution cycle (400 on repeat).
    - actually_fixed=False reopens the issue with a history entry.
    - actually_fixed=True from the reporter closes the issue.
    - actually_fixed=True from a supporter is recorded without closing alone.
    """
    if issue.status != 'resolved':
        raise ValidationError('Only resolved issues can be verified.')

    is_reporter = user == issue.reported_by
    is_supporter = IssueSupport.objects.filter(issue=issue, user=user).exists()
    if not (is_reporter or is_supporter):
        raise PermissionDenied(
            'Only the issue reporter or supporters can verify whether the fix worked.'
        )

    cycle = max(
        1,
        IssueStatusHistory.objects.filter(
            issue=issue, to_status='resolved'
        ).count(),
    )

    if IssueVerification.objects.filter(
        issue=issue, user=user, cycle=cycle
    ).exists():
        raise ValidationError(
            'You have already verified this resolution.'
        )

    if photo is not None:
        photo = validate_uploaded_image(photo, field_name='photo')

    verification = IssueVerification.objects.create(
        issue=issue,
        user=user,
        cycle=cycle,
        actually_fixed=actually_fixed,
        photo=photo,
        note=(note or '').strip(),
    )

    if not actually_fixed:
        reopen_note = (note or '').strip() or 'Citizen verification reported the issue is not fixed.'
        transition_issue_status(
            issue,
            to_status='reopened',
            actor=user,
            note=reopen_note,
        )
    elif is_reporter:
        close_note = (note or '').strip() or 'Reporter confirmed the issue is fixed.'
        transition_issue_status(
            issue,
            to_status='closed',
            actor=user,
            note=close_note,
        )

    return verification


def haversine_meters(lat1, lng1, lat2, lng2):
    """Compute great-circle distance between two lat/lng points in meters."""
    earth_radius_m = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return earth_radius_m * c


def find_nearby_issues(*, lat, lng, category, radius_m=200.0):
    """Find open issues in the same category within radius_m, nearest first.

    Uses a SQL bounding box followed by Haversine filtering so it runs
    identically on PostgreSQL and SQLite without PostGIS.
    """
    lat_delta = radius_m / 111_000.0
    cos_lat = max(abs(math.cos(math.radians(lat))), 0.01)
    lng_delta = radius_m / (111_000.0 * cos_lat)

    candidates = (
        Issue.objects.select_related('category', 'reported_by', 'assigned_to')
        .prefetch_related('images')
        .annotate(supporter_count=Count('supports', distinct=True))
        .filter(
            category=category,
            status__in=OPEN_STATUSES,
            latitude__isnull=False,
            longitude__isnull=False,
            latitude__range=(lat - lat_delta, lat + lat_delta),
            longitude__range=(lng - lng_delta, lng + lng_delta),
        )
        .exclude(latitude=0, longitude=0)
    )

    matches = []
    for issue in candidates:
        dist = haversine_meters(
            lat, lng, float(issue.latitude), float(issue.longitude)
        )
        if dist <= radius_m:
            issue.distance_m = round(dist, 1)
            matches.append(issue)

    matches.sort(key=lambda item: item.distance_m)
    return matches

"""Category lookup and per-category deadlines."""
from datetime import timedelta

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .constants import (
    CANONICAL_CATEGORY_SPECS,
    DEFAULT_SLA_DAYS,
    LEGACY_CATEGORY_ID_MAP,
    LEGACY_CATEGORY_SLUG_MAP,
    SLA_DAYS_BY_CATEGORY,
)
from .models import IssueCategory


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

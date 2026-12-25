"""Tell people when a target date has passed: whoever has the issue, then whoever gave it.

Nobody is told twice about the same date, also when several processes check at once.
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from . import notify
from .constants import GIVER_ALERT_AFTER_DAYS
from .models import Handover

logger = logging.getLogger(__name__)

BATCH_SIZE = 100


def _giver(step):
    """The official who passed it on. None when the holder took it on themselves."""
    if step.organization_id:
        return step.issue.assigned_to
    before = (
        Handover.objects.filter(issue=step.issue_id, source='app', pk__lt=step.pk)
        .exclude(user=None).exclude(user=step.user_id)
        .select_related('user').order_by('-pk').first()
    )
    return before and before.user


def _claim(step, field):
    """True for the one process that may send this alert."""
    return Handover.objects.filter(
        pk=step.pk, ended_at=None, **{field: None}
    ).update(**{field: timezone.now()}) == 1


def send_late_alerts():
    """Returns how many turns were found late since the last check."""
    now = timezone.now()
    turns = Handover.objects.filter(
        ended_at=None, source='app', target_at__lt=now, issue__is_hidden=False,
    ).select_related('issue__assigned_to', 'user', 'organization').order_by('target_at')

    # A holder who explained the delay is only told again after the new date.
    for_holder = turns.filter(holder_alerted_at=None).filter(
        Q(expected_on=None) | Q(expected_on__lt=timezone.localdate())
    )[:BATCH_SIZE]
    # An explanation does not hold this one back, or a turn could be late forever unseen.
    for_giver = turns.filter(
        giver_alerted_at=None, target_at__lt=now - timedelta(days=GIVER_ALERT_AFTER_DAYS)
    )[:BATCH_SIZE]

    found = 0
    for step in for_holder:
        with transaction.atomic():
            if _claim(step, 'holder_alerted_at'):
                notify.late_for_holder(step.issue, step=step)
                found += 1
    for step in for_giver:
        with transaction.atomic():
            if _claim(step, 'giver_alerted_at'):
                giver = _giver(step)
                if giver:
                    notify.late_for_giver(step.issue, step=step, giver=giver)
                found += 1
    return found


class LateAlertMiddleware:
    """Checks after a visit now and then, see LATE_ALERT_EVERY_MINUTES in settings."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        minutes = settings.LATE_ALERT_EVERY_MINUTES
        if minutes and cache.add('late-alert-check', 1, timeout=minutes * 60):
            try:
                send_late_alerts()
            except Exception:  # the visitor's page must never fail because of this
                logger.exception('The check for late work failed')
        return response

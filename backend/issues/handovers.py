"""The record of who has an issue, since when, and how each turn ended.

Only this module writes Handover rows. It decides nothing about permissions:
see workflow.py for who may do what.
"""
from datetime import timedelta

from django.db.models import Case, Count, F, IntegerField, Q, When
from django.db.models.functions import TruncDate
from django.utils import timezone

from .constants import DEFAULT_SLA_DAYS, SLA_DAYS_BY_CATEGORY, STEP_TARGET_DAYS
from .models import Handover, Issue

# What reporters say about their own issue counts as medium until confirmed.
PRIORITY_ORDER = Case(
    When(priority_confirmed=False, then=2),
    When(priority='critical', then=0),
    When(priority='high', then=1),
    When(priority='medium', then=2),
    default=3,
    output_field=IntegerField(),
)


def current_step(issue):
    return (
        Handover.objects.filter(issue=issue, ended_at=None)
        .select_related('user', 'organization').first()
    )


def _target(issue, step, started_at):
    days = STEP_TARGET_DAYS.get(step) or SLA_DAYS_BY_CATEGORY.get(
        issue.category.slug, DEFAULT_SLA_DAYS
    )
    return started_at + timedelta(days=days)


def end_step(issue, outcome):
    Handover.objects.filter(issue=issue, ended_at=None).update(
        ended_at=timezone.now(), outcome=outcome
    )


def open_step(issue, *, step, outcome='forwarded', source='app', started_at=None, **who):
    """End the current turn with ``outcome`` and start the next one."""
    end_step(issue, outcome)
    started_at = started_at or timezone.now()
    return Handover.objects.create(
        issue=issue, step=step, source=source, started_at=started_at,
        # Someone who has only been told by a citizen gets no deadline from us.
        target_at=_target(issue, step, started_at) if source == 'app' else None,
        **who,
    )


def give_to_official(issue, official, *, recorded_by, note='', outcome='forwarded'):
    current = current_step(issue)
    if current and current.user_id == official.pk:
        return current
    return open_step(
        issue, step=official.office, user=official, recorded_by=recorded_by,
        note=note, outcome=outcome,
    )


def follow_status(issue, to_status, *, actor):
    """Keep the chain in step with the issue's status."""
    if to_status in ('resolved', 'closed'):
        end_step(issue, 'finished')
    elif to_status == 'reopened':
        last = Handover.objects.filter(issue=issue, source='app').order_by('-pk').first()
        if last is None or last.outcome != 'finished':
            return
        Handover.objects.filter(pk=last.pk).update(repair_failed=True)
        open_step(
            issue, step=last.step, user=last.user, organization=last.organization,
            recorded_by=actor, note='Back again: the repair did not hold.',
        )


# --- A contractor's queue -------------------------------------------------

def in_queue_order(queryset):
    """Danger first, then the longest wait in days, the most supporters, the first report."""
    return queryset.annotate(
        urgency=PRIORITY_ORDER, reported_on=TruncDate('created_at')
    ).order_by('urgency', 'reported_on', '-supporter_count', 'created_at', 'pk')


def held_by_organization(queryset, organization_id):
    return queryset.filter(
        handovers__organization_id=organization_id, handovers__ended_at=None
    )


def queue_position(issue, organization_id):
    """Place among the jobs this organisation has not started, and their number."""
    waiting = held_by_organization(
        Issue.objects.visible(), organization_id
    ).exclude(status='in_progress').annotate(
        urgency=PRIORITY_ORDER, reported_on=TruncDate('created_at')
    )
    me = waiting.filter(pk=issue.pk).values('urgency', 'reported_on').first()
    if me is None:
        return None
    same_day = Q(urgency=me['urgency'], reported_on=me['reported_on'])
    same_support = same_day & Q(supporter_count=issue.supporter_count)
    ahead = (
        Q(urgency__lt=me['urgency'])
        | Q(urgency=me['urgency'], reported_on__lt=me['reported_on'])
        | (same_day & Q(supporter_count__gt=issue.supporter_count))
        | (same_support & Q(created_at__lt=issue.created_at))
        | (same_support & Q(created_at=issue.created_at, pk__lt=issue.pk))
    )
    numbers = waiting.aggregate(ahead=Count('pk', filter=ahead), total=Count('pk'))
    return {'position': numbers['ahead'] + 1, 'total': numbers['total']}


def overdue():
    return Q(ended_at=None, target_at__lt=timezone.now())


def held_time():
    return F('ended_at') - F('started_at')

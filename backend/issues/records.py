"""Public track record per step, person and organisation.

Only turns that happened in the app count, never what a citizen wrote down for
an office. Averages stay empty until there are enough finished turns to be fair.
"""
from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q

from . import handovers
from .area import area_filters
from .models import Handover

ENOUGH_TURNS = 5
MAX_ROWS = 50


def _measure(queryset, *group):
    done = Q(outcome__in=('forwarded', 'finished'))
    return queryset.values(*group).annotate(
        done=Count('pk', filter=done),
        waiting=Count('pk', filter=Q(ended_at=None)),
        late_now=Count('pk', filter=handovers.overdue()),
        on_time=Count('pk', filter=done & Q(ended_at__lte=F('target_at'))),
        repairs_failed=Count('pk', filter=Q(repair_failed=True)),
        average=Avg(
            ExpressionWrapper(handovers.held_time(), output_field=DurationField()),
            filter=done,
        ),
    )


def _figures(row):
    enough = row['done'] >= ENOUGH_TURNS
    return {
        'done': row['done'],
        'waiting': row['waiting'],
        'late_now': row['late_now'],
        'average_days': round(row['average'].total_seconds() / 86400, 1) if enough else None,
        'on_time_percent': round(100 * row['on_time'] / row['done']) if enough else None,
        'repairs_failed': row['repairs_failed'] if enough else None,
    }


def track_record(area=None):
    turns = Handover.objects.filter(
        source='app', issue__is_hidden=False, **area_filters(area, 'issue__')
    )
    steps = {row['step']: _figures(row) for row in _measure(turns, 'step').order_by()}
    people = _measure(
        turns.exclude(user=None).filter(user__is_active=True),
        'user_id', 'user__first_name', 'user__last_name', 'user__position', 'step',
    ).order_by('-done', 'user_id')[:MAX_ROWS]
    organizations = _measure(
        turns.exclude(organization=None), 'organization_id', 'organization__name',
    ).order_by('-done', 'organization_id')[:MAX_ROWS]
    return {
        'enough_turns': ENOUGH_TURNS,
        'steps': [
            {'step': step, 'label': label, **steps[step]}
            for step, label in Handover.STEP_CHOICES if step in steps
        ],
        'people': [{
            'id': row['user_id'], 'step': row['step'], 'position': row['user__position'],
            'name': f"{row['user__first_name']} {row['user__last_name']}".strip(),
            **_figures(row),
        } for row in people],
        'organizations': [{
            'id': row['organization_id'], 'name': row['organization__name'], **_figures(row),
        } for row in organizations],
    }

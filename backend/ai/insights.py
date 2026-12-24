"""Category trends, locality hotspots and deadline risk, computed by the database."""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from typing import Dict

from django.db.models import Count, Max, Q, Sum
from django.db.models.functions import Lower, Trim
from django.utils import timezone

from issues.constants import CANONICAL_CATEGORY_SPECS, OPEN_STATUSES
from issues.models import Issue

INSIGHTS_MODEL_VERSION = 'insights-db-v1.0'
MAX_HOTSPOTS = 6
MAX_RISK_ISSUES = 5

IS_OPEN = Q(status__in=OPEN_STATUSES)


def _summary(issues, now):
    return issues.aggregate(
        total_issues=Count('id'),
        open_issues=Count('id', filter=IS_OPEN),
        total_supporters=Sum('supporter_count', default=0),
        unspecified_area=Count('id', filter=Q(area='')),
        breached=Count('id', filter=IS_OPEN & Q(sla_due_at__lt=now)),
        high_risk=Count('id', filter=IS_OPEN & Q(
            sla_due_at__gte=now, sla_due_at__lte=now + timedelta(hours=24))),
        watch=Count('id', filter=IS_OPEN & Q(
            sla_due_at__gt=now + timedelta(hours=24),
            sla_due_at__lte=now + timedelta(hours=48))),
    )


def _category_trends(issues, now):
    recent, previous = now - timedelta(days=7), now - timedelta(days=14)
    rows = {
        row['category__slug']: row
        for row in issues.values('category__slug').annotate(
            total=Count('id'),
            open_count=Count('id', filter=IS_OPEN),
            recent_count=Count('id', filter=Q(created_at__gte=recent)),
            previous_count=Count(
                'id', filter=Q(created_at__gte=previous, created_at__lt=recent)
            ),
        ).order_by()
    }
    trends = []
    for slug, spec in CANONICAL_CATEGORY_SPECS.items():
        counts = {
            key: rows.get(slug, {}).get(key, 0)
            for key in ('total', 'open_count', 'recent_count', 'previous_count')
        }
        delta = counts['recent_count'] - counts['previous_count']
        if not counts['total']:
            trend = 'no_data'
        else:
            trend = 'rising' if delta > 0 else 'falling' if delta < 0 else 'stable'
        trends.append({
            'slug': slug, 'name': spec['name'], 'color': spec['color'],
            'sla_days': spec['sla_days'], **counts, 'delta': delta, 'trend': trend,
        })
    return trends


def _locality_hotspots(issues, now):
    named = issues.exclude(area='').annotate(place=Lower(Trim('area')))
    hotspots = list(
        named.values('place').annotate(
            locality=Max('area'),
            open_count=Count('id', filter=IS_OPEN),
            total_count=Count('id'),
            breached_count=Count('id', filter=IS_OPEN & Q(sla_due_at__lt=now)),
            total_supporters=Sum('supporter_count'),
        ).order_by('-open_count', '-breached_count', '-total_supporters', '-total_count', 'place')
        [:MAX_HOTSPOTS]
    )
    top = defaultdict(lambda: (0, ''))
    for row in named.filter(place__in=[h['place'] for h in hotspots]).values(
        'place', 'category__slug'
    ).annotate(count=Count('id')).order_by():
        top[row['place']] = max(top[row['place']], (row['count'], row['category__slug']))
    for hotspot in hotspots:
        slug = top[hotspot.pop('place')][1]
        hotspot['top_category'] = slug
        hotspot['top_category_label'] = CANONICAL_CATEGORY_SPECS.get(slug, {}).get('name', slug)
    return hotspots


def _risk_level(hours):
    return 'breached' if hours < 0 else 'high_risk' if hours <= 24 else 'watch'


def _issues_at_risk(issues, now):
    rows = issues.filter(
        IS_OPEN, sla_due_at__lte=now + timedelta(hours=48)
    ).select_related('category').order_by('sla_due_at', '-supporter_count')[:MAX_RISK_ISSUES]
    result = []
    for issue in rows:
        hours = round((issue.sla_due_at - now).total_seconds() / 3600.0, 1)
        result.append({
            'id': str(issue.id),
            'short_ref': issue.tracking_code,
            'title': issue.title,
            'category': issue.category.slug,
            'category_label': issue.category.name,
            'priority': issue.priority,
            'status': issue.status,
            'area': issue.area or 'Unspecified area',
            'supporter_count': issue.supporter_count,
            'sla_due_at': issue.sla_due_at.isoformat(),
            'hours_remaining': hours,
            'risk_level': _risk_level(hours),
        })
    return result


def compute_ai_insights(*, window_days: int = 30) -> Dict[str, object]:
    """Aggregate live issue rows. Nothing here is estimated or invented."""
    now = timezone.now()
    issues = Issue.objects.visible()
    totals = _summary(issues, now)
    has_data = totals['total_issues'] > 0
    counts = {key: totals[key] for key in ('breached', 'high_risk', 'watch')}
    return {
        'model_version': INSIGHTS_MODEL_VERSION,
        'generated_at': now.isoformat(),
        'window_days': max(1, min(int(window_days or 30), 365)),
        'has_data': has_data,
        'empty_state_message': None if has_data else (
            'No issues have been reported yet. Trends, hotspots and deadline alerts '
            'appear here once they are.'
        ),
        'summary': {
            'total_issues': totals['total_issues'],
            'open_issues': totals['open_issues'],
            'resolved_or_closed': totals['total_issues'] - totals['open_issues'],
            'breached_sla_count': totals['breached'],
            'at_risk_sla_count': totals['high_risk'],
            'total_supporters': totals['total_supporters'],
        },
        'category_trends': _category_trends(issues, now),
        'locality_hotspots': _locality_hotspots(issues, now),
        'unspecified_area_count': totals['unspecified_area'],
        'sla_breach_risk': {
            'counts': {**counts, 'on_track': totals['open_issues'] - sum(counts.values())},
            'at_risk_issues': _issues_at_risk(issues, now),
        },
        'note': 'Computed from live issue records.',
    }

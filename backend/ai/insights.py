"""Live database AI insights: category trends, locality hotspots, and SLA breach risk."""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from typing import Dict, List

from django.db.models import Count
from django.utils import timezone
from issues.constants import CANONICAL_CATEGORY_SPECS, DEFAULT_SLA_DAYS, OPEN_STATUSES, SLA_DAYS_BY_CATEGORY
from issues.models import Issue

INSIGHTS_MODEL_VERSION = 'insights-db-v1.0'


def compute_ai_insights(*, window_days: int = 30) -> Dict[str, object]:
    """Aggregate trends, locality hotspots, and SLA risk strictly from real DB Issue rows."""
    clamped_days = max(1, min(int(window_days or 30), 365))
    now = timezone.now()
    recent_cutoff = now - timedelta(days=7)
    previous_cutoff = now - timedelta(days=14)

    issues = list(
        Issue.objects.select_related('category')
        .annotate(supporter_count=Count('supports', distinct=True))
        .order_by('-created_at')
    )

    total_issues = len(issues)
    if total_issues == 0:
        return {
            'model_version': INSIGHTS_MODEL_VERSION,
            'generated_at': now.isoformat(),
            'window_days': clamped_days,
            'has_data': False,
            'empty_state_message': (
                'No civic issues exist in the database yet. Category trends, locality hotspots, '
                'and SLA breach risk alerts will populate automatically once issues are reported.'
            ),
            'summary': {
                'total_issues': 0,
                'open_issues': 0,
                'resolved_or_closed': 0,
                'breached_sla_count': 0,
                'at_risk_sla_count': 0,
                'total_supporters': 0,
            },
            'category_trends': [
                {
                    'slug': slug,
                    'name': spec['name'],
                    'color': spec['color'],
                    'sla_days': spec['sla_days'],
                    'total': 0,
                    'open_count': 0,
                    'recent_count': 0,
                    'previous_count': 0,
                    'delta': 0,
                    'trend': 'no_data',
                }
                for slug, spec in CANONICAL_CATEGORY_SPECS.items()
            ],
            'locality_hotspots': [],
            'unspecified_area_count': 0,
            'sla_breach_risk': {
                'counts': {'breached': 0, 'high_risk': 0, 'watch': 0, 'on_track': 0},
                'at_risk_issues': [],
            },
            'note': 'Computed exclusively from live database records; zero synthetic placeholders.',
        }

    open_issues = 0
    resolved_or_closed = 0
    total_supporters = 0

    cat_stats: Dict[str, Dict[str, int]] = {
        slug: {'total': 0, 'open_count': 0, 'recent_count': 0, 'previous_count': 0}
        for slug in CANONICAL_CATEGORY_SPECS
    }
    locality_buckets: Dict[str, Dict[str, object]] = {}
    unspecified_area_count = 0

    sla_counts = {'breached': 0, 'high_risk': 0, 'watch': 0, 'on_track': 0}
    risk_candidates: List[Dict[str, object]] = []

    for issue in issues:
        cat_slug = issue.category.slug if issue.category else 'road_pothole'
        cat_label = issue.category.name if issue.category else CANONICAL_CATEGORY_SPECS.get(cat_slug, {}).get('name', cat_slug)
        supporters = int(getattr(issue, 'supporter_count', 0) or 0)
        total_supporters += supporters
        is_open = issue.status in OPEN_STATUSES

        if is_open:
            open_issues += 1
        else:
            resolved_or_closed += 1

        if cat_slug in cat_stats:
            cat_stats[cat_slug]['total'] += 1
            if is_open:
                cat_stats[cat_slug]['open_count'] += 1
            if issue.created_at >= recent_cutoff:
                cat_stats[cat_slug]['recent_count'] += 1
            elif issue.created_at >= previous_cutoff:
                cat_stats[cat_slug]['previous_count'] += 1

        raw_area = (issue.area or '').strip()
        if raw_area:
            key = raw_area.lower()
            if key not in locality_buckets:
                locality_buckets[key] = {
                    'locality': raw_area,
                    'open_count': 0,
                    'total_count': 0,
                    'breached_count': 0,
                    'total_supporters': 0,
                    'cat_counts': defaultdict(int),
                }
            bucket = locality_buckets[key]
            bucket['total_count'] += 1
            if is_open:
                bucket['open_count'] += 1
            bucket['total_supporters'] += supporters
            bucket['cat_counts'][cat_slug] += 1
        else:
            unspecified_area_count += 1

        if is_open:
            sla_days = SLA_DAYS_BY_CATEGORY.get(cat_slug, DEFAULT_SLA_DAYS)
            due_at = issue.sla_due_at or (issue.created_at + timedelta(days=sla_days))
            hours_remaining = round((due_at - now).total_seconds() / 3600.0, 1)

            if hours_remaining < 0:
                risk_level = 'breached'
            elif hours_remaining <= 24.0:
                risk_level = 'high_risk'
            elif hours_remaining <= 48.0:
                risk_level = 'watch'
            else:
                risk_level = 'on_track'

            sla_counts[risk_level] += 1
            if risk_level == 'breached' and raw_area:
                locality_buckets[raw_area.lower()]['breached_count'] += 1

            if risk_level in ('breached', 'high_risk', 'watch'):
                risk_candidates.append(
                    {
                        'id': str(issue.id),
                        'short_ref': f'Issue #{str(issue.id)[:8]}',
                        'title': issue.title,
                        'category': cat_slug,
                        'category_label': cat_label,
                        'priority': issue.priority,
                        'status': issue.status,
                        'area': raw_area or 'Unspecified area',
                        'supporter_count': supporters,
                        'sla_due_at': due_at.isoformat(),
                        'hours_remaining': hours_remaining,
                        'risk_level': risk_level,
                    }
                )

    category_trends = []
    for slug, spec in CANONICAL_CATEGORY_SPECS.items():
        st = cat_stats[slug]
        delta = st['recent_count'] - st['previous_count']
        if st['total'] == 0:
            trend = 'no_data'
        elif delta > 0:
            trend = 'rising'
        elif delta < 0:
            trend = 'falling'
        else:
            trend = 'stable'
        category_trends.append(
            {
                'slug': slug,
                'name': spec['name'],
                'color': spec['color'],
                'sla_days': spec['sla_days'],
                'total': st['total'],
                'open_count': st['open_count'],
                'recent_count': st['recent_count'],
                'previous_count': st['previous_count'],
                'delta': delta,
                'trend': trend,
            }
        )

    hotspots_list = []
    for bucket in locality_buckets.values():
        cat_counts = bucket['cat_counts']
        top_cat = max(cat_counts, key=lambda c: cat_counts[c]) if cat_counts else 'road_pothole'
        hotspots_list.append(
            {
                'locality': bucket['locality'],
                'open_count': bucket['open_count'],
                'total_count': bucket['total_count'],
                'breached_count': bucket['breached_count'],
                'total_supporters': bucket['total_supporters'],
                'top_category': top_cat,
                'top_category_label': CANONICAL_CATEGORY_SPECS.get(top_cat, {}).get('name', top_cat),
            }
        )
    hotspots_list.sort(
        key=lambda item: (
            -int(item['open_count']),
            -int(item['breached_count']),
            -int(item['total_supporters']),
            -int(item['total_count']),
            str(item['locality']).lower(),
        )
    )

    risk_candidates.sort(
        key=lambda item: (float(item['hours_remaining']), -int(item['supporter_count']))
    )

    return {
        'model_version': INSIGHTS_MODEL_VERSION,
        'generated_at': now.isoformat(),
        'window_days': clamped_days,
        'has_data': True,
        'empty_state_message': None,
        'summary': {
            'total_issues': total_issues,
            'open_issues': open_issues,
            'resolved_or_closed': resolved_or_closed,
            'breached_sla_count': sla_counts['breached'],
            'at_risk_sla_count': sla_counts['high_risk'],
            'total_supporters': total_supporters,
        },
        'category_trends': category_trends,
        'locality_hotspots': hotspots_list[:6],
        'unspecified_area_count': unspecified_area_count,
        'sla_breach_risk': {
            'counts': sla_counts,
            'at_risk_issues': risk_candidates[:5],
        },
        'note': 'Computed exclusively from live database records; zero synthetic projections.',
    }

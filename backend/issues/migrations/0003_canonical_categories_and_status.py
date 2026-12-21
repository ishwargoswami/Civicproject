"""Seed canonical Phase 1 categories and map legacy categories/statuses reversibly."""
from datetime import timedelta

from django.db import migrations

from issues.constants import (
    CANONICAL_CATEGORY_SPECS,
    DEFAULT_SLA_DAYS,
    LEGACY_CATEGORY_SLUG_MAP,
    SLA_DAYS_BY_CATEGORY,
)


def forwards(apps, schema_editor):
    IssueCategory = apps.get_model('issues', 'IssueCategory')
    Issue = apps.get_model('issues', 'Issue')
    IssueStatusHistory = apps.get_model('issues', 'IssueStatusHistory')

    canonical_by_slug = {}
    for slug, spec in CANONICAL_CATEGORY_SPECS.items():
        cat, _ = IssueCategory.objects.update_or_create(
            slug=slug,
            defaults={
                'name': spec['name'],
                'description': spec['description'],
                'icon': spec['icon'],
                'color': spec['color'],
                'is_active': True,
            },
        )
        canonical_by_slug[slug] = cat

    for issue in Issue.objects.select_related('category').all():
        metadata = dict(issue.metadata or {})
        changed_fields = []

        current_slug = issue.category.slug if issue.category_id else ''
        if current_slug not in canonical_by_slug:
            target_slug = LEGACY_CATEGORY_SLUG_MAP.get(current_slug, 'road_pothole')
            metadata['_legacy_category_id'] = issue.category_id
            issue.category = canonical_by_slug[target_slug]
            current_slug = target_slug
            changed_fields.extend(['category', 'metadata'])

        if issue.status == 'open':
            metadata['_legacy_status'] = 'open'
            issue.status = 'reported'
            changed_fields.extend(['status', 'metadata'])

        if issue.sla_due_at is None and issue.created_at is not None:
            sla_days = SLA_DAYS_BY_CATEGORY.get(current_slug, DEFAULT_SLA_DAYS)
            issue.sla_due_at = issue.created_at + timedelta(days=sla_days)
            changed_fields.append('sla_due_at')

        if changed_fields:
            issue.metadata = metadata
            issue.save(update_fields=sorted(set(changed_fields)))

        if not IssueStatusHistory.objects.filter(issue=issue).exists():
            IssueStatusHistory.objects.create(
                issue=issue,
                from_status=None,
                to_status=issue.status,
                actor=issue.reported_by,
                note='Initial status recorded during Phase 1 migration',
            )

    # Keep legacy categories in the table for reverse migration, marked inactive.
    IssueCategory.objects.exclude(slug__in=canonical_by_slug.keys()).update(
        is_active=False
    )


def backwards(apps, schema_editor):
    IssueCategory = apps.get_model('issues', 'IssueCategory')
    Issue = apps.get_model('issues', 'Issue')

    legacy_category_ids = set()
    for issue in Issue.objects.all():
        metadata = dict(issue.metadata or {})
        changed_fields = []

        legacy_cat_id = metadata.pop('_legacy_category_id', None)
        if legacy_cat_id and IssueCategory.objects.filter(id=legacy_cat_id).exists():
            legacy_category_ids.add(legacy_cat_id)
            issue.category_id = legacy_cat_id
            changed_fields.extend(['category', 'metadata'])

        legacy_status = metadata.pop('_legacy_status', None)
        if legacy_status:
            issue.status = legacy_status
            changed_fields.extend(['status', 'metadata'])
        elif issue.status == 'reported':
            issue.status = 'open'
            changed_fields.append('status')

        if changed_fields:
            issue.metadata = metadata
            issue.save(update_fields=sorted(set(changed_fields)))

    if legacy_category_ids:
        IssueCategory.objects.filter(id__in=legacy_category_ids).update(is_active=True)


class Migration(migrations.Migration):

    dependencies = [
        ('issues', '0002_core_loop_models'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]

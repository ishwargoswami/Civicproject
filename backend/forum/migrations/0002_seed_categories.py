"""Seed the forum categories the frontend filters expect.

Without these rows a fresh production database has no categories, so
creating a post is impossible. Slugs match Forum.tsx filter values.
"""
from django.db import migrations

CATEGORIES = [
    ('General', 'general', 'General discussions', '#6b7280', 1),
    ('Announcements', 'announcements', 'Official announcements', '#3b82f6', 2),
    ('Policy', 'policy', 'Policy discussions', '#10b981', 3),
    ('Events', 'events', 'Community events', '#f59e0b', 4),
    ('Feedback', 'feedback', 'Feedback and suggestions', '#8b5cf6', 5),
    ('Environment', 'environment', 'Environmental issues', '#22c55e', 6),
]


def seed(apps, schema_editor):
    ForumCategory = apps.get_model('forum', 'ForumCategory')
    for name, slug, description, color, order in CATEGORIES:
        ForumCategory.objects.get_or_create(
            slug=slug,
            defaults={'name': name, 'description': description,
                      'color': color, 'order': order, 'is_active': True},
        )


class Migration(migrations.Migration):
    dependencies = [('forum', '0001_initial')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]

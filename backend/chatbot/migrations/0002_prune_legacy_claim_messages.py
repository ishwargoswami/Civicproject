"""Prune legacy Phase 0 bot messages referencing points, 48h SLA, or removed modules."""
from django.db import migrations
from django.db.models import Q


LEGACY_KILLED_PHRASES = (
    'points',
    '48 hours',
    '48h',
    'civic levels',
    'community credits',
    'leaderboard',
    '/dashboard/events',
    '/dashboard/forum',
    '/dashboard/transparency',
)


def prune_legacy_claim_messages(apps, schema_editor):
    ChatMessage = apps.get_model('chatbot', 'ChatMessage')
    query = Q()
    for phrase in LEGACY_KILLED_PHRASES:
        query |= Q(message__icontains=phrase)
    ChatMessage.objects.filter(sender='bot').filter(query).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('chatbot', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(
            prune_legacy_claim_messages,
            reverse_code=migrations.RunPython.noop,
        ),
    ]

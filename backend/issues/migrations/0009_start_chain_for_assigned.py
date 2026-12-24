from datetime import timedelta

from django.db import migrations
from django.utils import timezone

BATCH = 500


def start_chain(apps, schema_editor):
    """Officials who already have an open issue get their turn, counted from today."""
    Issue = apps.get_model('issues', 'Issue')
    Handover = apps.get_model('issues', 'Handover')
    now = timezone.now()
    held = Issue.objects.filter(
        status__in=('reported', 'assigned', 'in_progress', 'reopened'),
    ).exclude(assigned_to=None).values_list('pk', 'assigned_to_id')
    Handover.objects.bulk_create(
        (Handover(issue_id=issue, user_id=user, step='officer', source='app',
                  started_at=now, target_at=now + timedelta(days=3))
         for issue, user in held.iterator()),
        batch_size=BATCH,
    )


class Migration(migrations.Migration):
    dependencies = [('issues', '0008_handovers')]
    operations = [migrations.RunPython(start_chain, migrations.RunPython.noop)]

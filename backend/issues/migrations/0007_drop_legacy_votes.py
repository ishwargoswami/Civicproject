from django.db import migrations, models

import issues.identity


class Migration(migrations.Migration):
    """Votes now live in issue_supports (0006), so the duplicates can go."""

    dependencies = [('issues', '0006_carry_over_votes_and_counts')]

    operations = [
        migrations.AlterField(
            'issue', 'tracking_code',
            models.CharField(
                default=issues.identity.generate_tracking_code, editable=False,
                max_length=16, unique=True,
            ),
        ),
        migrations.RemoveField('issue', 'votes'),
        migrations.RemoveField('issue', 'views'),
        migrations.DeleteModel('IssueVote'),
    ]

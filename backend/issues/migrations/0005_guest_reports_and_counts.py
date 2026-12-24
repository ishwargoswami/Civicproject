import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def user_fk(**extra):
    return models.ForeignKey(
        blank=True, null=True, to=settings.AUTH_USER_MODEL, **extra
    )


class Migration(migrations.Migration):
    """Add the new columns. The data is filled in by 0006, old columns go in 0007."""

    dependencies = [
        ('issues', '0004_issue_accuracy_m'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            'issue', 'tracking_code',
            models.CharField(editable=False, max_length=16, null=True),
        ),
        migrations.AddField(
            'issue', 'guest_key_hash',
            models.CharField(blank=True, default='', editable=False, max_length=64),
        ),
        migrations.AddField('issue', 'is_hidden', models.BooleanField(default=False)),
        migrations.AddField(
            'issue', 'supporter_count', models.PositiveIntegerField(default=0, editable=False)
        ),
        migrations.AddField(
            'issue', 'comment_count', models.PositiveIntegerField(default=0, editable=False)
        ),
        migrations.AlterField(
            'issue', 'reported_by',
            user_fk(on_delete=django.db.models.deletion.SET_NULL, related_name='reported_issues'),
        ),
        migrations.AlterField(
            'issueverification', 'user',
            user_fk(on_delete=django.db.models.deletion.CASCADE,
                    related_name='issue_verifications'),
        ),
        migrations.AlterField(
            'issueimage', 'uploaded_by', user_fk(on_delete=django.db.models.deletion.SET_NULL)
        ),
        migrations.AlterField(
            'issuetimeline', 'user', user_fk(on_delete=django.db.models.deletion.SET_NULL)
        ),
        migrations.AddIndex(
            'issue',
            models.Index(fields=['is_hidden', '-created_at'], name='issues_visible_recent_idx'),
        ),
        migrations.AddIndex(
            'issue',
            models.Index(fields=['assigned_to', 'status'], name='issues_assignee_status_idx'),
        ),
    ]

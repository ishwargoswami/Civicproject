from django.conf import settings
from django.db import models
from django.db.models import Q


class ContentReport(models.Model):
    """Someone telling the moderators that an issue or comment breaks the rules."""

    REASONS = [
        ('spam', 'Spam or advertising'),
        ('abuse', 'Abusive or hateful'),
        ('private_info', 'Shows private information'),
        ('false_report', 'False or misleading'),
        ('other', 'Something else'),
    ]
    STATUSES = [('open', 'Open'), ('actioned', 'Actioned'), ('dismissed', 'Dismissed')]

    issue = models.ForeignKey(
        'issues.Issue', on_delete=models.CASCADE, null=True, blank=True,
        related_name='content_reports',
    )
    comment = models.ForeignKey(
        'issues.IssueComment', on_delete=models.CASCADE, null=True, blank=True,
        related_name='content_reports',
    )
    # Account id or hashed address, so one person counts once per target.
    reporter_key = models.CharField(max_length=80)
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='content_reports',
    )
    reason = models.CharField(max_length=20, choices=REASONS)
    note = models.CharField(max_length=500, blank=True, default='')
    status = models.CharField(max_length=10, choices=STATUSES, default='open')
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reviewed_reports',
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'content_reports'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['status', '-created_at'], name='content_rep_queue_idx')]
        constraints = [
            models.CheckConstraint(
                check=Q(issue__isnull=False, comment__isnull=True)
                | Q(issue__isnull=True, comment__isnull=False),
                name='content_report_one_target',
            ),
            models.UniqueConstraint(
                fields=['issue', 'reporter_key'], condition=Q(issue__isnull=False),
                name='content_report_once_per_issue',
            ),
            models.UniqueConstraint(
                fields=['comment', 'reporter_key'], condition=Q(comment__isnull=False),
                name='content_report_once_per_comment',
            ),
        ]

    def __str__(self):
        return f'{self.reason} ({self.status})'

    @property
    def target(self):
        return self.issue or self.comment


class UserBlock(models.Model):
    """One person choosing not to see another person's comments."""

    blocker = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='blocks'
    )
    blocked = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='blocked_by'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'user_blocks'
        constraints = [
            models.UniqueConstraint(fields=['blocker', 'blocked'], name='user_block_once'),
            models.CheckConstraint(
                check=~Q(blocker=models.F('blocked')), name='user_block_not_self'
            ),
        ]

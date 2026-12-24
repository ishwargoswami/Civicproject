"""Keep the stored totals on Issue in step with the rows they count."""
from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import Issue, IssueComment, IssueSupport


def refresh_counts(issue_id):
    """Recount under a row lock, so concurrent supporters are never lost."""
    with transaction.atomic():
        if not Issue.objects.select_for_update().filter(pk=issue_id).exists():
            return
        Issue.objects.filter(pk=issue_id).update(
            supporter_count=IssueSupport.objects.filter(issue_id=issue_id).count(),
            comment_count=IssueComment.objects.filter(
                issue_id=issue_id, is_approved=True
            ).count(),
        )


@receiver([post_save, post_delete], sender=IssueSupport)
@receiver([post_save, post_delete], sender=IssueComment)
def _on_engagement_change(sender, instance, **kwargs):
    refresh_counts(instance.issue_id)

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.permissions import is_platform_admin

from .models import ContentReport

ACTIONS = ('hide', 'dismiss', 'suspend_author')


def _set_hidden(target, hidden):
    if hasattr(target, 'is_hidden'):
        target.is_hidden = hidden
        target.save(update_fields=['is_hidden', 'updated_at'])
    else:
        target.is_approved = not hidden
        target.save(update_fields=['is_approved', 'updated_at'])


def content_author(target):
    return getattr(target, 'reported_by', None) or getattr(target, 'user', None)


@transaction.atomic
def decide(report, *, action, moderator):
    """Settle every open report about the same content in one decision."""
    if action not in ACTIONS:
        raise ValidationError(f'Choose one of: {", ".join(ACTIONS)}.')
    target = report.target

    if action == 'suspend_author':
        author = content_author(target)
        if author is None:
            raise ValidationError('This was posted by a guest, so there is no account to suspend.')
        if is_platform_admin(author):
            raise ValidationError('Administrator accounts cannot be suspended here.')
        author.is_active = False
        author.save(update_fields=['is_active', 'updated_at'])

    _set_hidden(target, action != 'dismiss')
    ContentReport.objects.filter(
        issue=report.issue, comment=report.comment, status='open'
    ).update(
        status='dismissed' if action == 'dismiss' else 'actioned',
        reviewed_by=moderator,
        reviewed_at=timezone.now(),
    )
    report.refresh_from_db()
    return report

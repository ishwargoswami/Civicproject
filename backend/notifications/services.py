"""Create notifications and deliver the email copies.

Rows are written in the same transaction as the event, so an update is never
lost. Email is a queue on those rows: a request only marks them, and delivery
happens afterwards, in the web process or in ``manage.py send_notification_emails``.
"""
import logging
import threading

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from accounts.models import User
from accounts.notification_models import NotificationPreference

from .email import email_configured, send_email
from .models import Notification

logger = logging.getLogger(__name__)

BATCH_SIZE = 500
MAX_EMAIL_ATTEMPTS = 3


def send_notifications(user_ids, *, kind, title, message, issue_id):
    user_ids = set(user_ids)
    if not user_ids:
        return
    active = User.objects.filter(pk__in=user_ids, is_active=True).values_list('pk', flat=True)
    no_email = set(
        NotificationPreference.objects.filter(user_id__in=user_ids)
        .exclude(email_enabled=True, email_issue_updates=True)
        .values_list('user_id', flat=True)
    )
    can_email = email_configured()
    Notification.objects.bulk_create(
        [
            Notification(
                recipient_id=user_id,
                notification_type=kind,
                title=title[:200],
                message=message,
                content_type='issue',
                object_id=issue_id,
                email_pending=can_email and user_id not in no_email,
            )
            for user_id in active
        ],
        batch_size=BATCH_SIZE,
    )
    if can_email:
        transaction.on_commit(_deliver_in_background)


def _deliver_in_background():
    def run():
        try:
            # Ends when the queue is empty or the provider refuses a whole batch.
            while deliver_pending_emails(limit=50):
                pass
        except Exception:
            logger.exception('Background email delivery failed')
        finally:
            connection.close()

    threading.Thread(target=run, daemon=True).start()


def deliver_pending_emails(limit=200):
    """Send queued emails. Safe to run from several processes at once."""
    with transaction.atomic():
        # is_sent and the attempt limit are a second guard against repeats.
        rows = Notification.objects.filter(
            email_pending=True, is_sent=False, email_attempts__lt=MAX_EMAIL_ATTEMPTS,
        ).order_by('created_at')
        if connection.features.has_select_for_update_skip_locked:
            rows = rows.select_for_update(skip_locked=True, of=('self',))
        batch = list(rows.select_related('recipient')[:limit])
        Notification.objects.filter(pk__in=[n.pk for n in batch]).update(email_pending=False)

    sent = 0
    for item in batch:
        link = f'{settings.FRONTEND_URL}/dashboard/issues/{item.object_id}'
        ok = send_email(
            item.recipient.email,
            item.title,
            f'{item.message}\n\nOpen the issue: {link}\n\n'
            f'To stop these emails: {settings.FRONTEND_URL}/dashboard/settings',
        )
        item.email_attempts += 1
        # Always set this: ``item`` still holds the value from before the update above.
        item.email_pending = not ok and item.email_attempts < MAX_EMAIL_ATTEMPTS
        if ok:
            sent += 1
            item.is_sent, item.sent_at = True, timezone.now()
        item.save(update_fields=['email_attempts', 'email_pending', 'is_sent', 'sent_at'])
    return sent

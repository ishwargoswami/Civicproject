"""Create notifications and deliver the copies by phone and email.

Rows are written in the same transaction as the event, so an update is never
lost. Both copies are queues on those rows: a request only marks them, and delivery
happens afterwards, in the web process or in ``manage.py send_notification_emails``.
"""
import logging
import threading
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from accounts.models import User
from accounts.notification_models import NotificationPreference

from .email import email_configured, send_email
from .models import Notification, PushSubscription
from .push import send_push

logger = logging.getLogger(__name__)

BATCH_SIZE = 500
MAX_EMAIL_ATTEMPTS = 3
PUSH_WORKERS = 8
MAX_PUSH_TEXT = 300


def send_notifications(user_ids, *, kind, title, message, issue_id='', path=''):
    """``path`` is the page to open when the news is not about one issue."""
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
    has_phone = set(
        PushSubscription.objects.filter(user_id__in=user_ids).values_list('user_id', flat=True)
    )
    Notification.objects.bulk_create(
        [
            Notification(
                recipient_id=user_id,
                notification_type=kind,
                title=title[:200],
                message=message,
                content_type='issue' if issue_id else '',
                object_id=issue_id,
                data={'path': path} if path else {},
                email_pending=can_email and user_id not in no_email,
                push_pending=user_id in has_phone,
            )
            for user_id in active
        ],
        batch_size=BATCH_SIZE,
    )
    if can_email or has_phone:
        transaction.on_commit(_deliver_in_background)


def _deliver_in_background():
    def run():
        try:
            while deliver_pending_pushes(limit=50):
                pass
            # Ends when the queue is empty or the provider refuses a whole batch.
            while deliver_pending_emails(limit=50):
                pass
        except Exception:
            logger.exception('Background delivery failed')
        finally:
            connection.close()

    threading.Thread(target=run, daemon=True).start()


def _take(queue, limit, **where):
    """Take the oldest waiting rows, so that no other process sends them too."""
    with transaction.atomic():
        rows = Notification.objects.filter(**{queue: True}, **where).order_by('created_at')
        if connection.features.has_select_for_update_skip_locked:
            rows = rows.select_for_update(skip_locked=True, of=('self',))
        batch = list(rows.select_related('recipient')[:limit])
        Notification.objects.filter(pk__in=[n.pk for n in batch]).update(**{queue: False})
    return batch


def _path(item):
    return item.data.get('path') or f'/dashboard/issues/{item.object_id}'


def deliver_pending_pushes(limit=200):
    """Send queued phone notifications. Returns how many rows were handled."""
    batch = _take('push_pending', limit)
    phones = {}
    for phone in PushSubscription.objects.filter(
        user_id__in={item.recipient_id for item in batch}
    ):
        phones.setdefault(phone.user_id, []).append(phone)
    jobs = [
        (phone, {
            'id': str(item.pk), 'title': item.title, 'body': item.message[:MAX_PUSH_TEXT],
            'path': _path(item),
        })
        for item in batch for phone in phones.get(item.recipient_id, [])
    ]
    # The threads only talk to the push services; the database stays in this one.
    with ThreadPoolExecutor(max_workers=PUSH_WORKERS) as pool:
        results = list(pool.map(lambda job: send_push(*job), jobs))
    gone = {phone.pk for (phone, _), result in zip(jobs, results) if result == 'gone'}
    if gone:
        PushSubscription.objects.filter(pk__in=gone).delete()
    return len(batch)


def deliver_pending_emails(limit=200):
    """Send queued emails. Safe to run from several processes at once."""
    # is_sent and the attempt limit are a second guard against repeats.
    batch = _take(
        'email_pending', limit, is_sent=False, email_attempts__lt=MAX_EMAIL_ATTEMPTS)

    sent = 0
    for item in batch:
        path = _path(item)
        ok = send_email(
            item.recipient.email,
            item.title,
            f'{item.message}\n\nOpen it here: {settings.FRONTEND_URL}{path}\n\n'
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

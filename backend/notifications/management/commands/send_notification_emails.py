from django.core.management.base import BaseCommand

from notifications.services import deliver_pending_emails, deliver_pending_pushes


class Command(BaseCommand):
    help = 'Send queued phone notifications and emails. Run every minute or so from a scheduler.'

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=200)

    def handle(self, *args, limit, **options):
        deliver_pending_pushes(limit)
        self.stdout.write(f'Sent {deliver_pending_emails(limit)} emails')

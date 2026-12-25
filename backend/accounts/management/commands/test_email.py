from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from notifications.email import email_configured, send_email


class Command(BaseCommand):
    help = 'Send a test message through the configured email provider.'

    def add_arguments(self, parser):
        parser.add_argument('--email', required=True)

    def handle(self, *args, email, **options):
        if not email_configured():
            raise CommandError('No email provider is configured. See backend/.env.example.')
        if not send_email(email, f'{settings.APP_NAME} test', 'Email delivery works.'):
            raise CommandError('The provider rejected the message. The log has details.')
        self.stdout.write(self.style.SUCCESS('Sent.'))

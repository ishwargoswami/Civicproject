from django.core.management.base import BaseCommand

from issues.late_alerts import send_late_alerts


class Command(BaseCommand):
    help = 'Tell people about work that is past its target date. Run hourly from a scheduler.'

    def handle(self, *args, **options):
        self.stdout.write(f'Found {send_late_alerts()} late turns')

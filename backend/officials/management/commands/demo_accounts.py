"""Local sign-ins for trying the work pages. Never runs on the live site."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from accounts.models import Organization, User
from accounts.notification_models import NotificationPreference
from issues import workflow
from issues.models import Issue
from issues.services import create_issue

PASSWORD = 'theek-hua-demo'  # local only, see _check_local
AREA = {
    'area_name': 'Gandhinagar', 'area_latitude': 23.2156, 'area_longitude': 72.6369,
    'area_radius_km': 10,
}
ACCOUNTS = [
    ('admin', 'Administrator', {}),
    ('official', 'Government official', {
        'office': 'officer', 'position': 'Ward engineer',
        'department_name': 'Demo Municipality', **AREA}),
    ('contractor', 'Contractor', {'position': 'Site manager'}),
    ('citizen', 'Citizen who reported the problems', {}),
]
REPORTS = [
    ('Demo: deep pothole at the crossing', 'road_pothole', 'critical', 'given'),
    ('Demo: streetlight is out', 'streetlight', 'medium', 'given'),
    ('Demo: blocked drain near the school', 'water_drainage', 'high', 'taken'),
    ('Demo: garbage not collected', 'garbage', 'medium', 'waiting'),
]


def _check_local():
    host = connection.settings_dict.get('HOST') or 'localhost'
    if not settings.DEBUG or host not in ('localhost', '127.0.0.1', '::1'):
        raise CommandError('Demo accounts have a known password, so they are for a local copy only.')


class Command(BaseCommand):
    help = 'Create demo sign-ins and reports in a local copy, to try every work page.'

    @transaction.atomic
    def handle(self, *args, **options):
        _check_local()
        users = {}
        for role, _, details in ACCOUNTS:
            email = f'demo-{role}@example.test'
            user, _ = User.objects.update_or_create(email=email, defaults={
                'username': email, 'first_name': 'Demo', 'last_name': role.title(),
                'role': role, 'is_verified': True, 'is_active': True, **details})
            user.set_password(PASSWORD)
            user.save()
            NotificationPreference.objects.update_or_create(
                user=user, defaults={'email_enabled': False})
            users[role] = user

        team, _ = Organization.objects.get_or_create(name='Demo Repairs', defaults=AREA)
        User.objects.filter(pk=users['contractor'].pk).update(organization=team)
        if not Issue.objects.filter(reported_by=users['citizen']).exists():
            self._add_reports(users, team)

        for role, label, _ in ACCOUNTS:
            self.stdout.write(f'{label}: demo-{role}@example.test')
        self.stdout.write(f'Password for all of them: {PASSWORD}')

    @staticmethod
    def _add_reports(users, team):
        for number, (title, category, priority, stage) in enumerate(REPORTS):
            issue, _ = create_issue(
                reported_by=users['citizen'], category=category, title=title,
                description='An example for trying the app.', priority=priority,
                latitude=AREA['area_latitude'] + number * 0.002,
                longitude=AREA['area_longitude'], area='Gandhinagar')
            if stage != 'waiting':
                workflow.change_status(issue, user=users['official'], to_status='assigned')
            if stage == 'given':
                workflow.give_to_organization(
                    issue, user=users['official'], organization=team, priority=priority)

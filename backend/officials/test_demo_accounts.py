import io

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import User
from issues.models import Issue


class DemoAccountTests(TestCase):
    def test_it_never_runs_on_a_live_site(self):
        with override_settings(DEBUG=False), self.assertRaises(CommandError):
            call_command('demo_accounts')
        self.assertFalse(User.objects.exists())

    @override_settings(DEBUG=True)
    def test_every_work_page_has_something_to_show(self):
        for _ in range(2):  # running it again changes nothing
            call_command('demo_accounts', stdout=io.StringIO())
        self.assertEqual((User.objects.count(), Issue.objects.count()), (4, 4))

        def count(role, url):
            client = APIClient()
            client.force_authenticate(User.objects.get(role=role))
            return client.get(url).data['count']

        self.assertEqual(count('official', '/api/auth/officials/assigned-issues/'), 3)
        self.assertEqual(count('contractor', '/api/auth/officials/jobs/'), 2)
        self.assertEqual(count('official', '/api/auth/officials/unassigned-issues/'), 1)

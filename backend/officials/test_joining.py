"""Asking to join as an official or contractor, and what an administrator's answer does."""
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import JoinRequest, Organization
from issues.test_citizen_flow import make_user
from issues.test_handovers import AHMEDABAD, MANDVI_KUTCH
from notifications.models import Notification

URL = '/api/auth/officials/join/'
LIST = '/api/auth/officials/join-requests/'


class JoiningTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.meera, self.ravi = make_user('meera'), make_user('ravi')
        self.admin = make_user('boss', 'admin')

    def as_user(self, user=None):
        client = APIClient()
        if user:
            client.force_authenticate(user)
        return client

    def ask(self, user=None, status=201, **extra):
        res = self.as_user(user or self.meera).post(URL, {
            'kind': 'officer', 'position': 'Ward engineer', 'organization_name': 'AMC',
            'proof': 'Listed on the city website', 'area_name': 'Kudasan',
            'area_latitude': AHMEDABAD[0], 'area_longitude': AHMEDABAD[1],
            'area_radius_km': 5, **extra}, format='json')
        self.assertEqual(res.status_code, status, res.data)
        return res.data

    def decide(self, action, user=None, status=200, pk=None, **extra):
        pk = pk or JoinRequest.objects.first().pk
        res = self.as_user(user or self.admin).post(
            f'{LIST}{pk}/decide/', {'action': action, **extra}, format='json')
        self.assertEqual(res.status_code, status, res.data)
        return res.data

    def test_asking_gives_no_access_and_tells_the_administrator(self):
        self.assertIsNone(self.as_user(self.meera).get(URL).data['request'])
        self.ask(role='admin', status_='approved', is_verified=True)
        self.meera.refresh_from_db()
        self.assertEqual((self.meera.role, self.meera.is_verified), ('citizen', False))
        self.assertEqual(self.as_user(self.meera).get(URL).data['request']['status'], 'waiting')
        self.assertEqual(self.as_user(self.meera).get(
            '/api/auth/officials/unassigned-issues/').status_code, 403)
        self.assertEqual(Notification.objects.get().recipient, self.admin)

    def test_a_request_must_be_complete(self):
        self.assertEqual(self.as_user().post(URL, {}).status_code, 401)
        for missing in ('area_latitude', 'area_longitude', 'area_radius_km'):
            self.ask(status=400, **{missing: None})
        for missing in ('area_name', 'proof', 'organization_name', 'position', 'kind'):
            self.ask(status=400, **{missing: ''})
        self.ask(status=400, kind='admin')
        self.ask(status=400, area_radius_km=5000)
        self.assertFalse(JoinRequest.objects.exists())

    def test_one_request_at_a_time_and_none_for_people_with_access(self):
        self.ask()
        self.ask(status=400)
        official = make_user('officer', 'official', is_verified=True)
        self.ask(official, status=400)
        self.ask(self.admin, status=400)

    def test_only_administrators_see_and_decide(self):
        self.ask()
        official = make_user('officer', 'official', is_verified=True)
        for person in (None, self.meera, self.ravi, official):
            client = self.as_user(person)
            self.assertIn(client.get(LIST).status_code, (401, 403))
            pk = JoinRequest.objects.get().pk
            self.assertIn(client.post(
                f'{LIST}{pk}/decide/', {'action': 'approve'}).status_code, (401, 403))
        self.assertEqual(self.as_user(self.admin).get(LIST).data['results'][0]['email'],
                         'meera@example.com')

    def test_approving_an_official_sets_everything_up(self):
        self.ask(kind='representative', position='Corporator')
        self.decide('approve')
        self.meera.refresh_from_db()
        self.assertEqual(
            (self.meera.role, self.meera.is_verified, self.meera.office, self.meera.position,
             self.meera.department_name, self.meera.area_name, self.meera.area_radius_km),
            ('official', True, 'representative', 'Corporator', 'AMC', 'Kudasan', 5))
        self.assertEqual(self.as_user(self.meera).get(
            '/api/auth/officials/unassigned-issues/').status_code, 200)
        told = Notification.objects.get(recipient=self.meera)
        self.assertEqual((told.object_id, told.data), ('', {'path': '/join'}))
        self.decide('reject', status=400, note='too late')
        self.assertEqual(self.as_user(self.admin).get(LIST).data['count'], 0)

    def test_contractors_get_an_organisation_and_colleagues_share_it(self):
        self.ask(kind='contractor', organization_name='ABC Works', position='')
        self.assertFalse(self.as_user(self.admin).get(LIST).data['results'][0]['joins_existing'])
        self.decide('approve')
        self.ask(self.ravi, kind='contractor', organization_name='abc works',
                 area_latitude=MANDVI_KUTCH[0])
        row = self.as_user(self.admin).get(LIST).data['results'][0]
        self.assertTrue(row['joins_existing'])
        self.decide('approve', pk=row['id'])
        self.ravi.refresh_from_db()
        company = Organization.objects.get()
        self.assertEqual((company.name, company.members.count()), ('ABC Works', 2))
        self.assertEqual(company.area_latitude, AHMEDABAD[0])  # the first area stays
        self.assertEqual(
            self.as_user(self.ravi).get('/api/auth/officials/jobs/').status_code, 200)

    def test_a_switched_off_organisation_cannot_be_joined(self):
        Organization.objects.create(name='ABC Works', is_active=False)
        self.ask(kind='contractor', organization_name='ABC Works')
        self.decide('approve', status=400)
        self.meera.refresh_from_db()
        self.assertEqual(self.meera.role, 'citizen')
        self.assertEqual(JoinRequest.objects.get().status, 'waiting')

    def test_rejecting_needs_a_reason_and_allows_a_new_request(self):
        self.ask()
        self.decide('reject', status=400)
        self.decide('later', status=400)
        self.decide('reject', note='No proof found.')
        self.meera.refresh_from_db()
        self.assertEqual(self.meera.role, 'citizen')
        self.assertEqual(self.as_user(self.meera).get(URL).data['request']['note'],
                         'No proof found.')
        self.ask()

    @override_settings(BREVO_API_KEY='x', FRONTEND_URL='https://site.test')
    def test_the_email_links_to_the_right_page(self):
        from unittest.mock import patch

        from notifications.services import deliver_pending_emails
        self.ask()
        with patch('notifications.services.send_email', return_value=True) as send:
            deliver_pending_emails()
        self.assertIn('https://site.test/dashboard/admin\n', send.call_args.args[2])

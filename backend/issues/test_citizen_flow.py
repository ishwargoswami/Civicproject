"""Guest reporting, notifications, privacy and the rules around closing an issue."""
import importlib
from unittest.mock import patch

from django.apps import apps
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import User
from accounts.notification_models import NotificationPreference
from notifications.models import Notification
from notifications.services import deliver_pending_emails

from .models import Issue, IssueCategory, IssueComment, IssueSubscription, IssueSupport

EMAIL_ON = {'BREVO_API_KEY': '', 'RESEND_API_KEY': '',
            'EMAIL_HOST_USER': 'x', 'EMAIL_HOST_PASSWORD': 'x'}


def make_user(name, role='citizen', **extra):
    return User.objects.create_user(
        username=name, email=f'{name}@example.com', password='test-pass-123',
        first_name=name.title(), last_name='Patel', role=role, **extra)


class CitizenFlowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.guest = APIClient()
        self.asha, self.ravi = make_user('asha'), make_user('ravi')
        self.officer = make_user('officer', 'official', is_verified=True)
        self.admin = make_user('boss', 'admin')

    def as_user(self, user, **headers):
        client = APIClient(**headers)
        client.force_authenticate(user)
        return client

    def report(self, client=None, **extra):
        res = (client or self.guest).post('/api/issues/', {
            'title': 'Dark street', 'description': 'Lamp is out',
            'category': 'streetlight', 'area': 'Kudasan', **extra}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        return res.data

    def set_status(self, issue_id, status, user=None, **extra):
        return self.as_user(user or self.officer).post(
            f'/api/issues/{issue_id}/update_status/', {'status': status, **extra}, format='json')

    def verify(self, client, issue_id, fixed):
        return client.post(
            f'/api/issues/{issue_id}/verify/', {'actually_fixed': fixed}, format='json')

    def test_guest_reports_tracks_and_confirms_with_key_only(self):
        report = self.report()
        issue = Issue.objects.get(pk=report['id'])
        self.assertIsNone(issue.reported_by)
        self.assertNotIn(report['guest_key'], issue.guest_key_hash)

        tracked = self.guest.get(f"/api/issues/track/{report['tracking_code'].lower()}/")
        self.assertEqual(tracked.data['id'], report['id'])
        self.assertNotIn('guest_key', tracked.data)
        self.assertFalse(tracked.data['is_reporter'])

        self.set_status(report['id'], 'resolved')
        self.assertEqual(self.verify(self.guest, report['id'], True).status_code, 403)
        wrong = APIClient(HTTP_X_REPORT_KEY='guess')
        self.assertEqual(self.verify(wrong, report['id'], True).status_code, 403)

        owner = APIClient(HTTP_X_REPORT_KEY=report['guest_key'])
        seen = owner.get(f"/api/issues/{report['id']}/").data
        self.assertTrue(seen['is_reporter'] and seen['verification']['can_verify'])
        self.assertEqual(self.verify(owner, report['id'], False).data['status'], 'reopened')
        self.set_status(report['id'], 'resolved')
        self.assertEqual(self.verify(owner, report['id'], True).data['status'], 'closed')

    def test_guest_report_can_be_claimed_once_by_the_key_holder(self):
        report = self.report()
        url = f"/api/issues/{report['id']}/claim/"
        self.assertEqual(self.as_user(self.ravi).post(url).status_code, 403)
        owner = self.as_user(self.asha, HTTP_X_REPORT_KEY=report['guest_key'])
        self.assertEqual(owner.post(url).status_code, 200)
        thief = self.as_user(self.ravi, HTTP_X_REPORT_KEY=report['guest_key'])
        self.assertEqual(thief.post(url).status_code, 400)
        mine = self.as_user(self.asha).get('/api/issues/', {'mine': 'true'})
        self.assertEqual(mine.data['count'], 1)
        self.assertEqual(self.guest.get('/api/issues/', {'mine': 'true'}).data['count'], 0)

    def test_guests_cannot_support_comment_edit_or_delete(self):
        url = f"/api/issues/{self.report()['id']}/"
        for call in (lambda: self.guest.post(url + 'support/'),
                     lambda: self.guest.post(url + 'add_comment/', {'content': 'x'}),
                     lambda: self.guest.patch(url, {'title': 'x'}, format='json'),
                     lambda: self.guest.delete(url)):
            self.assertEqual(call().status_code, 401)

    def test_followers_hear_about_every_status_change_but_not_their_own(self):
        issue_id = self.report(self.as_user(self.asha))['id']
        self.as_user(self.ravi).post(f'/api/issues/{issue_id}/support/')
        self.set_status(issue_id, 'in_progress', note='Crew sent')
        for user in (self.asha, self.ravi):
            note = Notification.objects.get(recipient=user)
            self.assertIn('Crew sent', note.message)
            self.assertEqual(note.object_id, issue_id)
        self.assertFalse(Notification.objects.filter(recipient=self.officer).exists())

        self.as_user(self.ravi).delete(f'/api/issues/{issue_id}/support/')
        self.set_status(issue_id, 'resolved')
        self.assertEqual(Notification.objects.filter(recipient=self.ravi).count(), 1)
        self.assertEqual(Notification.objects.filter(recipient=self.asha).count(), 2)

    def test_assignee_gets_one_message(self):
        issue_id = self.report()['id']
        res = self.as_user(self.admin).post(
            f'/api/auth/officials/issues/{issue_id}/assign/', {'assignee_id': self.officer.pk})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(
            [n.notification_type for n in Notification.objects.filter(recipient=self.officer)],
            ['issue_assigned'])

    def test_comment_reaches_reporter_only(self):
        issue_id = self.report(self.as_user(self.asha))['id']
        bystander = make_user('meena')
        self.as_user(bystander).post(f'/api/issues/{issue_id}/support/')
        self.as_user(self.ravi).post(f'/api/issues/{issue_id}/add_comment/', {'content': 'Same'})
        self.assertEqual(Notification.objects.get().recipient, self.asha)

    def test_emails_are_queued_respect_preferences_and_retry(self):
        issue_id = self.report(self.as_user(self.asha))['id']
        self.as_user(self.ravi).post(f'/api/issues/{issue_id}/support/')
        NotificationPreference.objects.create(user=self.ravi, email_enabled=False)
        with override_settings(**EMAIL_ON):
            self.set_status(issue_id, 'assigned')
        pending = Notification.objects.filter(email_pending=True)
        self.assertEqual([n.recipient for n in pending], [self.asha])
        with patch('notifications.services.send_email', return_value=False) as send:
            for _ in range(5):
                deliver_pending_emails()
        self.assertEqual(send.call_count, 3)
        self.assertFalse(Notification.objects.filter(email_pending=True).exists())

    def test_officials_cannot_close_only_citizens_or_admin(self):
        issue_id = self.report()['id']
        self.assertEqual(self.set_status(issue_id, 'closed').status_code, 403)
        self.assertEqual(self.set_status(issue_id, 'resolved').status_code, 200)
        self.assertEqual(self.set_status(issue_id, 'resolved').status_code, 400)
        self.assertEqual(self.set_status(issue_id, 'closed', self.admin).status_code, 200)

    def test_complaint_number_is_private_to_reporter_and_officials(self):
        report = self.report()
        url = f"/api/issues/{report['id']}/"
        owner = APIClient(HTTP_X_REPORT_KEY=report['guest_key'])
        body = {'official_token': 'AMC-77'}
        self.assertEqual(self.guest.post(url + 'official-reference/', body).status_code, 403)
        self.assertEqual(
            owner.post(url + 'official-reference/', body).data['official_token'], 'AMC-77')
        public = self.guest.get(url).data
        self.assertEqual((public['official_token'], public['has_official_reference']), ('', True))
        self.assertEqual(self.as_user(self.officer).get(url).data['official_token'], 'AMC-77')

    def test_public_names_hide_surnames(self):
        issue_id = self.report(self.as_user(self.asha))['id']
        body = str(self.guest.get(f'/api/issues/{issue_id}/').data)
        self.assertIn('Asha P.', body)
        self.assertNotIn('Patel', body)

    def test_reports_outlive_the_account(self):
        issue_id = self.report(self.as_user(self.asha))['id']
        self.asha.delete()
        self.assertEqual(
            self.guest.get(f'/api/issues/{issue_id}/').data['reported_by_name'], 'Citizen')

    def test_list_query_count_does_not_grow_with_rows(self):
        client = self.as_user(self.asha)
        self.report(client)
        with self.assertNumQueries(3):
            client.get('/api/issues/')
        for _ in range(8):
            self.report(client)
        with self.assertNumQueries(3):
            client.get('/api/issues/')

    def test_guest_reporting_is_rate_limited(self):
        for _ in range(30):
            self.report()
        res = self.guest.post('/api/issues/', {}, format='json')
        self.assertEqual(res.status_code, 429)

    def test_map_caps_pins_and_says_so(self):
        for _ in range(3):
            self.report(latitude='23.21', longitude='72.63')
        with patch('maps.views.MAX_PINS', 2):
            data = self.guest.get('/api/maps/data/').data
        self.assertEqual((len(data['issues']), data['truncated']), (2, True))
        away = self.guest.post(
            '/api/maps/data/', {'north': 10, 'south': 9, 'east': 10, 'west': 9}, format='json')
        self.assertEqual(away.data['issues'], [])

    def test_public_stats_count_confirmed_fixes(self):
        report = self.report()
        self.set_status(report['id'], 'resolved')
        self.verify(APIClient(HTTP_X_REPORT_KEY=report['guest_key']), report['id'], True)
        data = self.guest.get('/api/issues/stats/').data
        self.assertEqual((data['confirmed_fixes'], data['resolved_issues']), (1, 1))
        self.assertEqual(data['average_days_to_fix'], 0.0)


class CarryOverMigrationTests(TestCase):
    def test_supporters_become_followers_and_totals_are_stored(self):
        asha, ravi = make_user('asha'), make_user('ravi')
        issue = Issue.objects.create(
            title='t', description='d', category=IssueCategory.objects.get(slug='garbage'),
            reported_by=asha)
        IssueSupport.objects.create(issue=issue, user=ravi)
        IssueComment.objects.create(issue=issue, user=ravi, content='x')
        Issue.objects.update(supporter_count=0, comment_count=0)

        class LegacyVotes:
            """IssueVote as 0006 sees it: one vote that never became a support."""
            class objects:
                @staticmethod
                def iterator():
                    yield type('Vote', (), {'issue_id': issue.pk, 'user_id': asha.pk})

        class LegacyApps:
            @staticmethod
            def get_model(app, name):
                return LegacyVotes if name == 'IssueVote' else apps.get_model(app, name)

        module = importlib.import_module(
            'issues.migrations.0006_carry_over_votes_and_counts')
        module.carry_over(LegacyApps, None)
        issue.refresh_from_db()
        self.assertEqual((issue.supporter_count, issue.comment_count), (2, 1))
        self.assertEqual(IssueSubscription.objects.filter(issue=issue).count(), 2)

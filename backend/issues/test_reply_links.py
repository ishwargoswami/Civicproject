"""Answers through the reporter's private link."""
from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from core.net import keyed_hash
from notifications.models import Notification

from .models import IssueSubscription, ReplyLink
from .test_handovers import AHMEDABAD, Base, photo, spot

REPLY = '/api/issues/reply/'


class ReplyLinkTests(Base):
    def make(self, issue, user=None, status=201, **headers):
        res = self.client_for(user, **headers).post(f'/api/issues/{issue.pk}/reply-link/')
        self.assertEqual(res.status_code, status, res.data)
        return res.data['key'] if status == 201 else None

    def answer(self, key, answer='started', status=200, **extra):
        kind = 'multipart' if 'photo' in extra else 'json'
        res = APIClient(HTTP_X_REPLY_KEY=key).post(
            REPLY, {'answer': answer, **extra}, format=kind)
        self.assertEqual(res.status_code, status, res.data)
        return res.data

    def look(self, key):
        return APIClient(HTTP_X_REPLY_KEY=key).get(REPLY)

    def test_only_the_reporter_can_make_or_cancel_one(self):
        issue = self.issue()
        for person, code in ((None, 403), (self.officer, 403), (self.worker, 403)):
            self.make(issue, person, status=code)
        key = self.make(issue, self.asha)
        self.assertNotIn(key, ReplyLink.objects.get().key_hash)
        url = f'/api/issues/{issue.pk}/'
        self.assertIsNotNone(self.client_for(self.asha).get(url).data['reply_link_until'])
        self.assertIsNone(self.client_for(self.officer).get(url).data['reply_link_until'])
        self.assertEqual(self.client_for(self.officer).delete(f'{url}reply-link/').status_code, 403)
        self.assertEqual(self.client_for(self.asha).delete(f'{url}reply-link/').status_code, 204)
        self.assertEqual(self.look(key).status_code, 404)

    def test_a_guest_reporter_can_make_one_with_the_report_key(self):
        issue = self.issue(reported_by=None, guest_key_hash=keyed_hash('mine'))
        self.make(issue, status=403, HTTP_X_REPORT_KEY='other')
        self.assertEqual(self.look(self.make(issue, HTTP_X_REPORT_KEY='mine')).status_code, 200)

    def test_started_then_done_waits_for_the_reporter(self):
        issue = self.issue()
        IssueSubscription.objects.create(issue=issue, user=self.asha)
        key = self.make(issue, self.asha)
        self.assertEqual(self.look(key).data['answers'], ['started', 'done'])
        self.assertEqual(self.answer(key, note='Team sent')['answers'], ['done'])
        issue.refresh_from_db()
        self.assertEqual(issue.status, 'in_progress')
        self.assertIn('not from a verified official', Notification.objects.get().message)
        self.answer(key, 'done', status=400)
        data = self.answer(key, 'done', photo=photo(), photo_spot=spot(AHMEDABAD))
        self.assertEqual((data['issue']['status'], data['answers']), ('resolved', []))
        history = APIClient().get(f'/api/issues/{issue.pk}/timeline/').data
        self.assertEqual([row['via_link'] for row in history], [True, True])
        self.act(self.asha, issue, 'verify', actually_fixed=False)
        self.assertEqual(self.look(key).data['answers'], ['started', 'done'])

    def test_the_link_shows_and_does_nothing_more_than_that(self):
        issue = self.issue(official_token='CITY-1')
        key = self.make(issue, self.asha)
        data = self.look(key).data['issue']
        self.assertEqual((data['official_token'], data['is_reporter']), ('', False))
        for wrong in ('closed', 'resolved', '', None):
            self.answer(key, wrong, status=400)
        self.assertEqual(APIClient(HTTP_X_REPORT_KEY=key).post(
            f'/api/issues/{issue.pk}/fixed/').status_code, 403)
        records = APIClient().get('/api/issues/records/').data
        self.assertEqual((records['people'], records['steps']), ([], []))

    def test_a_checked_official_takes_over_from_the_link(self):
        issue = self.issue()
        key = self.make(issue, self.asha)
        self.assertIn('reply_link', self.actions(self.asha, issue))
        self.take(self.officer, issue)
        self.assertNotIn('reply_link', self.actions(self.asha, issue))
        self.assertEqual(self.look(key).data['answers'], [])
        self.answer(key, status=400)
        self.make(issue, self.asha, status=400)

    def test_old_wrong_replaced_and_hidden_links_do_not_work(self):
        issue = self.issue()
        old = self.make(issue, self.asha)
        key = self.make(issue, self.asha)
        for bad in (old, '', 'nonsense'):
            self.assertEqual(self.look(bad).status_code, 404)
            self.answer(bad, status=404)
        self.assertEqual(APIClient().get(REPLY).status_code, 404)
        issue.is_hidden = True
        issue.save()
        self.assertEqual(self.look(key).status_code, 404)
        issue.is_hidden = False
        issue.save()
        ReplyLink.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.look(key).status_code, 404)

    def test_answers_are_limited(self):
        key = self.make(self.issue(), self.asha)
        cache.clear()
        for _ in range(20):
            self.answer(key, 'x', status=400)
        self.answer(key, status=429)

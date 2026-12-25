"""A phone may send the same report again when the first answer got lost."""
from unittest.mock import patch

from rest_framework.test import APIClient

from . import services
from .models import Issue
from .test_handovers import AHMEDABAD, Base

KEY = 'a' * 36


class OfflineReportTests(Base):
    def send(self, user=None, key=KEY, status=201):
        res = self.client_for(user).post('/api/issues/', {
            'title': 'Garbage', 'description': 'Not collected', 'category': 'garbage',
            'latitude': AHMEDABAD[0], 'longitude': AHMEDABAD[1],
            **({'submission_key': key} if key else {}),
        }, format='json')
        self.assertEqual(res.status_code, status, res.data)
        return res.data

    def test_a_guest_who_sends_again_gets_the_same_report_and_a_working_key(self):
        first, again = self.send(), self.send()
        self.assertEqual(first['id'], again['id'])
        self.assertEqual(Issue.objects.count(), 1)
        self.assertNotIn('submission_key', first)
        self.assertNotIn(KEY, Issue.objects.get().submission_hash)
        for key, is_reporter in ((first['guest_key'], False), (again['guest_key'], True)):
            seen = APIClient(HTTP_X_REPORT_KEY=key).get(f"/api/issues/{first['id']}/").data
            self.assertEqual(seen['is_reporter'], is_reporter)

    def test_an_account_who_sends_again_gets_the_same_report(self):
        first, again = self.send(self.asha), self.send(self.asha)
        self.assertEqual(first['id'], again['id'])
        self.assertNotIn('guest_key', again)
        self.send(self.officer, status=400)
        self.send(status=400)
        self.assertEqual(Issue.objects.count(), 1)

    def test_two_copies_at_the_same_moment_make_one_report(self):
        first = self.send(self.asha)
        real = services._already_sent
        answers = iter([lambda *args: None, real])
        with patch.object(services, '_already_sent', side_effect=lambda *a: next(answers)(*a)):
            again = self.send(self.asha)
        self.assertEqual((first['id'], Issue.objects.count()), (again['id'], 1))

    def test_other_reports_stay_separate(self):
        ids = {self.send(key=key)['id'] for key in (None, None, KEY, 'b' * 36)}
        self.assertEqual(len(ids), 4)
        self.send(key='short', status=400)

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from issues.models import Issue, IssueCategory


class OfficialQueueTests(TestCase):
    def setUp(self):
        def user(name, **extra):
            return User.objects.create_user(
                username=name, email=f'{name}@example.com', password='test-pass-123',
                first_name=name, last_name='X', **extra)

        self.officer = user('officer', role='official', is_verified=True)
        self.other = user('other', role='official', is_verified=True)
        self.pending = user('pending', role='official')
        self.client = APIClient()
        self.client.force_authenticate(self.officer)

    def issue(self, **extra):
        return Issue.objects.create(
            title='t', description='d',
            category=IssueCategory.objects.get(slug='garbage'), **extra)

    def test_unverified_official_is_refused(self):
        self.client.force_authenticate(self.pending)
        self.assertEqual(
            self.client.get('/api/auth/officials/dashboard/stats/').status_code, 403)

    def test_stats_are_measured(self):
        now = timezone.now()
        self.issue(assigned_to=self.officer, status='assigned',
                   sla_due_at=now - timedelta(days=1))
        fixed = self.issue(assigned_to=self.officer, status='resolved')
        Issue.objects.filter(pk=fixed.pk).update(
            created_at=now - timedelta(days=4), resolved_at=now)
        self.issue()
        data = self.client.get('/api/auth/officials/dashboard/stats/').data
        self.assertEqual((data['total'], data['overdue'], data['unassigned']), (2, 1, 1))
        self.assertEqual(data['average_days_to_fix'], 4.0)

    def test_queue_is_paginated_most_urgent_first(self):
        for priority in ('low', 'critical', 'medium'):
            self.issue(assigned_to=self.officer, priority=priority, priority_confirmed=True)
        data = self.client.get(
            '/api/auth/officials/assigned-issues/', {'page_size': 2}).data
        self.assertEqual(data['count'], 3)
        self.assertEqual([i['priority'] for i in data['results']], ['critical', 'medium'])

    def test_equal_issues_come_in_the_order_they_were_reported(self):
        # A priority nobody confirmed does not move an issue up.
        start = timezone.now()
        reported = []
        for minute, priority in enumerate(('low', 'critical', 'medium', 'high', 'low', 'critical')):
            issue = self.issue(assigned_to=self.officer, priority=priority)
            Issue.objects.filter(pk=issue.pk).update(created_at=start + timedelta(minutes=minute))
            reported.append(str(issue.pk))
        data = self.client.get('/api/auth/officials/assigned-issues/').data
        self.assertEqual([str(i['id']) for i in data['results']], reported)

    def test_priority_needs_the_assignee_and_is_logged(self):
        issue = self.issue(assigned_to=self.officer)
        url = f'/api/auth/officials/issues/{issue.pk}/priority/'
        self.assertEqual(self.client.post(url, {'priority': 'high'}).status_code, 200)
        activity = self.client.get('/api/auth/officials/recent-activities/')
        self.assertEqual(activity.data['results'][0]['event_type'], 'priority_changed')
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.post(url, {'priority': 'low'}).status_code, 403)

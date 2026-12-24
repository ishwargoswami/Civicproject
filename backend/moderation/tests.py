from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from issues.models import Issue, IssueCategory, IssueComment

from .models import ContentReport


class ModerationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.guest = APIClient()
        self.users = {
            role: User.objects.create_user(
                username=role, email=f'{role}@example.com', password='test-pass-123',
                first_name=role, last_name='X', role=role, is_verified=True)
            for role in ('citizen', 'official', 'admin')
        }
        self.author = User.objects.create_user(
            username='author', email='author@example.com', password='test-pass-123',
            first_name='Author', last_name='X')
        self.issue = Issue.objects.create(
            title='Rude title', description='d', reported_by=self.author,
            category=IssueCategory.objects.get(slug='garbage'),
            latitude='23.2', longitude='72.6')
        self.comment = IssueComment.objects.create(
            issue=self.issue, user=self.author, content='Rude comment')

    def client_for(self, role):
        client = APIClient()
        client.force_authenticate(self.users[role])
        return client

    def report(self, client, **target):
        return client.post(
            '/api/moderation/reports/', {'reason': 'abuse', **target}, format='json')

    def decide(self, action):
        pk = ContentReport.objects.filter(status='open').first().pk
        return self.client_for('admin').post(
            f'/api/moderation/reports/{pk}/decide/', {'action': action}, format='json')

    def test_same_person_counts_once_and_needs_exactly_one_target(self):
        for _ in range(2):
            self.assertEqual(self.report(self.guest, issue=str(self.issue.pk)).status_code, 201)
        self.assertEqual(ContentReport.objects.count(), 1)
        self.assertEqual(self.report(self.guest).status_code, 400)

    def test_only_admins_see_and_decide(self):
        self.report(self.guest, issue=str(self.issue.pk))
        url = '/api/moderation/reports/'
        for role in ('citizen', 'official'):
            client = self.client_for(role)
            self.assertEqual(client.get(url).status_code, 403)
            self.assertEqual(client.post(f'{url}1/decide/', {'action': 'hide'}).status_code, 403)
        self.assertEqual(self.client_for('admin').get(url).data['count'], 1)

    def test_hidden_issue_disappears_everywhere_public(self):
        self.report(self.guest, issue=str(self.issue.pk))
        self.report(self.client_for('citizen'), issue=str(self.issue.pk))
        self.assertEqual(self.decide('hide').status_code, 200)
        self.assertFalse(ContentReport.objects.filter(status='open').exists())
        url = f'/api/issues/{self.issue.pk}/'
        self.assertEqual(self.guest.get(url).status_code, 404)
        self.assertEqual(self.guest.get(
            f'/api/issues/track/{self.issue.tracking_code}/').status_code, 404)
        self.assertEqual(self.client_for('official').get(url).status_code, 404)
        self.assertEqual(self.guest.get('/api/issues/').data['count'], 0)
        self.assertEqual(self.guest.get('/api/maps/data/').data['issues'], [])
        nearby = {'lat': 23.2, 'lng': 72.6, 'category': 'garbage'}
        self.assertEqual(self.guest.get('/api/issues/nearby/', nearby).data['count'], 0)
        self.assertEqual(self.guest.get('/api/issues/stats/').data['total_issues'], 0)
        queue = self.client_for('official').get('/api/auth/officials/unassigned-issues/')
        self.assertEqual(queue.data['count'], 0)
        self.assertEqual(self.client_for('admin').get(url).status_code, 200)

    def test_hiding_a_comment_and_suspending_its_author(self):
        self.report(self.guest, comment=self.comment.pk)
        self.assertEqual(self.decide('suspend_author').status_code, 200)
        self.assertEqual(
            self.guest.get(f'/api/issues/{self.issue.pk}/comments/').data['count'], 0)
        self.assertEqual(
            self.guest.get(f'/api/issues/{self.issue.pk}/').data['comments_count'], 0)
        login = self.guest.post('/api/auth/login/', {
            'email': 'author@example.com', 'password': 'test-pass-123'}, format='json')
        self.assertEqual(login.status_code, 400)

    def test_dismiss_keeps_content(self):
        self.report(self.guest, issue=str(self.issue.pk))
        self.decide('dismiss')
        self.assertEqual(self.guest.get(f'/api/issues/{self.issue.pk}/').status_code, 200)

    def test_blocking_hides_comments_for_the_blocker_only(self):
        client = self.client_for('citizen')
        url = f'/api/moderation/blocks/{self.author.pk}/'
        comments = f'/api/issues/{self.issue.pk}/comments/'
        self.assertEqual(client.put(url).status_code, 204)
        self.assertEqual(client.get(comments).data['count'], 0)
        self.assertEqual(self.guest.get(comments).data['count'], 1)
        self.assertEqual(len(client.get('/api/moderation/blocks/').data['results']), 1)
        client.delete(url)
        self.assertEqual(client.get(comments).data['count'], 1)
        own = f"/api/moderation/blocks/{self.users['citizen'].pk}/"
        self.assertEqual(client.put(own).status_code, 400)

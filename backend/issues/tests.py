"""Issue persistence tests (PR 1): create must save and list must show it.

Regression coverage for the live-QA silent write failure, plus the
citizen-cannot-self-resolve guard.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Issue, IssueCategory

User = get_user_model()


class IssuePersistenceTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='citizen', email='citizen@example.com',
            password='test-pass-123', first_name='Ci', last_name='Tizen',
        )
        self.category = IssueCategory.objects.create(
            name='Infrastructure', slug='infrastructure')
        self.client.force_authenticate(self.user)

    def test_create_issue_persists_and_appears_in_list(self):
        response = self.client.post('/api/issues/', {
            'title': 'Pothole near sector 7',
            'description': 'Large pothole on the main road',
            'category': self.category.id,
            'priority': 'high',
            'address': 'Sector 7, Gandhinagar',
        }, format='json')
        self.assertIn(response.status_code, (200, 201))
        self.assertTrue(Issue.objects.filter(
            title='Pothole near sector 7').exists())

        listing = self.client.get('/api/issues/')
        self.assertEqual(listing.status_code, 200)
        results = listing.data.get('results', listing.data)
        self.assertTrue(any(
            item['title'] == 'Pothole near sector 7' for item in results))

    def test_reporter_cannot_self_resolve_via_patch(self):
        issue = Issue.objects.create(
            title='Broken streetlight', description='Dark stretch',
            category=self.category, address='Sector 7',
            reported_by=self.user,
        )
        response = self.client.patch(
            f'/api/issues/{issue.id}/', {'status': 'resolved'},
            format='json')
        self.assertEqual(response.status_code, 200)
        issue.refresh_from_db()
        self.assertEqual(issue.status, 'open')

"""Notifications API tests (PR 1): endpoints previously 404'd."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Notification

User = get_user_model()


class NotificationApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='citizen', email='citizen@example.com',
            password='test-pass-123', first_name='Ci', last_name='Tizen',
        )
        self.notification = Notification.objects.create(
            recipient=self.user, notification_type='issue_update',
            title='Issue assigned', message='Your issue was assigned.',
        )
        self.client.force_authenticate(self.user)

    def test_list_returns_notifications_and_unread_count(self):
        response = self.client.get('/api/notifications/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['unreadCount'], 1)
        self.assertEqual(len(response.data['notifications']), 1)
        self.assertFalse(response.data['notifications'][0]['isRead'])

    def test_mark_read_and_read_all(self):
        response = self.client.patch(
            f'/api/notifications/{self.notification.id}/read/')
        self.assertEqual(response.status_code, 200)
        self.notification.refresh_from_db()
        self.assertTrue(self.notification.is_read)

        Notification.objects.create(
            recipient=self.user, notification_type='system_announcement',
            title='Hello', message='Welcome',
        )
        response = self.client.patch('/api/notifications/read-all/')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Notification.objects.filter(
            recipient=self.user, is_read=False).exists())

    def test_settings_round_trip(self):
        response = self.client.patch('/api/notifications/settings/', {
            'emailNotifications': False,
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['emailNotifications'])

    def test_other_users_notifications_are_not_visible(self):
        other = User.objects.create_user(
            username='other', email='other@example.com',
            password='test-pass-123', first_name='Ot', last_name='Her',
        )
        self.client.force_authenticate(other)
        response = self.client.patch(
            f'/api/notifications/{self.notification.id}/read/')
        self.assertEqual(response.status_code, 404)

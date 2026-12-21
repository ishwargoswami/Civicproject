"""Auth foundation tests: OTP order and duplicate handling (PR 1).

Regression coverage for the live-QA findings: duplicate signup was only
rejected AFTER OTP verification, and registration did not require a
verified OTP at all.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import OTPVerification

User = get_user_model()


class RegistrationOtpFlowTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        User.objects.create_user(
            username='existing', email='existing@example.com',
            password='test-pass-123', first_name='Ex', last_name='Isting',
        )

    def test_otp_send_rejects_duplicate_email_before_sending(self):
        response = self.client.post('/api/auth/otp/send/', {
            'email': 'existing@example.com', 'purpose': 'registration',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('already exists', response.data['message'])
        self.assertFalse(OTPVerification.objects.filter(
            email='existing@example.com').exists())

    def test_register_requires_verified_otp(self):
        response = self.client.post('/api/auth/register/', {
            'email': 'new@example.com', 'username': 'new',
            'first_name': 'New', 'last_name': 'User',
            'password': 'test-pass-123', 'password_confirm': 'test-pass-123',
            'role': 'citizen',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(email='new@example.com').exists())

    def test_register_succeeds_after_verified_otp_and_consumes_it(self):
        OTPVerification.objects.create(
            email='new@example.com', purpose='registration',
            otp_code='123456', is_verified=True,
            verified_at=timezone.now(),
            expires_at=timezone.now() + timezone.timedelta(minutes=10),
        )
        response = self.client.post('/api/auth/register/', {
            'email': 'new@example.com', 'username': 'new',
            'first_name': 'New', 'last_name': 'User',
            'password': 'test-pass-123', 'password_confirm': 'test-pass-123',
            'role': 'citizen',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertTrue(User.objects.filter(email='new@example.com').exists())
        self.assertFalse(OTPVerification.objects.filter(
            email='new@example.com').exists())

    def test_login_wrong_password_is_plain_message(self):
        response = self.client.post('/api/auth/login/', {
            'email': 'existing@example.com', 'password': 'wrong-pass',
        }, format='json')
        self.assertEqual(response.status_code, 400)

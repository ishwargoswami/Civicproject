"""Auth foundation tests: OTP order, citizen-only gate, and OTP abuse protection."""
import io
from contextlib import redirect_stdout
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import OTPVerification

User = get_user_model()


class RegistrationOtpFlowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.client = APIClient()
        User.objects.create_user(
            username='existing', email='existing@example.com',
            password='test-pass-123', first_name='Ex', last_name='Isting',
        )

    def _create_verified_otp(self, email):
        return OTPVerification.objects.create(
            email=email, purpose='registration',
            otp_code='123456', is_verified=True,
            verified_at=timezone.now(),
            expires_at=timezone.now() + timezone.timedelta(minutes=10),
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
        self._create_verified_otp('new@example.com')
        response = self.client.post('/api/auth/register/', {
            'email': 'new@example.com', 'username': 'new',
            'first_name': 'New', 'last_name': 'User',
            'password': 'test-pass-123', 'password_confirm': 'test-pass-123',
            'role': 'citizen',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(email='new@example.com')
        self.assertEqual(user.role, 'citizen')
        self.assertTrue(user.is_verified)
        self.assertFalse(OTPVerification.objects.filter(
            email='new@example.com').exists())

    def test_register_defaults_to_citizen_when_role_omitted(self):
        self._create_verified_otp('omitted@example.com')
        response = self.client.post('/api/auth/register/', {
            'email': 'omitted@example.com', 'username': 'omitted',
            'first_name': 'Omitted', 'last_name': 'Role',
            'password': 'test-pass-123', 'password_confirm': 'test-pass-123',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(email='omitted@example.com')
        self.assertEqual(user.role, 'citizen')

    def test_register_rejects_privileged_and_non_citizen_roles(self):
        for idx, disallowed_role in enumerate(('official', 'admin', 'society')):
            email = f'blocked{idx}@example.com'
            self._create_verified_otp(email)
            response = self.client.post('/api/auth/register/', {
                'email': email, 'username': f'blocked{idx}',
                'first_name': 'Blocked', 'last_name': 'User',
                'password': 'test-pass-123', 'password_confirm': 'test-pass-123',
                'role': disallowed_role,
            }, format='json')
            self.assertEqual(response.status_code, 400, f'Expected 400 for role={disallowed_role}')
            self.assertFalse(User.objects.filter(email=email).exists())

    def test_login_wrong_password_is_plain_message(self):
        response = self.client.post('/api/auth/login/', {
            'email': 'existing@example.com', 'password': 'wrong-pass',
        }, format='json')
        self.assertEqual(response.status_code, 400)

    def test_otp_send_rate_limited_after_threshold(self):
        with patch('accounts.serializers.OTPVerificationSerializer.send_otp_email'):
            for _ in range(5):
                res = self.client.post('/api/auth/otp/send/', {
                    'email': 'throttle@example.com', 'purpose': 'registration',
                }, format='json')
                self.assertEqual(res.status_code, 200)

            blocked = self.client.post('/api/auth/otp/send/', {
                'email': 'throttle@example.com', 'purpose': 'registration',
            }, format='json')
            self.assertEqual(blocked.status_code, 429)

    def test_otp_verify_locks_out_after_failed_attempts_and_invalidates_otp(self):
        otp = OTPVerification.objects.create(
            email='brute@example.com', purpose='registration', otp_code='654321',
        )
        for _ in range(4):
            res = self.client.post('/api/auth/otp/verify/', {
                'email': 'brute@example.com', 'otp_code': '000000', 'purpose': 'registration',
            }, format='json')
            self.assertEqual(res.status_code, 400)

        fifth = self.client.post('/api/auth/otp/verify/', {
            'email': 'brute@example.com', 'otp_code': '000000', 'purpose': 'registration',
        }, format='json')
        self.assertEqual(fifth.status_code, 429)
        self.assertFalse(OTPVerification.objects.filter(pk=otp.pk).exists())

    def test_otp_email_fallback_does_not_log_otp_code(self):
        class ImmediateThread:
            def __init__(self, target, daemon=True):
                self._target = target

            def start(self):
                self._target()

        stdout = io.StringIO()
        with patch('threading.Thread', ImmediateThread), redirect_stdout(stdout):
            with self.settings(EMAIL_HOST_USER='', EMAIL_HOST_PASSWORD='', BREVO_API_KEY='', RESEND_API_KEY=''):
                res = self.client.post('/api/auth/otp/send/', {
                    'email': 'nolog@example.com', 'purpose': 'registration',
                }, format='json')
        self.assertEqual(res.status_code, 200)
        otp = OTPVerification.objects.get(email='nolog@example.com')
        self.assertNotIn(otp.otp_code, stdout.getvalue())

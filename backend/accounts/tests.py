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
        self.assertFalse(user.is_verified)  # only staff verify people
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
        with patch('accounts.views.issue_otp'):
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
            def __init__(self, target, args=(), daemon=True):
                self._target, self._args = target, args

            def start(self):
                self._target(*self._args)

        stdout = io.StringIO()
        with patch('threading.Thread', ImmediateThread), redirect_stdout(stdout):
            with self.settings(EMAIL_HOST_USER='', EMAIL_HOST_PASSWORD='', BREVO_API_KEY='', RESEND_API_KEY=''):
                res = self.client.post('/api/auth/otp/send/', {
                    'email': 'nolog@example.com', 'purpose': 'registration',
                }, format='json')
        self.assertEqual(res.status_code, 200)
        otp = OTPVerification.objects.get(email='nolog@example.com')
        self.assertNotIn(otp.otp_code, stdout.getvalue())


class PasswordAndSessionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='asha', email='asha@example.com', password='old-pass-9182',
            first_name='Asha', last_name='Patel',
        )

    def _login(self, password):
        return self.client.post('/api/auth/login/', {
            'email': 'asha@example.com', 'password': password,
        }, format='json')

    def _refresh(self, token):
        return self.client.post(
            '/api/auth/token/refresh/', {'refresh': token}, format='json').status_code

    def test_reset_changes_password_once_and_signs_out_devices(self):
        old_session = self._login('old-pass-9182').data['refresh']
        with patch('accounts.otp.deliver_otp'):
            res = self.client.post(
                '/api/auth/password/reset/', {'email': 'ASHA@example.com'}, format='json')
        self.assertEqual(res.status_code, 200)
        otp = OTPVerification.objects.get(purpose='password_reset')
        payload = {'email': 'asha@example.com', 'otp_code': otp.otp_code,
                   'new_password': 'new-pass-7431'}

        weak = self.client.post('/api/auth/password/reset/confirm/',
                                {**payload, 'new_password': '12345'}, format='json')
        self.assertEqual(weak.status_code, 400)
        done = self.client.post('/api/auth/password/reset/confirm/', payload, format='json')
        self.assertEqual(done.status_code, 200)
        self.assertEqual(self._login('old-pass-9182').status_code, 400)
        self.assertEqual(self._login('new-pass-7431').status_code, 200)
        self.assertEqual(self._refresh(old_session), 401)
        again = self.client.post('/api/auth/password/reset/confirm/', payload, format='json')
        self.assertEqual(again.status_code, 400)

    def test_reset_does_not_reveal_whether_an_account_exists(self):
        with patch('accounts.otp.deliver_otp'):
            known = self.client.post(
                '/api/auth/password/reset/', {'email': 'asha@example.com'}, format='json')
            unknown = self.client.post(
                '/api/auth/password/reset/', {'email': 'nobody@example.com'}, format='json')
        self.assertEqual((known.status_code, known.data), (unknown.status_code, unknown.data))
        self.assertFalse(OTPVerification.objects.filter(email='nobody@example.com').exists())

    def test_reset_code_is_destroyed_after_five_wrong_guesses(self):
        otp = OTPVerification.objects.create(
            email='asha@example.com', purpose='password_reset', otp_code='654321')
        for _ in range(5):
            res = self.client.post('/api/auth/password/reset/confirm/', {
                'email': 'asha@example.com', 'otp_code': '000000',
                'new_password': 'new-pass-7431'}, format='json')
        self.assertEqual(res.status_code, 429)
        self.assertFalse(OTPVerification.objects.filter(pk=otp.pk).exists())

    def test_registration_code_cannot_reset_a_password(self):
        OTPVerification.objects.create(
            email='asha@example.com', purpose='registration', otp_code='654321')
        res = self.client.post('/api/auth/password/reset/confirm/', {
            'email': 'asha@example.com', 'otp_code': '654321',
            'new_password': 'new-pass-7431'}, format='json')
        self.assertEqual(res.status_code, 400)

    def test_logout_ends_the_session_on_the_server(self):
        refresh = self._login('old-pass-9182').data['refresh']
        self.assertEqual(
            self.client.post('/api/auth/logout/', {'refresh': refresh}, format='json').status_code,
            200)
        self.assertEqual(self._refresh(refresh), 401)

    def test_login_locks_after_repeated_failures(self):
        for _ in range(10):
            self.assertEqual(self._login('wrong').status_code, 400)
        self.assertEqual(self._login('old-pass-9182').status_code, 429)

    def test_same_name_at_another_provider_can_register(self):
        with patch('accounts.otp.deliver_otp'):
            sent = self.client.post(
                '/api/auth/otp/send/', {'email': 'asha@other.example'}, format='json')
        self.assertEqual(sent.status_code, 200)
        OTPVerification.objects.filter(email='asha@other.example').update(
            is_verified=True, verified_at=timezone.now())
        res = self.client.post('/api/auth/register/', {
            'email': 'asha@other.example', 'first_name': 'A', 'last_name': 'B',
            'password': 'new-pass-7431', 'password_confirm': 'new-pass-7431'}, format='json')
        self.assertEqual(res.status_code, 201)

    def test_user_list_is_not_public(self):
        self.assertEqual(self.client.get('/api/auth/users/').status_code, 401)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get('/api/auth/users/').status_code, 403)

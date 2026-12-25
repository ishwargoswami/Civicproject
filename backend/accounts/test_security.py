"""Attacks that must keep failing. Each one worked once or is easy to reopen."""
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .models import User

PASSWORD = 'local-Test-9x'


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.asha = self.user('asha')

    def user(self, name, **extra):
        return User.objects.create_user(
            username=name, email=f'{name}@example.test', password=PASSWORD,
            first_name=name, last_name='X', **extra)

    def login(self, password=PASSWORD, **headers):
        return APIClient().post(
            '/api/auth/login/', {'email': self.asha.email, 'password': password},
            format='json', **headers)


class AddressTests(Base):
    def blocked(self, header, attempts=12):
        return sum(
            self.login('wrong', **{header: f'9.9.9.{n}'}).status_code == 429
            for n in range(attempts))

    def test_made_up_forwarded_addresses_do_not_reset_the_limit(self):
        self.assertEqual(self.blocked('HTTP_X_FORWARDED_FOR'), 2)

    @override_settings(CLIENT_IP_HEADER='')
    def test_the_host_header_is_ignored_unless_configured(self):
        self.assertEqual(self.blocked('HTTP_CF_CONNECTING_IP'), 2)

    @override_settings(CLIENT_IP_HEADER='CF-Connecting-IP')
    def test_real_visitors_behind_the_host_are_told_apart(self):
        self.assertEqual(self.blocked('HTTP_CF_CONNECTING_IP'), 0)

    @override_settings(CLIENT_IP_HEADER='CF-Connecting-IP')
    def test_one_home_cannot_rotate_its_ipv6_addresses(self):
        codes = [
            self.login('wrong', HTTP_CF_CONNECTING_IP=f'2001:db8:1:1::{n:x}').status_code
            for n in range(1, 13)]
        self.assertEqual(codes.count(429), 2)

    def test_guest_reports_are_limited_whatever_address_is_claimed(self):
        codes = [
            APIClient().post(
                '/api/issues/', {'title': 't', 'description': 'd', 'category': 'garbage'},
                format='json', HTTP_X_FORWARDED_FOR=f'8.8.8.{n}').status_code
            for n in range(32)]
        self.assertEqual(codes.count(429), 2)


class SignInTests(Base):
    def test_admin_page_stops_password_guessing(self):
        self.user('boss', is_staff=True, is_superuser=True)
        form = {'username': 'boss@example.test'}
        for _ in range(10):
            self.client.post('/admin/login/', {**form, 'password': 'wrong'})
        res = self.client.post('/admin/login/', {**form, 'password': PASSWORD})
        self.assertContains(res, 'Too many failed sign-ins')
        cache.clear()
        res = self.client.post('/admin/login/', {**form, 'password': PASSWORD})
        self.assertEqual(res.status_code, 302)

    def test_a_new_password_ends_open_sessions_at_once(self):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.login().data["token"]}')
        self.assertEqual(client.get('/api/auth/me/').status_code, 200)
        self.asha.set_password('another-Test-9x')
        self.asha.save()
        self.assertEqual(client.get('/api/auth/me/').status_code, 401)

    def test_a_citizen_made_official_still_needs_approval(self):
        self.asha.role = 'official'
        self.asha.save()
        client = APIClient()
        client.force_authenticate(self.asha)
        self.assertEqual(client.get('/api/auth/users/').status_code, 403)


class ChatTests(Base):
    def test_guests_cannot_fill_the_database_with_chats(self):
        codes = [
            APIClient().post('/api/chatbot/session/start/', {}, format='json').status_code
            for _ in range(32)]
        self.assertEqual((codes.count(200), codes.count(429)), (30, 2))

    def test_ratings_are_checked_and_private_to_the_chat(self):
        owner = APIClient()
        owner.force_authenticate(self.asha)
        chat = owner.post('/api/chatbot/session/start/', {}, format='json').data
        body = {'message_id': chat['welcome_message']['id'], 'rating': 5}
        url = '/api/chatbot/message/rate/'
        self.assertEqual(APIClient().post(url, body, format='json').status_code, 403)
        for bad in (999, 'x', None):
            self.assertEqual(
                owner.post(url, {**body, 'rating': bad}, format='json').status_code, 400)
        self.assertEqual(owner.post(url, body, format='json').status_code, 200)

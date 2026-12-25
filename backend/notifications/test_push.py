"""Phone notifications: who gets them, what is sent, and where we may send it."""
import json
from unittest.mock import Mock, patch

import http_ece
import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from . import push
from .models import Notification, PushSubscription
from .services import deliver_pending_pushes, send_notifications

URL = '/api/notifications/push/'
CHROME = 'https://fcm.googleapis.com/fcm/send/'


class Phone:
    """What a browser does: keeps the keys and opens the messages."""

    def __init__(self, name):
        self.endpoint = CHROME + name
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.auth = b'0123456789abcdef'

    def details(self, **changes):
        return {'endpoint': self.endpoint, 'keys': {
            'p256dh': push._encode(push._raw_public(self.key)), 'auth': push._encode(self.auth),
        }, **changes}

    def read(self, body):
        return json.loads(http_ece.decrypt(
            body, private_key=self.key, auth_secret=self.auth, version='aes128gcm'))


class PushTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.asha, self.ravi = (get_user_model().objects.create_user(
            username=name, email=f'{name}@example.com', password='test-pass-123',
            first_name=name, last_name='P') for name in ('asha', 'ravi'))

    def client_for(self, user=None):
        client = APIClient()
        if user:
            client.force_authenticate(user)
        return client

    def sign_up(self, user, phone, status=204):
        res = self.client_for(user).post(URL, phone.details(), format='json')
        self.assertEqual(res.status_code, status, res.data)

    def deliver(self, answer=201):
        with patch('notifications.push.requests.post') as post:
            post.return_value = Mock(status_code=answer, ok=answer < 400)
            deliver_pending_pushes()
        return post.call_args_list

    def test_the_phone_can_read_the_message_and_trust_the_sender(self):
        phone = Phone('one')
        self.sign_up(self.asha, phone)
        send_notifications(
            {self.asha.pk, self.ravi.pk}, kind='issue_update', title='ठीक हुआ?',
            message='x' * 900, issue_id='abc')
        calls = self.deliver()
        self.assertEqual(len(calls), 1)  # Ravi has no phone signed up
        self.assertEqual(calls[0].args[0], phone.endpoint)
        self.assertFalse(calls[0].kwargs['allow_redirects'])
        self.assertNotIn('ठीक'.encode(), calls[0].kwargs['data'])
        message = phone.read(calls[0].kwargs['data'])
        self.assertEqual((message['title'], message['path'], len(message['body'])),
                         ('ठीक हुआ?', '/dashboard/issues/abc', 300))

        token, key = calls[0].kwargs['headers']['Authorization'][len('vapid t='):].split(', k=')
        self.assertEqual(key, self.client_for(self.asha).get(URL).data['publicKey'])
        signer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), push.decode(key))
        claims = jwt.decode(token, signer, algorithms=['ES256'],
                            audience='https://fcm.googleapis.com')
        self.assertTrue(claims['sub'].startswith('http'))
        self.assertEqual(self.deliver(), [])  # never twice

    def test_the_key_stays_the_same_until_the_secret_changes(self):
        first = push.public_key()
        self.assertEqual((first, len(push.decode(first))), (push.public_key(), 65))
        with override_settings(SECRET_KEY='another'):
            self.assertNotEqual(first, push.public_key())

    def test_our_server_only_calls_known_push_services(self):
        for wrong in ('http://fcm.googleapis.com/x', 'https://localhost/x', 'https://169.254.169.254/',
                      'https://fcm.googleapis.com.evil.test/', 'https://evil.test/.push.apple.com',
                      'https://fcm.googleapis.com:8443/x', 'https://a@fcm.googleapis.com/x',
                      'https://push.apple.com.evil.test/', 'https://[bad', '', 'x'):
            phone = Phone('x')
            phone.endpoint = wrong
            self.sign_up(self.asha, phone, status=400)
        for right in ('https://web.push.apple.com/x', 'https://wns2-pn1p.notify.windows.com/w/?token=x',
                      'https://updates.push.services.mozilla.com/wpush/v2/x'):
            self.assertTrue(push.is_push_address(right), right)

    def test_broken_keys_and_strangers_are_refused(self):
        for keys in (None, 'x', {}, {'p256dh': 'AAAA', 'auth': 'AAAA'}, {'p256dh': '%', 'auth': 'é'}):
            res = self.client_for(self.asha).post(
                URL, Phone('x').details(keys=keys), format='json')
            self.assertEqual(res.status_code, 400)
        self.sign_up(None, Phone('x'), status=401)
        self.assertFalse(PushSubscription.objects.exists())

    def test_a_phone_belongs_to_whoever_signed_in_last(self):
        phone = Phone('shared')
        self.sign_up(self.asha, phone)
        self.sign_up(self.ravi, phone)
        self.assertEqual(PushSubscription.objects.get().user, self.ravi)
        gone = {'endpoint': phone.endpoint}
        self.client_for(self.asha).delete(URL, gone, format='json')
        self.assertEqual(PushSubscription.objects.count(), 1)  # not hers any more
        self.client_for(self.ravi).delete(URL, gone, format='json')
        self.assertFalse(PushSubscription.objects.exists())

    def test_one_person_keeps_the_ten_newest_phones(self):
        for number in range(12):
            self.sign_up(self.asha, Phone(f'p{number}'))
        kept = set(PushSubscription.objects.values_list('endpoint', flat=True))
        self.assertEqual(kept, {f'{CHROME}p{number}' for number in range(2, 12)})

    def test_a_phone_that_said_no_is_forgotten_and_an_outage_is_not(self):
        self.sign_up(self.asha, Phone('one'))
        for answer, left in ((500, 1), (410, 0)):
            send_notifications({self.asha.pk}, kind='issue_update', title='t', message='m')
            with self.assertLogs('notifications.push') if answer == 500 else self.assertNoLogs():
                self.deliver(answer)
            self.assertEqual(PushSubscription.objects.count(), left)
        self.assertEqual(Notification.objects.count(), 2)  # still in the app

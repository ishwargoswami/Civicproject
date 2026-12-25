"""Phone notifications (Web Push). No account with any push company is needed.

A phone that says yes gives us an address at its browser maker. We encrypt each
message for that phone (RFC 8291) and sign the request with our own key (RFC 8292),
which is derived from SECRET_KEY so there is nothing to configure. If SECRET_KEY
changes, the app notices the new key and signs up again when it is next opened.
"""
import base64
import json
import logging
import os
import time
from functools import lru_cache
from urllib.parse import urlsplit

import http_ece
import jwt
import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings

logger = logging.getLogger(__name__)

KEEP_TRYING_SECONDS = 24 * 60 * 60  # how long the browser maker holds it for a phone that is off
SIGNATURE_SECONDS = 12 * 60 * 60
CURVE_ORDER = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551

# The address comes from the visitor and our server calls it, so only the known
# push services are accepted: Chrome, Firefox, Safari and Edge.
PUSH_HOSTS = ('fcm.googleapis.com', 'jmt17.google.com')
PUSH_DOMAINS = ('.push.services.mozilla.com', '.push.apple.com', '.notify.windows.com')


def is_push_address(url):
    try:
        parts = urlsplit(url)
        host, port = parts.hostname or '', parts.port
    except ValueError:
        return False
    return (
        parts.scheme == 'https' and port in (None, 443) and '@' not in parts.netloc
        and (host in PUSH_HOSTS or host.endswith(PUSH_DOMAINS))
    )


def decode(text):
    return base64.urlsafe_b64decode(text + '=' * (-len(text) % 4))


def _encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def _raw_public(key):
    return key.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


@lru_cache(maxsize=2)
def _signing_key(secret):
    seed = HKDF(hashes.SHA256(), 48, salt=None, info=b'web push signing key').derive(
        secret.encode())
    return ec.derive_private_key(
        int.from_bytes(seed, 'big') % (CURVE_ORDER - 1) + 1, ec.SECP256R1())


def public_key():
    """What the browser needs to accept messages from this server only."""
    return _encode(_raw_public(_signing_key(settings.SECRET_KEY)))


def are_valid_keys(p256dh, auth):
    try:
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), decode(p256dh))
        return len(decode(auth)) == 16
    except ValueError:
        return False


def send_push(subscription, message):
    """Returns 'sent', 'gone' when the phone no longer wants it, or 'failed'."""
    parts = urlsplit(subscription.endpoint)
    key = _signing_key(settings.SECRET_KEY)
    try:
        body = http_ece.encrypt(
            json.dumps(message, ensure_ascii=False).encode(), salt=os.urandom(16),
            private_key=ec.generate_private_key(ec.SECP256R1()),
            dh=decode(subscription.p256dh), auth_secret=decode(subscription.auth),
            version='aes128gcm')
        token = jwt.encode({
            'aud': f'{parts.scheme}://{parts.netloc}', 'sub': settings.FRONTEND_URL,
            'exp': int(time.time()) + SIGNATURE_SECONDS,
        }, key, algorithm='ES256')
        response = requests.post(
            subscription.endpoint, data=body, timeout=10, allow_redirects=False,
            headers={
                'Authorization': f'vapid t={token}, k={public_key()}',
                'Content-Encoding': 'aes128gcm', 'Content-Type': 'application/octet-stream',
                'TTL': str(KEEP_TRYING_SECONDS), 'Urgency': 'high',
            })
    except Exception:
        # The address is private to one phone, so only its host is logged.
        logger.exception('Push to %s failed', parts.hostname)
        return 'failed'
    if response.status_code in (404, 410):
        return 'gone'
    if response.ok:
        return 'sent'
    logger.warning('Push to %s was refused: %s', parts.hostname, response.status_code)
    return 'failed'

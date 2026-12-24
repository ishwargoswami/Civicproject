"""Who is acting on an issue: a signed-in user, or a guest holding a report key.

A guest receives a random key once, when the report is created. Only its keyed
hash is stored, so a database leak does not let anyone act as the reporter.
"""
import secrets
from dataclasses import dataclass
from typing import Any

from core.net import keyed_hash

GUEST_KEY_HEADER = 'X-Report-Key'

# No 0/O/1/I/L, so a code can be read out over the phone.
CODE_ALPHABET = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'


def generate_tracking_code():
    return 'CP-' + ''.join(secrets.choice(CODE_ALPHABET) for _ in range(8))


def generate_guest_key():
    return secrets.token_urlsafe(32)


@dataclass(frozen=True)
class Actor:
    user: Any = None
    guest_key_hash: str = ''

    @classmethod
    def from_request(cls, request):
        user = request.user if request.user.is_authenticated else None
        key = request.headers.get(GUEST_KEY_HEADER, '').strip()
        return cls(user=user, guest_key_hash=keyed_hash(key) if key else '')

    def is_reporter_of(self, issue):
        if issue.reported_by_id is not None:
            return self.user is not None and self.user.pk == issue.reported_by_id
        return bool(issue.guest_key_hash) and secrets.compare_digest(
            issue.guest_key_hash, self.guest_key_hash
        )

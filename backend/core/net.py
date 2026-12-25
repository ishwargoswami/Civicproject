"""Request helpers shared by every app."""
import hashlib
import hmac
import ipaddress

from django.conf import settings
from django.core.cache import cache


def client_ip(request):
    """The visitor's address, used for logging and abuse limits only.

    X-Forwarded-For is never read: visitors can write anything into it. Only a
    header the host in front of us always overwrites is believed, see
    CLIENT_IP_HEADER in settings.
    """
    header = settings.CLIENT_IP_HEADER
    candidates = [request.headers.get(header)] if header else []
    for value in (*candidates, request.META.get('REMOTE_ADDR')):
        try:
            return str(ipaddress.ip_address((value or '').strip()))
        except ValueError:
            continue
    return 'unknown'


def client_network(request):
    """What limits are counted on. One home owns a whole IPv6 /64."""
    address = client_ip(request)
    if ':' in address:
        return str(ipaddress.ip_network(f'{address}/64', strict=False))
    return address


def keyed_hash(value):
    """One-way hash keyed with SECRET_KEY, so stored values cannot be reversed."""
    return hmac.new(
        settings.SECRET_KEY.encode(), str(value).encode(), hashlib.sha256
    ).hexdigest()


def hit_counter(key, window_seconds):
    """Count one event for ``key`` and return the total within the window."""
    if cache.add(key, 1, timeout=window_seconds):
        return 1
    try:
        return cache.incr(key)
    except ValueError:  # expired between add() and incr()
        cache.set(key, 1, timeout=window_seconds)
        return 1

"""Request helpers shared by every app."""
import hashlib
import hmac

from django.conf import settings
from django.core.cache import cache


def client_ip(request):
    """Best-effort client address, used for logging and abuse limits only."""
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR') or 'unknown'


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

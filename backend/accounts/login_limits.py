"""Slows down password guessing, for the app and for the Django admin alike."""
from django import forms
from django.contrib.admin.forms import AdminAuthenticationForm
from django.core.cache import cache

from core.net import client_network, hit_counter

WINDOW_SECONDS = 900
MAX_FAILURES_PER_ACCOUNT = 10
# Many homes can share one mobile address, so this one is more generous.
MAX_FAILURES_PER_NETWORK = 100

BLOCKED_MESSAGE = (
    'Too many failed sign-ins. Try again in 15 minutes or reset your password.'
)


def _keys(request, login):
    network = client_network(request)
    return f'login_failures:{login}:{network}', f'login_failures_network:{network}'


def is_blocked(request, login):
    account, network = _keys(request, login)
    return (
        cache.get(account, 0) >= MAX_FAILURES_PER_ACCOUNT
        or cache.get(network, 0) >= MAX_FAILURES_PER_NETWORK
    )


def count_failure(request, login):
    for key in _keys(request, login):
        hit_counter(key, WINDOW_SECONDS)


def forget_failures(request, login):
    cache.delete(_keys(request, login)[0])


class LimitedAdminLoginForm(AdminAuthenticationForm):
    def clean(self):
        login = str(self.data.get('username') or '').strip().lower()
        if is_blocked(self.request, login):
            raise forms.ValidationError(BLOCKED_MESSAGE)
        try:
            cleaned = super().clean()
        except forms.ValidationError:
            count_failure(self.request, login)
            raise
        forget_failures(self.request, login)
        return cleaned

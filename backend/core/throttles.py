"""Rate limits.

DRF's ScopedRateThrottle reads its scope from the view, which function views do
not have, so it silently allows everything there. These classes carry their own
scope and work on both kinds of view. Rates live in settings.
"""
from rest_framework.throttling import SimpleRateThrottle


class IdentityThrottle(SimpleRateThrottle):
    """Limit by account when signed in, otherwise by address."""

    scope = None

    def get_cache_key(self, request, view):
        user = request.user
        ident = f'u{user.pk}' if user and user.is_authenticated else self.get_ident(request)
        return self.cache_format % {'scope': self.scope, 'ident': ident}


class AISuggestThrottle(IdentityThrottle):
    scope = 'ai_suggest'


class AIChatThrottle(IdentityThrottle):
    scope = 'ai_chat'


class IssueReportThrottle(IdentityThrottle):
    """Mobile networks share addresses, so the guest allowance is per address
    but deliberately generous."""

    scope = 'issue_report'


class CommentThrottle(IdentityThrottle):
    scope = 'comment'


class ContentReportThrottle(IdentityThrottle):
    scope = 'content_report'

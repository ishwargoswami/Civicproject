"""Notifications API, in the shape src/store/slices/notificationsSlice.ts expects."""
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.notification_models import NotificationPreference

from . import push
from .models import Notification, PushSubscription
from .serializers import NotificationSerializer

# Frontend settings keys <-> NotificationPreference fields. Only channels that
# really deliver something are offered.
SETTINGS_MAP = {
    'emailNotifications': 'email_enabled',
    'issueUpdates': 'email_issue_updates',
}


MAX_PHONES = 10


def _settings_payload(pref):
    return {front: getattr(pref, back) for front, back in SETTINGS_MAP.items()}


class NotificationListView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = Notification.objects.filter(recipient=request.user)
        if request.query_params.get('unreadOnly') in ('true', '1'):
            qs = qs.filter(is_read=False)
        unread_count = Notification.objects.filter(
            recipient=request.user, is_read=False
        ).count()
        try:
            limit = max(1, min(int(request.query_params.get('limit', 50)), 200))
        except (TypeError, ValueError):
            limit = 50
        serializer = NotificationSerializer(qs[:limit], many=True)
        return Response({
            'notifications': serializer.data,
            'unreadCount': unread_count,
        })


class NotificationMarkReadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, pk):
        notification = get_object_or_404(
            Notification, pk=pk, recipient=request.user
        )
        notification.mark_as_read()
        return Response(NotificationSerializer(notification).data)


class NotificationMarkAllReadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request):
        updated = Notification.objects.filter(
            recipient=request.user, is_read=False
        ).update(is_read=True, read_at=timezone.now())
        return Response({'message': 'All notifications marked as read',
                         'updated': updated})


class NotificationSettingsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def _preference(self, user):
        pref, _ = NotificationPreference.objects.get_or_create(user=user)
        return pref

    def get(self, request):
        return Response(_settings_payload(self._preference(request.user)))

    def patch(self, request):
        pref = self._preference(request.user)
        for front, back in SETTINGS_MAP.items():
            if front in request.data:
                setattr(pref, back, bool(request.data[front]))
        pref.save()
        return Response(_settings_payload(pref),
                        status=status.HTTP_200_OK)


class PushView(APIView):
    """This phone wants notifications (POST), or not any more (DELETE)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response({'publicKey': push.public_key()})

    def post(self, request):
        endpoint = str(request.data.get('endpoint') or '')
        keys = request.data.get('keys')
        keys = keys if isinstance(keys, dict) else {}
        p256dh, auth = str(keys.get('p256dh') or ''), str(keys.get('auth') or '')
        if (
            len(endpoint) > 1000 or len(p256dh) > 120 or len(auth) > 40
            or not push.is_push_address(endpoint) or not push.are_valid_keys(p256dh, auth)
        ):
            raise ValidationError({'detail': 'This browser cannot get notifications from us.'})
        # A phone belongs to whoever signed in on it last.
        PushSubscription.objects.update_or_create(
            endpoint=endpoint, defaults={'user': request.user, 'p256dh': p256dh, 'auth': auth})
        kept = PushSubscription.objects.filter(user=request.user).values_list('pk', flat=True)
        PushSubscription.objects.filter(user=request.user).exclude(
            pk__in=list(kept[:MAX_PHONES])).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    def delete(self, request):
        PushSubscription.objects.filter(
            user=request.user, endpoint=str(request.data.get('endpoint') or '')).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

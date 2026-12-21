"""Notifications API.

Implemented for PR 1 (foundation): the frontend already called these
endpoints, but the backend had no views, so every call 404'd. Responses
match the shape src/store/slices/notificationsSlice.ts expects.
"""
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.notification_models import NotificationPreference

from .models import Notification
from .serializers import NotificationSerializer

# Frontend settings keys <-> NotificationPreference fields.
SETTINGS_MAP = {
    'emailNotifications': 'email_enabled',
    'pushNotifications': 'push_enabled',
    'issueUpdates': 'email_issue_updates',
    'eventReminders': 'email_event_reminders',
    'forumReplies': 'email_forum_replies',
    'systemNotifications': 'email_system_updates',
}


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
            limit = min(int(request.query_params.get('limit', 50)), 200)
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

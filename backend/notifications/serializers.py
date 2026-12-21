from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    """Serializer matching the frontend Notification shape (camelCase)."""

    type = serializers.CharField(source='notification_type', read_only=True)
    isRead = serializers.BooleanField(source='is_read', read_only=True)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    readAt = serializers.DateTimeField(source='read_at', read_only=True)
    actionUrl = serializers.CharField(source='action_url', read_only=True)

    class Meta:
        model = Notification
        fields = [
            'id', 'type', 'title', 'message', 'data', 'isRead',
            'priority', 'createdAt', 'readAt', 'actionUrl',
        ]
        read_only_fields = fields

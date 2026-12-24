from rest_framework import serializers

from issues.models import Issue, IssueComment

from .models import ContentReport, UserBlock
from .services import content_author


class ContentReportCreateSerializer(serializers.Serializer):
    issue = serializers.PrimaryKeyRelatedField(
        queryset=Issue.objects.visible(), required=False
    )
    comment = serializers.PrimaryKeyRelatedField(
        queryset=IssueComment.objects.filter(is_approved=True), required=False
    )
    reason = serializers.ChoiceField(choices=ContentReport.REASONS)
    note = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')

    def validate(self, attrs):
        if ('issue' in attrs) == ('comment' in attrs):
            raise serializers.ValidationError('Report either an issue or a comment.')
        return attrs


class ContentReportSerializer(serializers.ModelSerializer):
    """Queue entry for moderators. Reporters stay anonymous, even here."""

    reason_label = serializers.CharField(source='get_reason_display')
    target_type = serializers.SerializerMethodField()
    issue_id = serializers.SerializerMethodField()
    preview = serializers.SerializerMethodField()
    author_name = serializers.SerializerMethodField()
    can_suspend = serializers.SerializerMethodField()
    is_hidden = serializers.SerializerMethodField()

    class Meta:
        model = ContentReport
        fields = [
            'id', 'target_type', 'issue_id', 'preview', 'author_name', 'can_suspend',
            'is_hidden', 'reason', 'reason_label', 'note', 'status', 'created_at',
        ]

    def get_target_type(self, obj):
        return 'issue' if obj.issue_id else 'comment'

    def get_issue_id(self, obj):
        return str(obj.issue_id or obj.comment.issue_id)

    def get_preview(self, obj):
        return obj.issue.title if obj.issue_id else obj.comment.content[:300]

    def get_author_name(self, obj):
        author = content_author(obj.target)
        return author.full_name if author else 'Guest'

    def get_can_suspend(self, obj):
        author = content_author(obj.target)
        return bool(author and author.is_active)

    def get_is_hidden(self, obj):
        return obj.issue.is_hidden if obj.issue_id else not obj.comment.is_approved


class UserBlockSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source='blocked_id')
    name = serializers.CharField(source='blocked.public_name')

    class Meta:
        model = UserBlock
        fields = ['user_id', 'name', 'created_at']

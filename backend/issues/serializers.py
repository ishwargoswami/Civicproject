"""DRF serializers for the issues core loop."""
import math

from django.utils import timezone
from rest_framework import serializers

from . import handovers
from .models import (
    Handover,
    Issue,
    IssueCategory,
    IssueComment,
    IssueImage,
    IssueStatusHistory,
    IssueTimeline,
    IssueVerification,
    ReplyLink,
)
from .categories import resolve_category
from .identity import Actor
from .services import create_issue, verification_state
from .workflow import allowed_actions
from .photo_spot import check_spots
from .uploads import validate_uploaded_image
from core.permissions import is_official_or_admin

ANONYMOUS_NAME = 'Citizen'


def _public_display_name(user):
    """A name that is safe to publish (never email, phone or a full surname)."""
    return user.public_name if user else ANONYMOUS_NAME


class CategoryReferenceField(serializers.Field):
    """Accept canonical slug, legacy slug, or ID; serialize canonical slug."""

    def to_internal_value(self, data):
        return resolve_category(data)

    def to_representation(self, value):
        return value.slug if value else None


class IssueCategorySerializer(serializers.ModelSerializer):
    """Serializer for issue categories."""

    class Meta:
        model = IssueCategory
        fields = ['id', 'name', 'slug', 'description', 'icon', 'color', 'is_active']


class IssueImageSerializer(serializers.ModelSerializer):
    """Serializer for issue images."""

    class Meta:
        model = IssueImage
        fields = ['id', 'image', 'caption', 'created_at']


class IssueCommentSerializer(serializers.ModelSerializer):
    """Serializer for issue comments (never exposes user email/phone)."""

    user_name = serializers.SerializerMethodField()
    user_avatar = serializers.SerializerMethodField()
    replies = serializers.SerializerMethodField()

    class Meta:
        model = IssueComment
        fields = [
            'id',
            'content',
            'user',
            'user_name',
            'user_avatar',
            'parent',
            'replies',
            'is_approved',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['user', 'is_approved']
        extra_kwargs = {'content': {'max_length': 2000}}

    def get_user_name(self, obj):
        return _public_display_name(obj.user)

    def get_user_avatar(self, obj):
        if obj.user.avatar and hasattr(obj.user.avatar, 'url'):
            try:
                return obj.user.avatar.url
            except ValueError:
                return None
        return None

    def get_replies(self, obj):
        replies = getattr(obj, 'visible_replies', None)
        if replies is None:
            return []
        return IssueCommentSerializer(replies, many=True, context=self.context).data


class IssueStatusHistorySerializer(serializers.ModelSerializer):
    """Serializer for immutable status transition history (oldest -> newest)."""

    actor_name = serializers.SerializerMethodField()
    actor_role = serializers.CharField(
        source='actor.role', read_only=True, default=None
    )

    class Meta:
        model = IssueStatusHistory
        fields = [
            'id',
            'from_status',
            'to_status',
            'actor',
            'actor_name',
            'actor_role',
            'note',
            'via_link',
            'created_at',
        ]
        read_only_fields = fields

    def get_actor_name(self, obj):
        return _public_display_name(obj.actor)


class IssueVerificationSerializer(serializers.ModelSerializer):
    """Serializer for citizen fix verifications."""

    user_name = serializers.SerializerMethodField()

    class Meta:
        model = IssueVerification
        fields = [
            'id',
            'issue',
            'user',
            'user_name',
            'cycle',
            'actually_fixed',
            'photo',
            'note',
            'created_at',
        ]
        read_only_fields = ['id', 'issue', 'user', 'cycle', 'created_at']

    def get_user_name(self, obj):
        return _public_display_name(obj.user)


def normalize_legacy_zero_zero_output(data):
    """Ensure legacy (0, 0) coordinate pairs serialize as null end-to-end."""
    lat = data.get('latitude')
    lng = data.get('longitude')
    if lat is not None and lng is not None:
        try:
            if float(lat) == 0.0 and float(lng) == 0.0:
                data['latitude'] = None
                data['longitude'] = None
                if 'coordinates' in data:
                    data['coordinates'] = None
                if 'accuracy_m' in data:
                    data['accuracy_m'] = None
        except (TypeError, ValueError):
            pass
    return data


class IssueLocationValidationMixin:
    """Shared coordinate and GPS accuracy validation without duplicating logic."""

    def validate_latitude(self, value):
        if value is not None:
            numeric = float(value)
            if not math.isfinite(numeric) or not (-90 <= numeric <= 90):
                raise serializers.ValidationError(
                    'Latitude must be between -90 and 90.'
                )
        return value

    def validate_longitude(self, value):
        if value is not None:
            numeric = float(value)
            if not math.isfinite(numeric) or not (-180 <= numeric <= 180):
                raise serializers.ValidationError(
                    'Longitude must be between -180 and 180.'
                )
        return value

    def validate_accuracy_m(self, value):
        if value is not None:
            numeric = float(value)
            if not math.isfinite(numeric) or not (0.0 <= numeric <= 100000.0):
                raise serializers.ValidationError(
                    'Accuracy (in meters) must be between 0 and 100000.'
                )
        return value

    def validate(self, attrs):
        attrs = super().validate(attrs)
        instance = getattr(self, 'instance', None)
        lat = attrs['latitude'] if 'latitude' in attrs else getattr(instance, 'latitude', None)
        lng = attrs['longitude'] if 'longitude' in attrs else getattr(instance, 'longitude', None)

        if (lat is None) != (lng is None):
            raise serializers.ValidationError(
                'Both latitude and longitude must be provided together.'
            )

        if (
            lat is not None
            and lng is not None
            and float(lat) == 0.0
            and float(lng) == 0.0
        ):
            attrs['latitude'] = None
            attrs['longitude'] = None
            attrs['accuracy_m'] = None
            return attrs

        if lat is None and attrs.get('accuracy_m') is not None:
            raise serializers.ValidationError(
                'GPS accuracy cannot be stored without coordinates.'
            )

        return attrs

    def to_representation(self, instance):
        return normalize_legacy_zero_zero_output(super().to_representation(instance))


class HandoverSerializer(serializers.ModelSerializer):
    """One turn in the chain, as the public sees it."""

    holder = serializers.CharField(source='holder_name', read_only=True)
    step_label = serializers.CharField(source='get_step_display', read_only=True)
    position = serializers.CharField(source='user.position', read_only=True, default='')

    class Meta:
        model = Handover
        fields = [
            'id', 'step', 'step_label', 'source', 'holder', 'position', 'organization', 'note',
            'started_at', 'target_at', 'delay_reason', 'expected_on', 'reminder_count',
            'ended_at', 'outcome', 'repair_failed',
        ]


class IssueSerializer(IssueLocationValidationMixin, serializers.ModelSerializer):
    """Public issue representation. Viewer flags are annotated by the queryset."""

    category = CategoryReferenceField()
    category_slug = serializers.CharField(source='category.slug', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    category_color = serializers.CharField(source='category.color', read_only=True)
    reported_by_name = serializers.SerializerMethodField()
    assigned_to_name = serializers.SerializerMethodField()
    images = IssueImageSerializer(many=True, read_only=True)
    comments_count = serializers.IntegerField(source='comment_count', read_only=True)
    coordinates = serializers.ReadOnlyField()
    is_reporter = serializers.SerializerMethodField()
    is_supported = serializers.BooleanField(
        source='user_has_supported', read_only=True, default=False
    )
    is_subscribed = serializers.BooleanField(
        source='user_has_subscribed', read_only=True, default=False
    )
    has_official_reference = serializers.SerializerMethodField()
    with_now = serializers.SerializerMethodField()

    class Meta:
        model = Issue
        fields = [
            'id', 'tracking_code', 'title', 'description',
            'category', 'category_slug', 'category_name', 'category_color',
            'priority', 'status', 'before_photo', 'after_photo',
            'latitude', 'longitude', 'accuracy_m', 'coordinates', 'area', 'address',
            'reported_by_name', 'assigned_to', 'assigned_to_name',
            'sla_due_at', 'official_token', 'has_official_reference',
            'supporter_count', 'comments_count', 'tags', 'images', 'with_now',
            'is_reporter', 'is_supported', 'is_subscribed', 'is_hidden',
            'created_at', 'updated_at', 'resolved_at',
        ]
        read_only_fields = [
            'status', 'assigned_to', 'before_photo', 'after_photo', 'official_token',
            'sla_due_at', 'supporter_count', 'is_hidden', 'resolved_at',
        ]

    def _actor(self):
        if 'actor' not in self.context:
            request = self.context.get('request')
            self.context['actor'] = Actor.from_request(request) if request else Actor()
        return self.context['actor']

    def get_reported_by_name(self, obj):
        return _public_display_name(obj.reported_by)

    def get_assigned_to_name(self, obj):
        return obj.assigned_to.full_name if obj.assigned_to else None

    def get_is_reporter(self, obj):
        return self._actor().is_reporter_of(obj)

    def get_with_now(self, obj):
        """Whoever has it now, loaded in one query for the whole list."""
        steps = getattr(obj, 'open_steps', None)
        return HandoverSerializer(steps[0]).data if steps else None

    def get_has_official_reference(self, obj):
        return bool(obj.official_token)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # The city's complaint number could be used to act on the complaint, so
        # only the reporter and officials see it. Everyone sees that one exists.
        if not (data['is_reporter'] or is_official_or_admin(self._actor().user)):
            data['official_token'] = ''
        return data


class IssueDetailSerializer(IssueSerializer):
    """Adds the fix check, the chain and what the viewer may do next."""

    verification = serializers.SerializerMethodField()
    handovers = HandoverSerializer(many=True, read_only=True)
    queue = serializers.SerializerMethodField()
    actions = serializers.SerializerMethodField()
    reply_link_until = serializers.SerializerMethodField()

    class Meta(IssueSerializer.Meta):
        fields = IssueSerializer.Meta.fields + [
            'verification', 'handovers', 'queue', 'actions', 'reply_link_until']

    def get_verification(self, obj):
        return verification_state(obj, self._actor())

    @staticmethod
    def _step(obj):
        return next((step for step in obj.handovers.all() if step.ended_at is None), None)

    def get_queue(self, obj):
        step = self._step(obj)
        if step is None or not step.organization_id:
            return None
        return handovers.queue_position(obj, step.organization_id)

    def get_actions(self, obj):
        return allowed_actions(obj, self._actor(), self._step(obj))

    def get_reply_link_until(self, obj):
        """Until when the private link works. Only the reporter learns that there is one."""
        if not self._actor().is_reporter_of(obj):
            return None
        return ReplyLink.objects.filter(
            issue=obj, expires_at__gt=timezone.now()).values_list('expires_at', flat=True).first()


class NearbyIssueSerializer(IssueSerializer):
    """Issue serializer including distance_m for /api/issues/nearby/."""

    distance_m = serializers.FloatField(read_only=True)

    class Meta(IssueSerializer.Meta):
        fields = IssueSerializer.Meta.fields + ['distance_m']


class IssueCreateSerializer(IssueLocationValidationMixin, serializers.ModelSerializer):
    """Validates a new report from an account or a guest."""

    category = CategoryReferenceField()
    images = serializers.ListField(
        child=serializers.ImageField(),
        write_only=True,
        required=False,
        max_length=5,
    )
    # Made by the phone, which sends the same one again when it got no answer.
    submission_key = serializers.CharField(
        write_only=True, required=False, min_length=32, max_length=64)
    # Where each photo was taken, in the same order. Checked, never stored.
    photo_spot = serializers.ListField(
        child=serializers.CharField(max_length=80),
        write_only=True,
        required=False,
        max_length=5,
    )

    class Meta:
        model = Issue
        fields = [
            'title', 'description', 'category', 'priority',
            'latitude', 'longitude', 'accuracy_m', 'area', 'address',
            'tags', 'images', 'photo_spot', 'submission_key',
        ]
        extra_kwargs = {'description': {'max_length': 5000}}

    def validate_images(self, values):
        return [validate_uploaded_image(image, field_name='images') for image in values]

    def validate(self, attrs):
        attrs = super().validate(attrs)
        spots = attrs.pop('photo_spot', [])
        if attrs.get('images'):
            if attrs.get('latitude') is None:
                raise serializers.ValidationError('Put the pin on the place of the photo.')
            check_spots(
                len(attrs['images']), spots,
                latitude=attrs['latitude'], longitude=attrs['longitude'])
        return attrs

    def save_report(self):
        """Store the report. Returns ``(issue, guest_key)``."""
        return create_issue(
            reported_by=self.context['actor'].user, **self.validated_data
        )


class IssueTimelineSerializer(serializers.ModelSerializer):
    """Work log entry for the official's recent activity list."""

    issue_title = serializers.CharField(source='issue.title', read_only=True)
    user_name = serializers.SerializerMethodField()

    class Meta:
        model = IssueTimeline
        fields = ['id', 'issue', 'issue_title', 'event_type', 'description',
                  'user_name', 'created_at']

    def get_user_name(self, obj):
        return _public_display_name(obj.user)

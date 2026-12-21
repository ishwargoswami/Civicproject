"""DRF serializers for the issues core loop."""
import math
from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import (
    Issue,
    IssueCategory,
    IssueComment,
    IssueImage,
    IssueStatusHistory,
    IssueSubscription,
    IssueVerification,
    IssueVote,
)
from .services import (
    create_issue_with_history,
    resolve_category,
    validate_uploaded_image,
)

User = get_user_model()


def _public_display_name(user):
    """Return a non-PII display name (never email or phone)."""
    if not user:
        return None
    full_name = user.get_full_name().strip()
    if full_name:
        return full_name
    return getattr(user, 'username', None) or 'Citizen'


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
        if obj.replies.exists():
            return IssueCommentSerializer(obj.replies.all(), many=True).data
        return []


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
            'created_at',
        ]
        read_only_fields = fields

    def get_actor_name(self, obj):
        return _public_display_name(obj.actor) if obj.actor else 'System'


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


class IssueSerializer(IssueLocationValidationMixin, serializers.ModelSerializer):
    """Public/detail issue serializer with annotated supporter_count and no PII."""

    category = CategoryReferenceField()
    category_id = serializers.IntegerField(source='category.id', read_only=True)
    category_slug = serializers.CharField(source='category.slug', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    category_color = serializers.CharField(source='category.color', read_only=True)
    reported_by_name = serializers.SerializerMethodField()
    assigned_to_name = serializers.SerializerMethodField()
    images = IssueImageSerializer(many=True, read_only=True)
    comments_count = serializers.SerializerMethodField()
    supporter_count = serializers.SerializerMethodField()
    is_supported = serializers.SerializerMethodField()
    coordinates = serializers.ReadOnlyField()
    is_voted = serializers.SerializerMethodField()
    is_subscribed = serializers.SerializerMethodField()

    class Meta:
        model = Issue
        fields = [
            'id',
            'title',
            'description',
            'category',
            'category_id',
            'category_slug',
            'category_name',
            'category_color',
            'priority',
            'status',
            'before_photo',
            'after_photo',
            'latitude',
            'longitude',
            'accuracy_m',
            'coordinates',
            'area',
            'address',
            'reported_by',
            'reported_by_name',
            'assigned_to',
            'assigned_to_name',
            'sla_due_at',
            'official_token',
            'supporter_count',
            'is_supported',
            'votes',
            'views',
            'tags',
            'images',
            'comments_count',
            'is_voted',
            'is_subscribed',
            'created_at',
            'updated_at',
            'resolved_at',
        ]
        read_only_fields = [
            'reported_by',
            'sla_due_at',
            'supporter_count',
            'votes',
            'views',
            'resolved_at',
        ]

    def get_reported_by_name(self, obj):
        return _public_display_name(obj.reported_by)

    def get_assigned_to_name(self, obj):
        return _public_display_name(obj.assigned_to)

    def get_comments_count(self, obj):
        annotated = getattr(obj, 'annotated_comments_count', None)
        if annotated is not None:
            return annotated
        return obj.comments.count()

    def get_supporter_count(self, obj):
        annotated = getattr(obj, 'supporter_count', None)
        if annotated is not None:
            return annotated
        return obj.supports.count()

    def get_is_supported(self, obj):
        annotated = getattr(obj, 'user_has_supported', None)
        if annotated is not None:
            return bool(annotated)
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.supports.filter(user=request.user).exists()
        return False

    def get_is_voted(self, obj):
        annotated = getattr(obj, 'user_has_voted', None)
        if annotated is not None:
            return bool(annotated)
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return IssueVote.objects.filter(issue=obj, user=request.user).exists()
        return False

    def get_is_subscribed(self, obj):
        annotated = getattr(obj, 'user_has_subscribed', None)
        if annotated is not None:
            return bool(annotated)
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return IssueSubscription.objects.filter(
                issue=obj, user=request.user
            ).exists()
        return False

    def validate_before_photo(self, value):
        return validate_uploaded_image(value, field_name='before_photo')

    def validate_after_photo(self, value):
        return validate_uploaded_image(value, field_name='after_photo')


class NearbyIssueSerializer(IssueSerializer):
    """Issue serializer including distance_m for /api/issues/nearby/."""

    distance_m = serializers.FloatField(read_only=True)

    class Meta(IssueSerializer.Meta):
        fields = IssueSerializer.Meta.fields + ['distance_m']


class IssueCreateSerializer(IssueLocationValidationMixin, serializers.ModelSerializer):
    """Serializer for creating issues with validated photos, coordinates, and SLA."""

    category = CategoryReferenceField()
    before_photo = serializers.ImageField(required=False, allow_null=True)
    images = serializers.ListField(
        child=serializers.ImageField(),
        write_only=True,
        required=False,
        allow_empty=True,
    )
    address = serializers.CharField(required=False, allow_blank=True, default='')
    area = serializers.CharField(required=False, allow_blank=True, default='')

    class Meta:
        model = Issue
        fields = [
            'title',
            'description',
            'category',
            'priority',
            'latitude',
            'longitude',
            'accuracy_m',
            'area',
            'address',
            'before_photo',
            'tags',
            'images',
        ]

    def validate_before_photo(self, value):
        return validate_uploaded_image(value, field_name='before_photo')

    def validate_images(self, values):
        for image_file in values:
            validate_uploaded_image(image_file, field_name='images')
        return values

    def create(self, validated_data):
        images_data = validated_data.pop('images', [])
        return create_issue_with_history(
            reported_by=self.context['request'].user,
            images=images_data,
            **validated_data,
        )


class IssueVoteSerializer(serializers.ModelSerializer):
    """Serializer for legacy issue votes."""

    class Meta:
        model = IssueVote
        fields = ['id', 'user', 'created_at']
        read_only_fields = ['user']


class IssueSubscriptionSerializer(serializers.ModelSerializer):
    """Serializer for issue subscriptions."""

    class Meta:
        model = IssueSubscription
        fields = ['id', 'notify_comments', 'notify_status_changes', 'created_at']

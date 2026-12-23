"""DRF serializers for AI report suggestion, priority/escalation, and decision feedback endpoints."""
from __future__ import annotations

import math
from rest_framework import serializers


class ReportSuggestionRequestSerializer(serializers.Serializer):
    title = serializers.CharField(
        required=False,
        allow_blank=True,
        default='',
        max_length=200,
        error_messages={'max_length': 'Title must be 200 characters or fewer.'},
    )
    description = serializers.CharField(
        required=False,
        allow_blank=True,
        default='',
        max_length=4000,
        error_messages={'max_length': 'Description must be 4000 characters or fewer.'},
    )
    category = serializers.CharField(
        required=False,
        allow_blank=True,
        default='',
        max_length=64,
    )
    supporter_count = serializers.IntegerField(
        required=False,
        min_value=0,
        max_value=100000,
        default=0,
    )
    area = serializers.CharField(
        required=False,
        allow_blank=True,
        default='',
        max_length=300,
        error_messages={'max_length': 'Area must be 300 characters or fewer.'},
    )
    address = serializers.CharField(
        required=False,
        allow_blank=True,
        default='',
        max_length=500,
        error_messages={'max_length': 'Address must be 500 characters or fewer.'},
    )
    latitude = serializers.FloatField(required=False, allow_null=True, default=None)
    longitude = serializers.FloatField(required=False, allow_null=True, default=None)
    photo = serializers.FileField(required=False, allow_null=True)

    def validate_latitude(self, value):
        if value is not None and (not math.isfinite(value) or not (-90.0 <= value <= 90.0)):
            raise serializers.ValidationError('Latitude must be between -90 and 90.')
        return value

    def validate_longitude(self, value):
        if value is not None and (not math.isfinite(value) or not (-180.0 <= value <= 180.0)):
            raise serializers.ValidationError('Longitude must be between -180 and 180.')
        return value

    def validate(self, attrs):
        lat = attrs.get('latitude')
        lng = attrs.get('longitude')
        if (lat is None) != (lng is None):
            raise serializers.ValidationError(
                'Provide both latitude and longitude together when checking nearby duplicates.'
            )

        title = (attrs.get('title') or '').strip()
        description = (attrs.get('description') or '').strip()
        photo = attrs.get('photo')
        if not title and not description and not photo:
            raise serializers.ValidationError(
                'Enter a title/description or attach a photo to run AI suggestions.'
            )
        return attrs


class DecisionFeedbackSerializer(serializers.Serializer):
    accepted = serializers.BooleanField(required=True)


class EscalationDraftRequestSerializer(serializers.Serializer):
    language = serializers.ChoiceField(
        choices=('en', 'hi', 'gu'),
        required=False,
        default='en',
    )

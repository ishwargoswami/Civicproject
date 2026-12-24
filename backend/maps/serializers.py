from rest_framework import serializers

from issues.models import Issue


class IssueMapSerializer(serializers.ModelSerializer):
    """Only what a pin and its popup show, so a full map stays small."""

    category_name = serializers.CharField(source='category.name', read_only=True)
    category_color = serializers.CharField(source='category.color', read_only=True)

    class Meta:
        model = Issue
        fields = [
            'id', 'title', 'category_name', 'category_color', 'priority', 'status',
            'latitude', 'longitude', 'accuracy_m', 'area', 'address',
            'supporter_count', 'created_at',
        ]


class MapFilterSerializer(serializers.Serializer):
    north = serializers.FloatField(required=False, min_value=-90, max_value=90)
    south = serializers.FloatField(required=False, min_value=-90, max_value=90)
    east = serializers.FloatField(required=False, min_value=-180, max_value=180)
    west = serializers.FloatField(required=False, min_value=-180, max_value=180)
    issue_status = serializers.ListField(
        child=serializers.ChoiceField(choices=Issue.STATUS_CHOICES), required=False
    )
    issue_priority = serializers.ListField(
        child=serializers.ChoiceField(choices=Issue.PRIORITY_CHOICES), required=False
    )
    issue_categories = serializers.ListField(child=serializers.CharField(), required=False)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    search = serializers.CharField(required=False, max_length=200, allow_blank=True)

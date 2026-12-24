"""Issue pins for the map."""
from django.core.cache import cache
from django.db.models import Count, Q
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from issues.constants import OPEN_STATUSES
from issues.models import Issue

from .serializers import IssueMapSerializer, MapFilterSerializer

# More pins than this cannot be read on a screen, and would be slow on a phone.
MAX_PINS = 1000


def filter_pins(filters):
    queryset = Issue.objects.visible().located().select_related('category')
    if all(edge in filters for edge in ('north', 'south', 'east', 'west')):
        queryset = queryset.filter(
            latitude__range=(filters['south'], filters['north']),
            longitude__range=(filters['west'], filters['east']),
        )
    lookups = {
        'issue_status': 'status__in',
        'issue_priority': 'priority__in',
        'issue_categories': 'category__slug__in',
        'date_from': 'created_at__date__gte',
        'date_to': 'created_at__date__lte',
    }
    for name, lookup in lookups.items():
        if filters.get(name):
            queryset = queryset.filter(**{lookup: filters[name]})
    if filters.get('search'):
        term = filters['search']
        queryset = queryset.filter(
            Q(title__icontains=term) | Q(area__icontains=term) | Q(address__icontains=term)
        )
    return queryset.order_by('-created_at')


class MapDataView(APIView):
    """The newest pins that match. ``truncated`` tells the map to ask again with
    its bounds once the user zooms in."""

    permission_classes = [AllowAny]

    def get(self, request):
        return self._respond(request.query_params)

    def post(self, request):
        return self._respond(request.data)

    def _respond(self, params):
        serializer = MapFilterSerializer(data=params)
        serializer.is_valid(raise_exception=True)
        pins = list(filter_pins(serializer.validated_data)[:MAX_PINS + 1])
        return Response({
            'issues': IssueMapSerializer(pins[:MAX_PINS], many=True).data,
            'truncated': len(pins) > MAX_PINS,
        })


def _statistics():
    return Issue.objects.visible().located().aggregate(
        total_issues=Count('id'),
        open_issues=Count('id', filter=Q(status__in=OPEN_STATUSES)),
    )


class MapStatisticsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(cache.get_or_set('map-statistics', _statistics, 60))

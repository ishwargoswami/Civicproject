from django.db.models import Exists, OuterRef
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, serializers, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import JoinRequest, Organization
from core.permissions import IsPlatformAdmin
from core.throttles import JoinRequestThrottle

from . import joining


class JoinRequestSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source='get_kind_display', read_only=True)

    class Meta:
        model = JoinRequest
        fields = [
            'id', 'kind', 'kind_label', 'position', 'organization_name', 'proof',
            'area_name', 'area_latitude', 'area_longitude', 'area_radius_km',
            'status', 'note', 'created_at',
        ]
        read_only_fields = ['status', 'note', 'created_at']
        # Without an area somebody would be responsible for the whole country.
        extra_kwargs = {
            'area_name': {'required': True, 'allow_blank': False},
            'area_latitude': {'required': True, 'allow_null': False},
            'area_longitude': {'required': True, 'allow_null': False},
        }

    def validate(self, attrs):
        if attrs['kind'] in ('representative', 'officer'):
            if not attrs.get('position'):
                raise ValidationError({'position': 'Write your position.'})
            if len(attrs['organization_name']) > 100:
                raise ValidationError(
                    {'organization_name': 'Keep the name of the office under 100 characters.'})
        return attrs


class JoinRequestReviewSerializer(JoinRequestSerializer):
    """What an administrator needs to check somebody. Never public."""

    name = serializers.CharField(source='user.full_name', read_only=True)
    email = serializers.CharField(source='user.email', read_only=True)
    phone = serializers.CharField(source='user.phone_number', read_only=True)
    joins_existing = serializers.BooleanField(read_only=True)

    class Meta(JoinRequestSerializer.Meta):
        fields = JoinRequestSerializer.Meta.fields + ['name', 'email', 'phone', 'joins_existing']


class MyJoinRequestView(APIView):
    """GET the last request of the signed-in person, or null. POST a new one."""

    permission_classes = [permissions.IsAuthenticated]

    def get_throttles(self):
        return [JoinRequestThrottle()] if self.request.method == 'POST' else []

    def get(self, request):
        last = request.user.join_requests.first()
        return Response({'request': JoinRequestSerializer(last).data if last else None})

    def post(self, request):
        serializer = JoinRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        created = joining.ask_to_join(request.user, **serializer.validated_data)
        return Response(
            {'request': JoinRequestSerializer(created).data}, status=status.HTTP_201_CREATED)


class JoinRequestListView(generics.ListAPIView):
    """Everybody who waits for an answer, longest wait first."""

    serializer_class = JoinRequestReviewSerializer
    permission_classes = [IsPlatformAdmin]
    filter_backends = []

    def get_queryset(self):
        return JoinRequest.objects.filter(
            status='waiting', user__is_active=True
        ).select_related('user').annotate(
            joins_existing=Exists(
                Organization.objects.filter(name__iexact=OuterRef('organization_name'))),
        ).order_by('created_at', 'pk')


class JoinRequestDecisionView(APIView):
    permission_classes = [IsPlatformAdmin]

    def post(self, request, pk):
        get_object_or_404(JoinRequest, pk=pk)
        action = request.data.get('action')
        if action not in ('approve', 'reject'):
            raise ValidationError('Choose approve or reject.')
        decided = joining.decide(
            pk, admin=request.user, approve=action == 'approve', note=request.data.get('note'))
        return Response(JoinRequestSerializer(decided).data)

"""Views for the issues core loop."""
import math

from django.contrib.auth import get_user_model
from django.db.models import Count, Exists, F, OuterRef, Q
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, permissions, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from .constants import OPEN_STATUSES
from .models import (
    Issue,
    IssueCategory,
    IssueComment,
    IssueStatusHistory,
    IssueSubscription,
    IssueSupport,
    IssueTimeline,
    IssueVote,
)
from .serializers import (
    IssueCategorySerializer,
    IssueCommentSerializer,
    IssueCreateSerializer,
    IssueSerializer,
    IssueStatusHistorySerializer,
    IssueVerificationSerializer,
    NearbyIssueSerializer,
)
from .services import (
    find_nearby_issues,
    is_official_or_admin,
    resolve_category,
    support_issue,
    transition_issue_status,
    unsupport_issue,
    validate_uploaded_image,
    verify_issue_resolution,
)

User = get_user_model()


def _parse_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in ('true', '1', 'yes'):
            return True
        if lowered in ('false', '0', 'no'):
            return False
    return None


class IssueCategoryViewSet(ModelViewSet):
    """ViewSet for active canonical issue categories."""

    queryset = IssueCategory.objects.filter(is_active=True)
    serializer_class = IssueCategorySerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [permissions.IsAuthenticated(), permissions.IsAdminUser()]
        return super().get_permissions()


class IssueViewSet(ModelViewSet):
    """Core-loop ViewSet for civic issues."""

    queryset = Issue.objects.all()
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['priority', 'assigned_to']
    search_fields = ['title', 'description', 'address', 'area']
    ordering_fields = ['created_at', 'updated_at', 'votes', 'priority', 'sla_due_at']
    ordering = ['-created_at']

    def get_serializer_class(self):
        if self.action == 'create':
            return IssueCreateSerializer
        return IssueSerializer

    def _base_queryset(self):
        qs = (
            Issue.objects.select_related('category', 'reported_by', 'assigned_to')
            .prefetch_related('images')
            .annotate(
                supporter_count=Count('supports', distinct=True),
                annotated_comments_count=Count('comments', distinct=True),
            )
        )
        request = getattr(self, 'request', None)
        user = getattr(request, 'user', None)
        if user and user.is_authenticated:
            qs = qs.annotate(
                user_has_supported=Exists(
                    IssueSupport.objects.filter(issue=OuterRef('pk'), user=user)
                ),
                user_has_voted=Exists(
                    IssueVote.objects.filter(issue=OuterRef('pk'), user=user)
                ),
                user_has_subscribed=Exists(
                    IssueSubscription.objects.filter(issue=OuterRef('pk'), user=user)
                ),
            )
        return qs

    def get_queryset(self):
        queryset = self._base_queryset()

        category_param = self.request.query_params.get('category')
        if category_param and category_param != 'all':
            try:
                resolved = resolve_category(category_param)
                queryset = queryset.filter(category=resolved)
            except ValidationError:
                queryset = queryset.none()

        status_param = self.request.query_params.get('status')
        if status_param and status_param != 'all':
            if status_param == 'open':
                queryset = queryset.filter(status__in=OPEN_STATUSES)
            else:
                queryset = queryset.filter(status=status_param)

        area_param = self.request.query_params.get('area')
        if area_param:
            queryset = queryset.filter(
                Q(area__icontains=area_param) | Q(address__icontains=area_param)
            )

        lat = self.request.query_params.get('lat')
        lng = self.request.query_params.get('lng')
        radius = self.request.query_params.get('radius', '10')
        if lat and lng:
            try:
                lat_f = float(lat)
                lng_f = float(lng)
                radius_f = float(radius)
                lat_range = radius_f / 111.0
                cos_lat = max(abs(math.cos(math.radians(lat_f))), 0.01)
                lng_range = radius_f / (111.0 * cos_lat)
                queryset = queryset.filter(
                    latitude__range=[lat_f - lat_range, lat_f + lat_range],
                    longitude__range=[lng_f - lng_range, lng_f + lng_range],
                )
            except (ValueError, TypeError):
                pass

        return queryset

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        issue = serializer.save()
        refreshed = self._base_queryset().get(pk=issue.pk)
        out = IssueSerializer(refreshed, context={'request': request})
        return Response(out.data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        issue = self.get_object()
        user = self.request.user
        if not (user == issue.reported_by or is_official_or_admin(user)):
            raise PermissionDenied(
                'You do not have permission to update this issue.'
            )

        old_priority = issue.priority
        if not is_official_or_admin(user):
            # Citizens may edit their own description/location, but never status,
            # assignment, official reference token, after_photo, or SLA.
            for field in (
                'status',
                'assigned_to',
                'official_token',
                'after_photo',
                'sla_due_at',
            ):
                serializer.validated_data.pop(field, None)
            instance = serializer.save()
            if instance.priority != old_priority:
                IssueTimeline.objects.create(
                    issue=instance,
                    event_type='priority_changed',
                    description=f'Priority changed from {old_priority} to {instance.priority}',
                    user=user,
                    metadata={'old_priority': old_priority, 'new_priority': instance.priority},
                )
            return

        # Officials/admins: status changes must always pass through transition_issue_status
        # so IssueStatusHistory never gets bypassed.
        new_status = serializer.validated_data.pop('status', None)
        assigned_to = serializer.validated_data.pop('assigned_to', None)
        official_token = serializer.validated_data.pop('official_token', None)
        after_photo = serializer.validated_data.pop('after_photo', None)

        instance = serializer.save()
        if instance.priority != old_priority:
            IssueTimeline.objects.create(
                issue=instance,
                event_type='priority_changed',
                description=f'Priority changed from {old_priority} to {instance.priority}',
                user=user,
                metadata={'old_priority': old_priority, 'new_priority': instance.priority},
            )
        if new_status and new_status != instance.status:
            transition_issue_status(
                instance,
                to_status=new_status,
                actor=user,
                assigned_to=assigned_to,
                official_token=official_token,
                after_photo=after_photo,
            )
        else:
            changed = []
            if assigned_to is not None:
                instance.assigned_to = assigned_to
                changed.append('assigned_to')
            if official_token is not None:
                instance.official_token = official_token
                changed.append('official_token')
            if after_photo is not None:
                instance.after_photo = after_photo
                changed.append('after_photo')
            if changed:
                instance.save(update_fields=changed)

    def perform_destroy(self, instance):
        user = self.request.user
        if not (user == instance.reported_by or user.role == 'admin' or user.is_staff):
            raise PermissionDenied(
                'You do not have permission to delete this issue.'
            )
        instance.delete()

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        Issue.objects.filter(id=instance.id).update(views=F('views') + 1)
        instance.views += 1
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @action(
        detail=False,
        methods=['get'],
        permission_classes=[permissions.AllowAny],
    )
    def nearby(self, request):
        """Find open duplicate candidates in the same category within radius_m."""
        raw_lat = request.query_params.get('lat')
        raw_lng = request.query_params.get('lng')
        raw_cat = request.query_params.get('category')
        raw_radius = request.query_params.get('radius_m', '200')

        if raw_lat is None or raw_lng is None or raw_cat is None:
            return Response(
                {'detail': 'lat, lng, and category query parameters are required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            lat = float(raw_lat)
            lng = float(raw_lng)
        except (TypeError, ValueError):
            return Response(
                {'detail': 'lat and lng must be valid numbers.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
            return Response(
                {'detail': 'Latitude must be -90..90 and longitude must be -180..180.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            radius_m = float(raw_radius)
        except (TypeError, ValueError):
            return Response(
                {'detail': 'radius_m must be a positive number of meters.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not (0 < radius_m <= 50000):
            return Response(
                {'detail': 'radius_m must be between 1 and 50000 meters.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        category = resolve_category(raw_cat)
        matches = find_nearby_issues(
            lat=lat, lng=lng, category=category, radius_m=radius_m
        )

        page = self.paginate_queryset(matches)
        serializer = NearbyIssueSerializer(
            page if page is not None else matches,
            many=True,
            context={'request': request},
        )
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response({'count': len(matches), 'results': serializer.data})

    @action(
        detail=True,
        methods=['post', 'delete'],
        permission_classes=[permissions.IsAuthenticated],
    )
    def support(self, request, pk=None):
        """POST supports an issue (idempotent); DELETE removes own support."""
        issue = self.get_object()
        if request.method == 'DELETE':
            removed, supporter_count = unsupport_issue(issue, request.user)
            return Response(
                {
                    'supported': False,
                    'removed': removed,
                    'supporter_count': supporter_count,
                    'message': 'Support removed.' if removed else 'You were not supporting this issue.',
                },
                status=status.HTTP_200_OK,
            )

        created, supporter_count = support_issue(issue, request.user)
        return Response(
            {
                'supported': True,
                'created': created,
                'supporter_count': supporter_count,
                'message': 'Issue supported.' if created else 'You already support this issue.',
            },
            status=status.HTTP_200_OK,
        )

    @action(
        detail=True,
        methods=['post', 'delete'],
        permission_classes=[permissions.IsAuthenticated],
    )
    def unsupport(self, request, pk=None):
        """Remove only the current user's support from an issue."""
        issue = self.get_object()
        removed, supporter_count = unsupport_issue(issue, request.user)
        return Response(
            {
                'supported': False,
                'removed': removed,
                'supporter_count': supporter_count,
                'message': 'Support removed.' if removed else 'You were not supporting this issue.',
            },
            status=status.HTTP_200_OK,
        )

    @action(
        detail=True,
        methods=['get'],
        permission_classes=[permissions.AllowAny],
    )
    def timeline(self, request, pk=None):
        """Return status transition history ordered oldest -> newest."""
        issue = self.get_object()
        history = (
            IssueStatusHistory.objects.filter(issue=issue)
            .select_related('actor')
            .order_by('created_at', 'id')
        )
        serializer = IssueStatusHistorySerializer(history, many=True)
        return Response(serializer.data)

    @action(
        detail=True,
        methods=['post'],
        permission_classes=[permissions.IsAuthenticated],
    )
    def update_status(self, request, pk=None):
        """Official/admin-only status transition with optional token & after_photo."""
        issue = self.get_object()
        user = request.user

        if not is_official_or_admin(user):
            return Response(
                {'detail': 'Only officials or administrators can change issue status.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        new_status = request.data.get('status')
        if not new_status or new_status not in dict(Issue.STATUS_CHOICES):
            return Response(
                {
                    'detail': (
                        'Invalid status. Choose one of: '
                        + ', '.join(dict(Issue.STATUS_CHOICES).keys())
                        + '.'
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        after_photo = request.FILES.get('after_photo')
        if after_photo is not None:
            after_photo = validate_uploaded_image(after_photo, field_name='after_photo')

        assigned_to = None
        raw_assignee = request.data.get('assigned_to')
        if raw_assignee not in (None, ''):
            try:
                assigned_to = User.objects.get(
                    Q(role='admin')
                    | Q(is_staff=True)
                    | Q(is_superuser=True)
                    | Q(role='official', is_verified=True),
                    pk=raw_assignee,
                )
            except (User.DoesNotExist, ValueError, TypeError):
                return Response(
                    {'detail': 'Assignee must be a verified official or admin user.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        official_token = request.data.get('official_token')
        note = request.data.get('note', '')

        transition_issue_status(
            issue,
            to_status=new_status,
            actor=user,
            note=note,
            assigned_to=assigned_to,
            official_token=official_token,
            after_photo=after_photo,
        )

        refreshed = self._base_queryset().get(pk=issue.pk)
        return Response(
            {
                'message': 'Status updated successfully.',
                'status': refreshed.status,
                'issue': IssueSerializer(
                    refreshed, context={'request': request}
                ).data,
            },
            status=status.HTTP_200_OK,
        )

    @action(
        detail=True,
        methods=['post'],
        permission_classes=[permissions.IsAuthenticated],
    )
    def verify(self, request, pk=None):
        """Reporter or supporters verify whether a resolved issue is actually fixed."""
        issue = self.get_object()
        actually_fixed = _parse_bool(request.data.get('actually_fixed'))
        if actually_fixed is None:
            return Response(
                {
                    'detail': 'Please specify actually_fixed as true or false.'
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        photo = request.FILES.get('photo')
        note = request.data.get('note', '')

        verification = verify_issue_resolution(
            issue,
            user=request.user,
            actually_fixed=actually_fixed,
            photo=photo,
            note=note,
        )

        refreshed = self._base_queryset().get(pk=issue.pk)
        return Response(
            {
                'message': (
                    'Fix confirmed; issue closed.'
                    if refreshed.status == 'closed'
                    else 'Issue reopened for follow-up.'
                    if refreshed.status == 'reopened'
                    else 'Verification recorded; waiting for reporter confirmation to close.'
                ),
                'status': refreshed.status,
                'verification': IssueVerificationSerializer(verification).data,
                'issue': IssueSerializer(
                    refreshed, context={'request': request}
                ).data,
            },
            status=status.HTTP_200_OK,
        )

    @action(
        detail=True,
        methods=['post'],
        permission_classes=[permissions.IsAuthenticated],
    )
    def vote(self, request, pk=None):
        """Legacy vote toggle endpoint (kept for existing frontend UI)."""
        issue = self.get_object()
        user = request.user
        vote, created = IssueVote.objects.get_or_create(issue=issue, user=user)

        if created:
            Issue.objects.filter(id=issue.id).update(votes=F('votes') + 1)
            IssueTimeline.objects.create(
                issue=issue,
                event_type='comment_added',
                description=f'{user.get_full_name()} voted for this issue',
                user=user,
            )
            issue.refresh_from_db(fields=['votes'])
            return Response({'message': 'Vote added', 'votes': issue.votes})

        vote.delete()
        Issue.objects.filter(id=issue.id).update(votes=F('votes') - 1)
        issue.refresh_from_db(fields=['votes'])
        return Response({'message': 'Vote removed', 'votes': max(0, issue.votes)})

    @action(
        detail=True,
        methods=['post'],
        permission_classes=[permissions.IsAuthenticated],
    )
    def subscribe(self, request, pk=None):
        """Subscribe/unsubscribe to issue updates."""
        issue = self.get_object()
        subscription, created = IssueSubscription.objects.get_or_create(
            issue=issue,
            user=request.user,
            defaults={'notify_comments': True, 'notify_status_changes': True},
        )
        if created:
            return Response({'message': 'Subscribed to issue updates'})
        subscription.delete()
        return Response({'message': 'Unsubscribed from issue updates'})

    @action(detail=True, methods=['get'])
    def comments(self, request, pk=None):
        """Get approved top-level comments for an issue."""
        issue = self.get_object()
        comments = (
            IssueComment.objects.filter(issue=issue, parent=None, is_approved=True)
            .select_related('user')
            .order_by('created_at')
        )
        serializer = IssueCommentSerializer(comments, many=True)
        return Response(serializer.data)

    @action(
        detail=True,
        methods=['post'],
        permission_classes=[permissions.IsAuthenticated],
    )
    def add_comment(self, request, pk=None):
        """Add a comment to an issue."""
        issue = self.get_object()
        serializer = IssueCommentSerializer(data=request.data)
        if serializer.is_valid():
            comment = serializer.save(issue=issue, user=request.user)
            IssueTimeline.objects.create(
                issue=issue,
                event_type='comment_added',
                description=f'{request.user.get_full_name()} added a comment',
                user=request.user,
            )
            return Response(
                IssueCommentSerializer(comment).data,
                status=status.HTTP_201_CREATED,
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def issue_stats(request):
    """Get public issue statistics."""
    stats = {
        'total_issues': Issue.objects.count(),
        'open_issues': Issue.objects.filter(status__in=OPEN_STATUSES).count(),
        'in_progress_issues': Issue.objects.filter(status='in_progress').count(),
        'resolved_issues': Issue.objects.filter(
            status__in=['resolved', 'closed']
        ).count(),
        'issues_by_category': list(
            Issue.objects.values('category__name', 'category__slug', 'category__color')
            .annotate(count=Count('id'))
            .order_by('-count')
        ),
        'issues_by_priority': list(
            Issue.objects.values('priority')
            .annotate(count=Count('id'))
            .order_by('-count')
        ),
    }
    return Response(stats)

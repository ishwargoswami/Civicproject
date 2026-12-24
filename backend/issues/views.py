"""HTTP layer for issues. Rules and side effects live in services.py."""
import math

from django.core.cache import cache
from django.db.models import (
    Avg,
    Count,
    DurationField,
    Exists,
    ExpressionWrapper,
    F,
    OuterRef,
    Prefetch,
    Q,
)
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, permissions, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from accounts.models import User
from core.permissions import is_official_or_admin, is_platform_admin
from core.throttles import CommentThrottle, IssueReportThrottle

from . import notify, services
from .categories import resolve_category
from .constants import MAX_NEARBY_RADIUS_M, OPEN_STATUSES
from .geo import bounding_box
from .identity import Actor
from .models import (
    Issue,
    IssueCategory,
    IssueComment,
    IssueSubscription,
    IssueSupport,
)
from .serializers import (
    IssueCategorySerializer,
    IssueCommentSerializer,
    IssueCreateSerializer,
    IssueDetailSerializer,
    IssueSerializer,
    IssueStatusHistorySerializer,
    IssueVerificationSerializer,
    NearbyIssueSerializer,
)
from .uploads import validate_uploaded_image

STATS_CACHE_SECONDS = 60


def _parse_bool(value):
    text = str(value).strip().lower()
    if text in ('true', '1', 'yes'):
        return True
    if text in ('false', '0', 'no'):
        return False
    return None


def _parse_point(params):
    """Read lat/lng from query parameters or raise a 400."""
    try:
        lat, lng = float(params['lat']), float(params['lng'])
    except (KeyError, TypeError, ValueError):
        raise ValidationError({'detail': 'lat and lng must be valid numbers.'})
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise ValidationError(
            {'detail': 'Latitude must be -90..90 and longitude must be -180..180.'}
        )
    return lat, lng


def _parse_radius(raw, *, maximum):
    try:
        radius = float(raw)
    except (TypeError, ValueError):
        radius = math.nan
    if not 0 < radius <= maximum:
        raise ValidationError({'detail': f'The radius must be between 1 and {maximum:g}.'})
    return radius


def find_official(user_id):
    """Someone an issue may be assigned to, or raise a 400."""
    official = None
    if str(user_id).isdigit():
        official = User.objects.filter(pk=user_id, is_active=True).first()
    if not is_official_or_admin(official):
        raise ValidationError({'detail': 'Assignee must be a verified official or admin user.'})
    return official


def issues_for(user):
    """Issues this viewer may see, with everything the serializer needs."""
    queryset = Issue.objects.select_related(
        'category', 'reported_by', 'assigned_to'
    ).prefetch_related('images')
    if user is None:
        return queryset.visible()
    if not is_platform_admin(user):
        queryset = queryset.filter(Q(is_hidden=False) | Q(reported_by=user))
    mine = {'issue': OuterRef('pk'), 'user': user}
    return queryset.annotate(
        user_has_supported=Exists(IssueSupport.objects.filter(**mine)),
        user_has_subscribed=Exists(IssueSubscription.objects.filter(**mine)),
    )


class IssueCategoryViewSet(ModelViewSet):
    """ViewSet for active canonical issue categories."""

    queryset = IssueCategory.objects.filter(is_active=True)
    serializer_class = IssueCategorySerializer

    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.AllowAny()]
        return [permissions.IsAdminUser()]


class IssueViewSet(ModelViewSet):
    """Reading and reporting are open to everyone; the rest needs an account
    or, for a guest's own report, the report key."""

    queryset = Issue.objects.all()
    serializer_class = IssueSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['priority', 'assigned_to']
    search_fields = ['title', 'description', 'address', 'area', '=tracking_code']
    ordering_fields = ['created_at', 'updated_at', 'supporter_count', 'sla_due_at']
    ordering = ['-created_at']

    # Actions that guests may call; each one checks the report key itself.
    GUEST_ACTIONS = {'create', 'verify', 'official_reference'}

    @property
    def actor(self):
        if not hasattr(self, '_actor'):
            self._actor = Actor.from_request(self.request)
        return self._actor

    def get_permissions(self):
        if self.action in self.GUEST_ACTIONS:
            return [permissions.AllowAny()]
        return super().get_permissions()

    def get_throttles(self):
        if self.action == 'create':
            return [IssueReportThrottle()]
        if self.action == 'add_comment':
            return [CommentThrottle()]
        return []

    def get_serializer_class(self):
        if self.action == 'create':
            return IssueCreateSerializer
        if self.action == 'list':
            return IssueSerializer
        return IssueDetailSerializer

    def get_serializer_context(self):
        return {**super().get_serializer_context(), 'actor': self.actor}

    def get_queryset(self):
        queryset = issues_for(self.actor.user)
        params = self.request.query_params
        if self.action != 'list':
            return queryset

        if params.get('mine') == 'true':
            queryset = queryset.filter(reported_by=self.actor.user) if self.actor.user \
                else queryset.none()

        category = params.get('category')
        if category and category != 'all':
            try:
                queryset = queryset.filter(category=resolve_category(category))
            except ValidationError:
                return queryset.none()

        wanted = params.get('status')
        if wanted == 'open':
            queryset = queryset.open()
        elif wanted and wanted != 'all':
            queryset = queryset.filter(status=wanted)

        area = params.get('area')
        if area:
            queryset = queryset.filter(Q(area__icontains=area) | Q(address__icontains=area))

        if params.get('lat') and params.get('lng'):
            lat, lng = _parse_point(params)
            radius_km = _parse_radius(params.get('radius', '10'), maximum=100)
            queryset = queryset.filter(**bounding_box(lat, lng, radius_km * 1000))
        return queryset

    def _detail(self, issue):
        """Re-read the issue so the response shows what was actually stored."""
        fresh = issues_for(self.actor.user).get(pk=issue.pk)
        return IssueDetailSerializer(fresh, context=self.get_serializer_context()).data

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        issue, guest_key = serializer.save_report()
        data = self._detail(issue)
        if guest_key:
            data.update(guest_key=guest_key, is_reporter=True)
        return Response(data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        issue, user = serializer.instance, self.request.user
        if not (self.actor.is_reporter_of(issue) or is_official_or_admin(user)):
            raise PermissionDenied('You do not have permission to update this issue.')
        # Status, assignment and proof photos only change through their actions.
        priority = serializer.validated_data.pop('priority', None)
        serializer.save()
        if priority:
            services.change_priority(issue, priority=priority, actor=user)

    def perform_destroy(self, instance):
        if not (self.actor.is_reporter_of(instance) or is_platform_admin(self.request.user)):
            raise PermissionDenied('You do not have permission to delete this issue.')
        instance.delete()

    @action(detail=False, methods=['get'], url_path=r'track/(?P<code>[A-Za-z0-9-]+)')
    def track(self, request, code=None):
        """Look a report up by the code its reporter was given."""
        issue = get_object_or_404(issues_for(self.actor.user), tracking_code=code.upper())
        return Response(self._detail(issue))

    @action(detail=False, methods=['get'])
    def nearby(self, request):
        """Find open duplicate candidates in the same category within radius_m."""
        lat, lng = _parse_point(request.query_params)
        radius_m = _parse_radius(
            request.query_params.get('radius_m', '200'), maximum=MAX_NEARBY_RADIUS_M
        )
        matches = services.find_nearby_issues(
            lat=lat, lng=lng, radius_m=radius_m,
            category=resolve_category(request.query_params.get('category')),
        )
        page = self.paginate_queryset(matches)
        serializer = NearbyIssueSerializer(
            page, many=True, context=self.get_serializer_context()
        )
        return self.get_paginated_response(serializer.data)

    @action(detail=True, methods=['post', 'delete'])
    def support(self, request, pk=None):
        """POST backs an issue (idempotent); DELETE withdraws own support."""
        if request.method == 'DELETE':
            return self.unsupport(request, pk)
        created, total = services.support_issue(self.get_object(), request.user)
        return Response({
            'supported': True,
            'created': created,
            'supporter_count': total,
            'message': 'Issue supported.' if created else 'You already support this issue.',
        })

    @action(detail=True, methods=['post', 'delete'])
    def unsupport(self, request, pk=None):
        removed, total = services.unsupport_issue(self.get_object(), request.user)
        return Response({
            'supported': False,
            'removed': removed,
            'supporter_count': total,
            'message': 'Support removed.' if removed
            else 'You were not supporting this issue.',
        })

    @action(detail=True, methods=['get'])
    def timeline(self, request, pk=None):
        """Status history, oldest first."""
        history = self.get_object().status_history.select_related('actor')
        return Response(IssueStatusHistorySerializer(history, many=True).data)

    @action(detail=True, methods=['get'])
    def verifications(self, request, pk=None):
        """Citizen answers to "is it really fixed?", newest first."""
        checks = self.get_object().verifications.select_related('user')[:50]
        return Response(IssueVerificationSerializer(
            checks, many=True, context=self.get_serializer_context()
        ).data)

    @action(detail=True, methods=['post'])
    def update_status(self, request, pk=None):
        """Official/admin status change with optional note, reference and photo."""
        issue = self.get_object()
        if not is_official_or_admin(request.user):
            raise PermissionDenied('Only officials or administrators can change issue status.')
        assignee = request.data.get('assigned_to')
        services.change_status_as_official(
            issue,
            user=request.user,
            to_status=request.data.get('status'),
            note=request.data.get('note', ''),
            assigned_to=find_official(assignee) if assignee not in (None, '') else None,
            official_token=request.data.get('official_token'),
            after_photo=validate_uploaded_image(
                request.FILES.get('after_photo'), field_name='after_photo'
            ),
        )
        data = self._detail(issue)
        return Response({
            'message': 'Status updated successfully.', 'status': data['status'], 'issue': data,
        })

    @action(detail=True, methods=['post'])
    def verify(self, request, pk=None):
        """Reporter or supporters answer whether a resolved issue is fixed."""
        issue = self.get_object()
        actually_fixed = _parse_bool(request.data.get('actually_fixed'))
        if actually_fixed is None:
            raise ValidationError({'detail': 'Please specify actually_fixed as true or false.'})
        verification = services.verify_issue_resolution(
            issue,
            actor=self.actor,
            actually_fixed=actually_fixed,
            photo=request.FILES.get('photo'),
            note=request.data.get('note', ''),
        )
        data = self._detail(issue)
        return Response({
            'message': {
                'closed': 'Fix confirmed; issue closed.',
                'reopened': 'Issue reopened for follow-up.',
            }.get(
                data['status'],
                'Verification recorded; waiting for reporter confirmation to close.',
            ),
            'status': data['status'],
            'verification': IssueVerificationSerializer(
                verification, context=self.get_serializer_context()
            ).data,
            'issue': data,
        })

    @action(detail=True, methods=['post'], url_path='official-reference')
    def official_reference(self, request, pk=None):
        """The reporter or an official records the city's complaint number."""
        issue = self.get_object()
        if not (self.actor.is_reporter_of(issue) or is_official_or_admin(self.actor.user)):
            raise PermissionDenied('Only the reporter or an official can add this number.')
        services.set_official_reference(
            issue, reference=request.data.get('official_token'), actor_user=self.actor.user
        )
        return Response(self._detail(issue))

    @action(detail=True, methods=['post'])
    def claim(self, request, pk=None):
        """Attach a guest report to the signed-in account."""
        issue = self.get_object()
        services.claim_guest_issue(issue, actor=self.actor)
        return Response(self._detail(issue))

    @action(detail=True, methods=['post'])
    def subscribe(self, request, pk=None):
        """Follow or unfollow updates without supporting the issue."""
        subscription, created = IssueSubscription.objects.get_or_create(
            issue=self.get_object(), user=request.user
        )
        if not created:
            subscription.delete()
        return Response({'subscribed': created})

    @action(detail=True, methods=['get'])
    def comments(self, request, pk=None):
        """Approved comments, without those written by people the viewer blocked."""
        visible = IssueComment.objects.filter(is_approved=True).select_related('user')
        if self.actor.user:
            visible = visible.exclude(user__blocked_by__blocker=self.actor.user)
        comments = visible.filter(issue=self.get_object(), parent=None).prefetch_related(
            Prefetch('replies', queryset=visible, to_attr='visible_replies')
        )
        page = self.paginate_queryset(comments.order_by('created_at'))
        return self.get_paginated_response(
            IssueCommentSerializer(page, many=True, context=self.get_serializer_context()).data
        )

    @action(detail=True, methods=['post'])
    def add_comment(self, request, pk=None):
        issue = self.get_object()
        serializer = IssueCommentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        parent = serializer.validated_data.get('parent')
        if parent and (parent.issue_id != issue.pk or parent.parent_id):
            raise ValidationError({'parent': 'Reply to a top-level comment on this issue.'})
        comment = serializer.save(issue=issue, user=request.user)
        notify.comment_added(comment)
        return Response(
            IssueCommentSerializer(comment, context=self.get_serializer_context()).data,
            status=status.HTTP_201_CREATED,
        )


def compute_public_stats():
    """City-wide totals. "Confirmed" means a citizen checked the fix."""
    visible = Issue.objects.visible()
    totals = visible.aggregate(
        total_issues=Count('id'),
        open_issues=Count('id', filter=Q(status__in=OPEN_STATUSES)),
        in_progress_issues=Count('id', filter=Q(status='in_progress')),
        resolved_issues=Count('id', filter=Q(status__in=['resolved', 'closed'])),
        average_fix=Avg(
            ExpressionWrapper(F('resolved_at') - F('created_at'), output_field=DurationField()),
            filter=Q(resolved_at__isnull=False),
        ),
    )
    average = totals.pop('average_fix')
    return {
        **totals,
        'confirmed_fixes': visible.filter(
            status='closed', verifications__actually_fixed=True
        ).distinct().count(),
        'average_days_to_fix': round(average.total_seconds() / 86400, 1) if average else None,
        'issues_by_category': list(
            visible.values('category__name', 'category__slug', 'category__color')
            .annotate(count=Count('id')).order_by('-count')
        ),
        'issues_by_priority': list(
            visible.values('priority').annotate(count=Count('id')).order_by('-count')
        ),
    }


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def issue_stats(request):
    """Public statistics, computed at most once a minute."""
    return Response(
        cache.get_or_set('issue-stats', compute_public_stats, STATS_CACHE_SECONDS)
    )

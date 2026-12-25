"""HTTP layer for issues. Rules and side effects live in services.py."""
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
from django.utils.dateparse import parse_date
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, permissions, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from accounts.models import Organization, User
from core.permissions import is_official_or_admin, is_platform_admin
from core.throttles import CommentThrottle, IssueReportThrottle, LinkReplyThrottle

from . import handovers, notify, records, reply_links, services, workflow
from .area import (
    area_filters,
    parse_area,
    parse_point,
    parse_radius,
    suggest_radius,
)
from .categories import resolve_category
from .constants import MAX_NEARBY_RADIUS_M, OPEN_STATUSES
from .identity import Actor
from .models import (
    Handover,
    Issue,
    IssueCategory,
    IssueComment,
    IssueSubscription,
    IssueSupport,
)
from .photo_spot import photo_at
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

STATS_CACHE_SECONDS = 60


def _parse_bool(value):
    text = str(value).strip().lower()
    if text in ('true', '1', 'yes'):
        return True
    if text in ('false', '0', 'no'):
        return False
    return None


def _parse_date(value):
    try:
        return parse_date(str(value or ''))
    except ValueError:
        return None


def find_official(user_id):
    """Someone an issue may be assigned to, or raise a 400."""
    official = None
    if str(user_id).isdigit():
        official = User.objects.filter(pk=user_id, is_active=True).first()
    if not is_official_or_admin(official):
        raise ValidationError({'detail': 'Assignee must be a verified official or admin user.'})
    return official


def find_organization(organization_id):
    organization = None
    if str(organization_id).isdigit():
        organization = Organization.objects.filter(
            pk=organization_id, is_active=True).first()
    if organization is None:
        raise ValidationError({'detail': 'Choose an active organisation.'})
    return organization


DETAIL_STEPS = Prefetch(
    'handovers', queryset=Handover.objects.select_related('user', 'organization')
)


def issues_for(user):
    """Issues this viewer may see, with everything the serializer needs."""
    queryset = Issue.objects.select_related(
        'category', 'reported_by', 'assigned_to'
    ).prefetch_related(
        'images',
        Prefetch(
            'handovers', to_attr='open_steps',
            queryset=Handover.objects.filter(ended_at=None).select_related(
                'user', 'organization'),
        ),
    )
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
    GUEST_ACTIONS = {
        'create', 'verify', 'official_reference', 'record_step', 'fixed', 'reply_link',
    }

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
            return queryset.prefetch_related(DETAIL_STEPS)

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

        organization = params.get('organization', '')
        if organization.isdigit():
            queryset = handovers.held_by_organization(queryset, int(organization))
        return queryset.filter(**area_filters(parse_area(params)))

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        # A public work queue is read in the order the work should be done.
        if self.action == 'list' and self.request.query_params.get('organization') \
                and not self.request.query_params.get('ordering'):
            queryset = handovers.in_queue_order(queryset)
        return queryset

    def _detail(self, issue):
        """Re-read the issue so the response shows what was actually stored."""
        fresh = issues_for(self.actor.user).prefetch_related(DETAIL_STEPS).get(pk=issue.pk)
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
        if (
            priority and issue.assigned_to_id not in (None, user.pk)
            and not self.actor.is_reporter_of(issue) and not is_platform_admin(user)
        ):
            raise PermissionDenied('Another official is responsible for this issue.')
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
        lat, lng = parse_point(request.query_params)
        radius_m = parse_radius(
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
        workflow.change_status(
            issue,
            user=request.user,
            to_status=request.data.get('status'),
            note=request.data.get('note', ''),
            assigned_to=find_official(assignee) if assignee not in (None, '') else None,
            official_token=request.data.get('official_token'),
            after_photo=photo_at(issue, request, 'after_photo'),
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
            photo=photo_at(issue, request),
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

    def _moved(self, issue):
        """A handover may take the issue out of the caller's own lists, never out of
        sight, so answer with the issue as it is now."""
        return Response(self._detail(issue))

    @action(detail=True, methods=['post'])
    def forward(self, request, pk=None):
        """Pass the issue to another official, or give the work to an organisation."""
        issue, note = self.get_object(), request.data.get('note')
        organization = request.data.get('organization')
        if organization:
            workflow.give_to_organization(
                issue, user=request.user, note=note, priority=request.data.get('priority'),
                organization=find_organization(organization),
            )
        else:
            workflow.forward_to_official(
                issue, user=request.user, note=note,
                official=find_official(request.data.get('official')),
            )
        return self._moved(issue)

    @action(detail=True, methods=['post'])
    def start(self, request, pk=None):
        issue = self.get_object()
        workflow.start_work(issue, user=request.user, note=request.data.get('note'))
        return self._moved(issue)

    @action(detail=True, methods=['post'])
    def finish(self, request, pk=None):
        issue = self.get_object()
        workflow.finish_work(
            issue, user=request.user, photo=photo_at(issue, request),
            note=request.data.get('note'))
        return self._moved(issue)

    @action(detail=True, methods=['post'], url_path='send-back')
    def send_back(self, request, pk=None):
        issue = self.get_object()
        workflow.send_back(issue, user=request.user, note=request.data.get('note'))
        return self._moved(issue)

    @action(detail=True, methods=['post'])
    def delay(self, request, pk=None):
        issue = self.get_object()
        workflow.explain_delay(
            issue, user=request.user, reason=request.data.get('note'),
            expected_on=_parse_date(request.data.get('expected_on')),
        )
        return self._moved(issue)

    @action(detail=True, methods=['post'])
    def remind(self, request, pk=None):
        issue = self.get_object()
        workflow.remind(issue, user=request.user)
        return self._moved(issue)

    @action(detail=True, methods=['post'], url_path='record-step')
    def record_step(self, request, pk=None):
        """The reporter notes which office they have told outside the app."""
        issue = self.get_object()
        workflow.record_by_reporter(
            issue, actor=self.actor, step=request.data.get('step'),
            told_on=_parse_date(request.data.get('told_on')), note=request.data.get('note'),
        )
        return self._moved(issue)

    @action(detail=True, methods=['post'])
    def fixed(self, request, pk=None):
        """The reporter closes their report because the problem is gone."""
        issue = self.get_object()
        workflow.mark_fixed_by_reporter(
            issue, actor=self.actor, photo=photo_at(issue, request),
            note=request.data.get('note'),
        )
        return self._moved(issue)

    @action(detail=True, methods=['post', 'delete'], url_path='reply-link')
    def reply_link(self, request, pk=None):
        """POST makes the private link and shows its key once; DELETE cancels it."""
        issue = self.get_object()
        if request.method == 'DELETE':
            reply_links.cancel_link(issue, actor=self.actor)
            return Response(status=status.HTTP_204_NO_CONTENT)
        key, link = reply_links.create_link(issue, actor=self.actor)
        return Response(
            {'key': key, 'expires_at': link.expires_at}, status=status.HTTP_201_CREATED)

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


class LinkReplyView(APIView):
    """One report, for whoever got its private link. The key travels in a header,
    so it never ends up in a server log."""

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get_throttles(self):
        return [LinkReplyThrottle()] if self.request.method == 'POST' else []

    @staticmethod
    def _answer(issue):
        seen = issues_for(None).get(pk=issue.pk)
        return Response({
            'issue': IssueSerializer(seen, context={'actor': Actor()}).data,
            'answers': reply_links.possible_answers(issue),
        })

    def get(self, request):
        return self._answer(
            reply_links.find_issue(request.headers.get(reply_links.REPLY_KEY_HEADER)))

    def post(self, request):
        key = request.headers.get(reply_links.REPLY_KEY_HEADER)
        return self._answer(reply_links.give_answer(
            key, answer=request.data.get('answer'), note=request.data.get('note'),
            photo=photo_at(reply_links.find_issue(key), request),
        ))


def compute_public_stats(area=None):
    """Totals for one area, or for everywhere. "Confirmed" means a citizen checked."""
    visible = Issue.objects.visible().filter(**area_filters(area))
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


def _cached(name, area, compute):
    """Public numbers are computed at most once a minute for each area."""
    key = f'{name}:{"all" if area is None else "{}:{}:{:g}".format(*area)}'
    return Response(cache.get_or_set(key, lambda: compute(area), STATS_CACHE_SECONDS))


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def issue_stats(request):
    return _cached('issue-stats', parse_area(request.query_params), compute_public_stats)


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def track_records(request):
    """How long each step, person and organisation keeps issues."""
    return _cached('track-records', parse_area(request.query_params), records.track_record)


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def around(request):
    """How far "your area" has to reach to show something."""
    lat, lng = parse_point(request.query_params)
    return _cached(
        'around', (round(lat, 2), round(lng, 2), 0),
        lambda area: suggest_radius(Issue.objects.visible(), area[0], area[1]),
    )

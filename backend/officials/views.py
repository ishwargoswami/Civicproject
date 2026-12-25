"""Work queue for verified officials and admins."""
from django.db.models import (
    Avg,
    Count,
    DurationField,
    ExpressionWrapper,
    F,
    Q,
)
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Organization, User
from core.permissions import IsContractor, IsOfficialOrAdmin, is_platform_admin
from issues import handovers, services, workflow
from issues.area import area_filters, service_area, serving
from issues.handovers import PRIORITY_ORDER
from issues.models import Issue, IssueTimeline
from issues.serializers import IssueSerializer, IssueTimelineSerializer
from issues.views import find_official, issues_for

class DashboardStatsView(APIView):
    """Numbers for the signed-in official, all measured from their issues."""

    permission_classes = [IsOfficialOrAdmin]

    def get(self, request):
        now = timezone.now()
        mine = Issue.objects.visible().filter(assigned_to=request.user)
        waiting = Q(status__in=['reported', 'assigned', 'reopened'])
        unfinished = waiting | Q(status='in_progress')
        stats = mine.aggregate(
            total=Count('id'),
            waiting=Count('id', filter=waiting),
            in_progress=Count('id', filter=Q(status='in_progress')),
            awaiting_confirmation=Count('id', filter=Q(status='resolved')),
            closed=Count('id', filter=Q(status='closed')),
            overdue=Count('id', filter=unfinished & Q(sla_due_at__lt=now)),
            average_fix=Avg(
                ExpressionWrapper(
                    F('resolved_at') - F('created_at'), output_field=DurationField()
                ),
                filter=Q(resolved_at__isnull=False),
            ),
        )
        average = stats.pop('average_fix')
        return Response({
            **stats,
            'average_days_to_fix': round(average.total_seconds() / 86400, 1) if average else None,
            'unassigned': Issue.objects.visible().open().filter(
                assigned_to=None, **area_filters(service_area(request.user))
            ).count(),
            'area_name': request.user.area_name,
            'department_name': request.user.department_name,
            'position': request.user.position,
        })


class QueueView(generics.ListAPIView):
    """Issues to work on: most urgent first, then the earliest deadline, then the first report."""

    serializer_class = IssueSerializer
    permission_classes = [IsOfficialOrAdmin]
    filterset_fields = ['priority', 'status', 'category__slug']
    search_fields = ['title', 'area', 'address', '=tracking_code']
    ordering_fields = []

    def get_queryset(self):
        return issues_for(self.request.user).filter(is_hidden=False).order_by(
            PRIORITY_ORDER, F('sla_due_at').asc(nulls_last=True), 'created_at', 'pk'
        )


class AssignedIssuesView(QueueView):
    def get_queryset(self):
        return super().get_queryset().filter(assigned_to=self.request.user)


class UnassignedIssuesView(QueueView):
    def get_queryset(self):
        """Only the part of the map this official is responsible for."""
        return super().get_queryset().open().filter(
            assigned_to=None, **area_filters(service_area(self.request.user))
        )


class ContractorQueueView(QueueView):
    """The organisation's jobs, in the order the public sees them."""

    permission_classes = [IsContractor]

    def get_queryset(self):
        return handovers.in_queue_order(handovers.held_by_organization(
            issues_for(self.request.user).filter(is_hidden=False),
            self.request.user.organization_id,
        ))


class HandoverOptionsView(APIView):
    """Who serves the place of an issue, for the "pass it on" form."""

    permission_classes = [IsOfficialOrAdmin]
    LIMIT = 50

    def get(self, request, issue_id):
        issue = get_object_or_404(Issue.objects.visible(), pk=issue_id)
        officials = serving(
            User.objects.filter(role='official', is_verified=True, is_active=True), issue
        ).exclude(pk=request.user.pk).order_by('first_name', 'pk')[:self.LIMIT]
        organizations = serving(
            Organization.objects.filter(is_active=True), issue
        ).order_by('name')[:self.LIMIT]
        return Response({
            'officials': [{
                'id': person.pk, 'name': person.full_name,
                'detail': person.position or person.get_office_display(),
            } for person in officials],
            'organizations': [{
                'id': item.pk, 'name': item.name, 'detail': item.get_kind_display(),
            } for item in organizations],
        })


class RecentActivityView(generics.ListAPIView):
    serializer_class = IssueTimelineSerializer
    permission_classes = [IsOfficialOrAdmin]
    filter_backends = []

    def get_queryset(self):
        user = self.request.user
        return IssueTimeline.objects.filter(
            Q(issue__assigned_to=user) | Q(user=user)
        ).select_related('issue', 'user').order_by('-created_at')


class AssignIssueView(APIView):
    """Assign to the given official, or to yourself when none is given."""

    permission_classes = [IsOfficialOrAdmin]

    def post(self, request, issue_id):
        issue = get_object_or_404(Issue.objects.visible(), pk=issue_id)
        wanted = request.data.get('assignee_id')
        assignee = find_official(wanted) if wanted else request.user
        workflow.check_may_assign(issue, request.user)
        services.assign_issue(issue, assignee=assignee, actor=request.user)
        return Response({
            'message': f'Issue assigned to {assignee.full_name}',
            'assigned_to': {
                'id': assignee.pk,
                'name': assignee.full_name,
                'department': assignee.department_name,
            },
        })


class IssuePriorityView(APIView):
    permission_classes = [IsOfficialOrAdmin]

    def post(self, request, issue_id):
        issue = get_object_or_404(Issue.objects.visible(), pk=issue_id)
        if issue.assigned_to_id != request.user.pk and not is_platform_admin(request.user):
            raise PermissionDenied('Only the assigned official or an admin can change priority.')
        services.change_priority(
            issue, priority=request.data.get('priority'), actor=request.user
        )
        return Response({'message': 'Priority updated.', 'priority': issue.priority})

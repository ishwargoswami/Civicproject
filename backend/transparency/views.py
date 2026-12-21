from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, BasePermission
from django.db.models import Sum, Count, Avg, Q, F
from django.db.models.functions import TruncMonth, TruncYear
from django.utils import timezone
from django.shortcuts import redirect
from datetime import datetime, timedelta
import calendar

from .models import (
    Department, BudgetCategory, PublicSpending, PublicProject, 
    ProjectMilestone, PerformanceMetric, PublicDocument
)
from .serializers import (
    DepartmentSerializer, BudgetCategorySerializer, PublicSpendingSerializer,
    PublicSpendingSummarySerializer, PublicProjectSerializer, PublicProjectSummarySerializer,
    ProjectMilestoneSerializer, PerformanceMetricSerializer, PublicDocumentSerializer,
    SpendingByDepartmentSerializer, SpendingByCategorySerializer, SpendingTrendSerializer,
    ProjectStatusDistributionSerializer, BudgetOverviewSerializer,
    TransparencyDashboardStatsSerializer
)
from issues.services import is_official_or_admin


def _is_admin_or_staff(user):
    return bool(
        user
        and user.is_authenticated
        and (user.is_staff or user.is_superuser or getattr(user, 'role', None) == 'admin')
    )


def _is_same_department(user, department_name):
    return bool(user.department_name and department_name and user.department_name == department_name)


def _check_project_update_permission(user, project):
    """Return a 403 Response if user is not an admin/staff or verified department official."""
    if not is_official_or_admin(user):
        return Response(
            {'error': 'Only verified officials or administrators can update projects'},
            status=status.HTTP_403_FORBIDDEN,
        )
    if not _is_admin_or_staff(user) and not _is_same_department(user, project.department.name):
        return Response(
            {'error': 'You can only update projects from your department'},
            status=status.HTTP_403_FORBIDDEN,
        )
    return None


def _resolve_model_by_identifier(model_cls, raw_value):
    if raw_value in (None, ''):
        return None
    text = str(raw_value).strip()
    if text.isdigit():
        found = model_cls.objects.filter(pk=int(text)).first()
        if found is not None:
            return found
    return model_cls.objects.filter(Q(slug=text) | Q(name=text)).first()


class DepartmentViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Department.objects.filter(is_active=True)
    serializer_class = DepartmentSerializer
    permission_classes = [AllowAny]  # Allow public access for transparency


class BudgetCategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = BudgetCategory.objects.filter(is_active=True)
    serializer_class = BudgetCategorySerializer
    permission_classes = [AllowAny]  # Allow public access for transparency


class PublicSpendingViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PublicSpendingSerializer
    permission_classes = [AllowAny]  # Allow public access for transparency
    
    def get_queryset(self):
        queryset = PublicSpending.objects.filter(is_approved=True).select_related(
            'department', 'category', 'approved_by'
        )
        
        # Filter parameters
        year = self.request.query_params.get('year')
        department = self.request.query_params.get('department')
        category = self.request.query_params.get('category')
        min_amount = self.request.query_params.get('min_amount')
        max_amount = self.request.query_params.get('max_amount')
        
        if year:
            queryset = queryset.filter(fiscal_year=year)
        if department:
            queryset = queryset.filter(department__slug=department)
        if category:
            queryset = queryset.filter(category__slug=category)
        if min_amount:
            queryset = queryset.filter(amount__gte=min_amount)
        if max_amount:
            queryset = queryset.filter(amount__lte=max_amount)
            
        return queryset
    
    def get_serializer_class(self):
        if self.action == 'list':
            return PublicSpendingSummarySerializer
        return PublicSpendingSerializer
    
    @action(detail=False, methods=['get'])
    def by_department(self, request):
        """Get spending aggregated by department"""
        year = request.query_params.get('year')
        queryset = PublicSpending.objects.filter(is_approved=True)
        
        if year:
            queryset = queryset.filter(fiscal_year=year)
        
        data = queryset.values('department__name').annotate(
            total_amount=Sum('amount'),
            transaction_count=Count('id')
        ).order_by('-total_amount')
        
        # Rename fields for serializer
        formatted_data = [
            {
                'department_name': item['department__name'],
                'total_amount': item['total_amount'],
                'transaction_count': item['transaction_count']
            }
            for item in data
        ]
        
        serializer = SpendingByDepartmentSerializer(formatted_data, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def by_category(self, request):
        """Get spending aggregated by category"""
        year = request.query_params.get('year')
        queryset = PublicSpending.objects.filter(is_approved=True)
        
        if year:
            queryset = queryset.filter(fiscal_year=year)
        
        data = queryset.values('category__name', 'category__color').annotate(
            total_amount=Sum('amount'),
            transaction_count=Count('id')
        ).order_by('-total_amount')
        
        # Rename fields for serializer
        formatted_data = [
            {
                'category_name': item['category__name'],
                'category_color': item['category__color'],
                'total_amount': item['total_amount'],
                'transaction_count': item['transaction_count']
            }
            for item in data
        ]
        
        serializer = SpendingByCategorySerializer(formatted_data, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def trends(self, request):
        """Get spending trends over time"""
        year = request.query_params.get('year', timezone.now().year)
        
        queryset = PublicSpending.objects.filter(
            is_approved=True,
            fiscal_year=year
        )
        
        # Group by month
        data = queryset.annotate(
            month=TruncMonth('transaction_date')
        ).values('month').annotate(
            total_amount=Sum('amount'),
            transaction_count=Count('id')
        ).order_by('month')
        
        # Format data with month names
        formatted_data = []
        for item in data:
            month_name = calendar.month_name[item['month'].month]
            formatted_data.append({
                'month': f"{month_name} {item['month'].year}",
                'total_amount': item['total_amount'],
                'transaction_count': item['transaction_count']
            })
        
        serializer = SpendingTrendSerializer(formatted_data, many=True)
        return Response(serializer.data)


class _IsVerifiedOfficialOrAdmin(BasePermission):
    """Allow write actions only to admins/staff or verified officials in the project's department."""

    message = 'You can only modify projects from your department.'

    def has_permission(self, request, view):
        return is_official_or_admin(request.user)

    def has_object_permission(self, request, view, obj):
        if _is_admin_or_staff(request.user):
            return True
        return _is_same_department(request.user, obj.department.name)


class PublicProjectViewSet(viewsets.ModelViewSet):
    serializer_class = PublicProjectSerializer
    
    def get_permissions(self):
        """Allow public read access, require verified official or admin for writes."""
        if self.action in ['list', 'retrieve', 'status_distribution', 'overdue', 'over_budget']:
            return [AllowAny()]
        return [_IsVerifiedOfficialOrAdmin()]
    
    def get_queryset(self):
        # For read operations, show public projects
        if self.action in ['list', 'retrieve', 'status_distribution', 'overdue', 'over_budget']:
            queryset = PublicProject.objects.filter(is_public=True).select_related(
                'department', 'category', 'manager'
            ).prefetch_related('milestones')
        elif is_official_or_admin(self.request.user):
            queryset = PublicProject.objects.all().select_related(
                'department', 'category', 'manager'
            ).prefetch_related('milestones')
        else:
            queryset = PublicProject.objects.none()
        
        # Filter parameters
        status_param = self.request.query_params.get('status')
        department = self.request.query_params.get('department')
        category = self.request.query_params.get('category')
        
        if status_param:
            queryset = queryset.filter(status=status_param)
        if department:
            queryset = queryset.filter(department__slug=department)
        if category:
            queryset = queryset.filter(category__slug=category)
            
        return queryset
    
    def get_serializer_class(self):
        if self.action == 'list':
            return PublicProjectSummarySerializer
        return PublicProjectSerializer

    def perform_create(self, serializer):
        user = self.request.user
        if not _is_admin_or_staff(user) and not user.department_name:
            raise PermissionDenied('You must belong to a department to create projects.')

        raw_dept = self.request.data.get('department')
        if raw_dept in (None, ''):
            raw_dept = self.request.data.get('department_id')

        if raw_dept not in (None, ''):
            dept = _resolve_model_by_identifier(Department, raw_dept)
            if dept is None:
                raise ValidationError({'department': 'Invalid department.'})
            if not _is_admin_or_staff(user) and not _is_same_department(user, dept.name):
                raise PermissionDenied('You can only create projects for your department.')
        elif _is_admin_or_staff(user):
            raise ValidationError({'department': 'Department is required.'})
        else:
            dept = Department.objects.filter(name=user.department_name).first()
            if dept is None:
                raise ValidationError({'department': 'Department not found for your account.'})

        raw_cat = self.request.data.get('category')
        if raw_cat in (None, ''):
            raw_cat = self.request.data.get('category_id')
        cat = _resolve_model_by_identifier(BudgetCategory, raw_cat)
        if cat is None:
            raise ValidationError({'category': 'Valid budget category is required.'})

        serializer.save(department=dept, category=cat)

    def perform_update(self, serializer):
        user = self.request.user
        raw_dept = self.request.data.get('department')
        if raw_dept in (None, ''):
            raw_dept = self.request.data.get('department_id')
        if raw_dept not in (None, '') and not _is_admin_or_staff(user):
            target_dept = _resolve_model_by_identifier(Department, raw_dept)
            if target_dept is None or not _is_same_department(user, target_dept.name):
                raise PermissionDenied('You can only update projects from your department.')
        serializer.save()
    
    @action(detail=False, methods=['get'])
    def status_distribution(self, request):
        """Get project status distribution"""
        data = PublicProject.objects.filter(is_public=True).values('status').annotate(
            count=Count('id'),
            total_budget=Sum('budget_allocated')
        ).order_by('status')
        
        serializer = ProjectStatusDistributionSerializer(data, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def overdue(self, request):
        """Get overdue projects"""
        today = timezone.now().date()
        queryset = PublicProject.objects.filter(
            is_public=True,
            expected_end_date__lt=today,
            status__in=['approved', 'in_progress']
        )
        
        serializer = PublicProjectSummarySerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'], permission_classes=[_IsVerifiedOfficialOrAdmin])
    def update_progress(self, request, pk=None):
        """Update project progress and status (verified officials or admins only)."""
        project = self.get_object()
        denied = _check_project_update_permission(request.user, project)
        if denied is not None:
            return denied
        
        # Update progress
        progress = request.data.get('progress_percentage')
        if progress is not None:
            if not (0 <= progress <= 100):
                return Response(
                    {'error': 'Progress must be between 0 and 100'}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            project.progress_percentage = progress
        
        # Update status
        new_status = request.data.get('status')
        if new_status:
            if new_status not in dict(PublicProject.PROJECT_STATUSES):
                return Response(
                    {'error': 'Invalid status'}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            project.status = new_status
            
            # If marking as completed, set actual end date
            if new_status == 'completed' and not project.actual_end_date:
                project.actual_end_date = timezone.now().date()
        
        project.save()
        
        # Create a milestone for this update if comment provided
        comment = request.data.get('comment')
        if comment:
            ProjectMilestone.objects.create(
                project=project,
                title=f"Progress Update: {progress}%" if progress else "Status Update",
                description=comment,
                status='completed' if new_status == 'completed' else 'in_progress',
                completed_at=timezone.now() if new_status == 'completed' else None
            )
        
        serializer = self.get_serializer(project)
        return Response({
            'message': 'Project updated successfully',
            'project': serializer.data
        })
    
    @action(detail=False, methods=['get'])
    def over_budget(self, request):
        """Get projects that are over budget"""
        queryset = PublicProject.objects.filter(
            is_public=True,
            budget_spent__gt=F('budget_allocated')
        )
        
        serializer = PublicProjectSummarySerializer(queryset, many=True)
        return Response(serializer.data)


class PerformanceMetricViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = PerformanceMetric.objects.filter(is_public=True)
    serializer_class = PerformanceMetricSerializer
    permission_classes = [AllowAny]  # Allow public access for transparency
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # Filter parameters
        metric_type = self.request.query_params.get('metric_type')
        department = self.request.query_params.get('department')
        
        if metric_type:
            queryset = queryset.filter(metric_type=metric_type)
        if department:
            queryset = queryset.filter(department__slug=department)
            
        return queryset


class PublicDocumentViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = PublicDocument.objects.filter(is_public=True)
    serializer_class = PublicDocumentSerializer
    permission_classes = [AllowAny]  # Allow public access for transparency
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # Filter parameters
        document_type = self.request.query_params.get('document_type')
        department = self.request.query_params.get('department')
        
        if document_type:
            queryset = queryset.filter(document_type=document_type)
        if department:
            queryset = queryset.filter(department__slug=department)

        return queryset

    @action(detail=True, methods=['get'])
    def download(self, request, pk=None):
        """Redirect to the stored document file (frontend expects this)."""
        document = self.get_object()
        if not document.file:
            return Response({'message': 'No file attached to this document.'},
                            status=status.HTTP_404_NOT_FOUND)
        return redirect(document.file.url)


class TransparencyDashboardViewSet(viewsets.ViewSet):
    """Dashboard endpoints for transparency overview"""
    permission_classes = [AllowAny]  # Allow public access for transparency
    
    @action(detail=False, methods=['get'])
    def overview(self, request):
        """Get dashboard overview statistics"""
        current_year = timezone.now().year
        
        # Calculate statistics
        total_spending = PublicSpending.objects.filter(
            is_approved=True,
            fiscal_year=current_year
        ).aggregate(total=Sum('amount'))['total'] or 0
        
        total_projects = PublicProject.objects.filter(is_public=True).count()
        active_projects = PublicProject.objects.filter(
            is_public=True,
            status__in=['approved', 'in_progress']
        ).count()
        completed_projects = PublicProject.objects.filter(
            is_public=True,
            status='completed'
        ).count()
        
        total_departments = Department.objects.filter(is_active=True).count()
        total_documents = PublicDocument.objects.filter(is_public=True).count()
        
        # Average project completion percentage
        avg_project_completion = PublicProject.objects.filter(
            is_public=True
        ).aggregate(avg=Avg('progress_percentage'))['avg'] or 0
        
        # Budget utilization (spent vs allocated for current year)
        budget_data = PublicProject.objects.filter(
            is_public=True,
            start_date__year=current_year
        ).aggregate(
            allocated=Sum('budget_allocated'),
            spent=Sum('budget_spent')
        )
        
        budget_utilization = 0
        if budget_data['allocated'] and budget_data['allocated'] > 0:
            budget_utilization = (budget_data['spent'] or 0) / budget_data['allocated'] * 100
        
        data = {
            'total_spending': total_spending,
            'total_projects': total_projects,
            'active_projects': active_projects,
            'completed_projects': completed_projects,
            'total_departments': total_departments,
            'total_documents': total_documents,
            'avg_project_completion': round(avg_project_completion, 2),
            'budget_utilization': round(budget_utilization, 2)
        }
        
        serializer = TransparencyDashboardStatsSerializer(data)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def budget_overview(self, request):
        """Get budget overview by fiscal year"""
        years = PublicSpending.objects.filter(is_approved=True).values_list(
            'fiscal_year', flat=True
        ).distinct().order_by('-fiscal_year')
        
        data = []
        for year in years:
            spending_data = PublicSpending.objects.filter(
                is_approved=True,
                fiscal_year=year
            ).aggregate(total_spent=Sum('amount'))
            
            project_data = PublicProject.objects.filter(
                start_date__year=year
            ).aggregate(total_allocated=Sum('budget_allocated'))
            
            total_spent = spending_data['total_spent'] or 0
            total_allocated = project_data['total_allocated'] or 0
            total_remaining = total_allocated - total_spent
            utilization_percentage = (total_spent / total_allocated * 100) if total_allocated > 0 else 0
            
            data.append({
                'fiscal_year': year,
                'total_allocated': total_allocated,
                'total_spent': total_spent,
                'total_remaining': total_remaining,
                'utilization_percentage': round(utilization_percentage, 2)
            })
        
        serializer = BudgetOverviewSerializer(data, many=True)
        return Response(serializer.data)

from django.urls import path

from . import views

urlpatterns = [
    path('dashboard/stats/', views.DashboardStatsView.as_view(), name='official-stats'),
    path('recent-activities/', views.RecentActivityView.as_view(), name='official-activity'),
    path('assigned-issues/', views.AssignedIssuesView.as_view(), name='official-assigned'),
    path('unassigned-issues/', views.UnassignedIssuesView.as_view(), name='official-unassigned'),
    path('jobs/', views.ContractorQueueView.as_view(), name='contractor-jobs'),
    path('issues/<uuid:issue_id>/handover-options/', views.HandoverOptionsView.as_view(),
         name='handover-options'),
    path('issues/<uuid:issue_id>/assign/', views.AssignIssueView.as_view(), name='official-assign'),
    path('issues/<uuid:issue_id>/priority/', views.IssuePriorityView.as_view(),
         name='official-priority'),
]

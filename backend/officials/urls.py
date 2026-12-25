from django.urls import path

from . import join_views, views

urlpatterns = [
    path('join/', join_views.MyJoinRequestView.as_view(), name='join'),
    path('join-requests/', join_views.JoinRequestListView.as_view(), name='join-requests'),
    path('join-requests/<int:pk>/decide/', join_views.JoinRequestDecisionView.as_view(),
         name='join-request-decide'),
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

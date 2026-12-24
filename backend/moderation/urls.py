from django.urls import path

from . import views

urlpatterns = [
    path('reports/', views.ContentReportListCreateView.as_view(), name='content-reports'),
    path('reports/<int:pk>/decide/', views.ContentReportDecisionView.as_view(),
         name='content-report-decide'),
    path('blocks/', views.UserBlockListView.as_view(), name='user-blocks'),
    path('blocks/<int:user_id>/', views.UserBlockView.as_view(), name='user-block'),
]

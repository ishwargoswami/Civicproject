from django.urls import path
from . import views

app_name = 'ai'

urlpatterns = [
    path('suggest-report/', views.suggest_report, name='suggest-report'),
    path('decisions/<uuid:decision_id>/feedback/', views.decision_feedback, name='decision-feedback'),
    path('issues/<uuid:issue_id>/priority-hint/', views.issue_priority_hint, name='issue-priority-hint'),
    path('issues/<uuid:issue_id>/escalation-draft/', views.issue_escalation_draft, name='issue-escalation-draft'),
    path('insights/', views.ai_insights, name='insights'),
]

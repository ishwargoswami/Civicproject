from django.urls import path
from . import views

app_name = 'ai'

urlpatterns = [
    path('suggest-report/', views.suggest_report, name='suggest-report'),
    path('decisions/<uuid:decision_id>/feedback/', views.decision_feedback, name='decision-feedback'),
]

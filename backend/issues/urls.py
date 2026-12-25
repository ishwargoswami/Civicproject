from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import IssueViewSet, IssueCategoryViewSet, around, issue_stats, track_records

router = DefaultRouter()
router.register(r'categories', IssueCategoryViewSet)
router.register(r'', IssueViewSet)

urlpatterns = [
    path('stats/', issue_stats, name='issue-stats'),
    path('records/', track_records, name='track-records'),
    path('around/', around, name='issues-around'),
    path('', include(router.urls)),
]

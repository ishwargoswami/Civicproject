from django.urls import path

from .views import MapDataView, MapStatisticsView

urlpatterns = [
    path('data/', MapDataView.as_view(), name='map-data'),
    path('statistics/', MapStatisticsView.as_view(), name='map-statistics'),
]

from django.urls import path

from . import views

urlpatterns = [
    path('', views.NotificationListView.as_view(), name='notification-list'),
    path('read-all/', views.NotificationMarkAllReadView.as_view(),
         name='notification-read-all'),
    path('push/', views.PushView.as_view(), name='notification-push'),
    path('settings/', views.NotificationSettingsView.as_view(),
         name='notification-settings'),
    path('<uuid:pk>/read/', views.NotificationMarkReadView.as_view(),
         name='notification-mark-read'),
]

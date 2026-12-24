"""
URL configuration for civic_platform project.
"""
from django.contrib import admin
from django.http import JsonResponse
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework_simplejwt.views import TokenRefreshView


def health_check(request):
    return JsonResponse({
        'status': 'ok',
        'service': 'civic-platform-api',
        'api': '/api/',
    })


urlpatterns = [
    # Root health check
    path('', health_check, name='health-check'),

    # Admin
    path('admin/', admin.site.urls),
    
    # API endpoints
    path('api/auth/officials/', include('officials.urls')),
    path('api/auth/', include('accounts.urls')),
    path('api/issues/', include('issues.urls')),
    path('api/ai/', include('ai.urls')),
    path('api/notifications/', include('notifications.urls')),
    path('api/moderation/', include('moderation.urls')),
    path('api/maps/', include('maps.urls')),
    path('api/chatbot/', include('chatbot.urls')),
    
    # JWT Token refresh
    path('api/auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

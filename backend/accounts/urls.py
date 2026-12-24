from django.urls import path

from . import views

urlpatterns = [
    # Sessions
    path('register/', views.UserRegistrationView.as_view(), name='user-register'),
    path('login/', views.UserLoginView.as_view(), name='user-login'),
    path('logout/', views.UserLogoutView.as_view(), name='user-logout'),
    path('otp/send/', views.SendOTPView.as_view(), name='send-otp'),
    path('otp/verify/', views.VerifyOTPView.as_view(), name='verify-otp'),

    # Passwords
    path('password/change/', views.PasswordChangeView.as_view(), name='password-change'),
    path('password/reset/', views.PasswordResetRequestView.as_view(), name='password-reset'),
    path('password/reset/confirm/', views.PasswordResetConfirmView.as_view(),
         name='password-reset-confirm'),

    # Own profile
    path('me/', views.CurrentUserView.as_view(), name='current-user'),
    path('profile/', views.UserProfileView.as_view(), name='user-profile'),
    path('profile/extended/', views.ExtendedUserProfileView.as_view(), name='extended-profile'),
    path('activity/', views.UserActivityView.as_view(), name='user-activity'),

    # Staff only
    path('users/', views.UserListView.as_view(), name='user-list'),
    path('verify/<int:user_id>/', views.VerifyUserView.as_view(), name='verify-user'),
]

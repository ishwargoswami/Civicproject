"""Sign-up, sign-in, passwords and profile."""
from django.core.cache import cache
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.generics import ListAPIView, RetrieveUpdateAPIView
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from core.net import client_ip, hit_counter
from core.permissions import IsOfficialOrAdmin, IsPlatformAdmin

from .models import OTPVerification, User, UserActivity, UserProfile
from .otp import issue_otp
from .serializers import (
    ExtendedUserProfileSerializer,
    OTPEmailSerializer,
    OTPVerifySerializer,
    PasswordChangeSerializer,
    PasswordResetSerializer,
    PublicUserSerializer,
    UserActivitySerializer,
    UserLoginSerializer,
    UserProfileSerializer,
    UserProfileUpdateSerializer,
    UserRegistrationSerializer,
)

OTP_SEND_MAX_PER_EMAIL = 5
OTP_SEND_MAX_PER_IP = 20
OTP_SEND_WINDOW_SECONDS = 900
OTP_VERIFY_MAX_ATTEMPTS = 5
OTP_VERIFY_WINDOW_SECONDS = 600
LOGIN_MAX_FAILURES = 10
LOGIN_WINDOW_SECONDS = 900


def _too_many(message):
    return Response({'message': message}, status=status.HTTP_429_TOO_MANY_REQUESTS)


def _log_activity(request, user, activity_type, description):
    UserActivity.objects.create(
        user=user,
        activity_type=activity_type,
        description=description,
        ip_address=client_ip(request) if client_ip(request) != 'unknown' else None,
        user_agent=request.META.get('HTTP_USER_AGENT', '')[:500],
    )


def _session_response(user, message, status_code):
    refresh = RefreshToken.for_user(user)
    return Response(
        {
            'user': UserProfileSerializer(user).data,
            'token': str(refresh.access_token),
            'refresh': str(refresh),
            'message': message,
        },
        status=status_code,
    )


def end_all_sessions(user):
    """Invalidate every refresh token the account has."""
    tokens = OutstandingToken.objects.filter(user=user, blacklistedtoken__isnull=True)
    BlacklistedToken.objects.bulk_create(
        [BlacklistedToken(token=token) for token in tokens], ignore_conflicts=True
    )


class UserRegistrationView(APIView):
    """Create a citizen account for an email address that passed the OTP step."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = (request.data.get('email') or '').strip()
        verified_otp = OTPVerification.objects.filter(
            email__iexact=email, purpose='registration', is_verified=True,
        ).order_by('-verified_at').first()
        if not verified_otp:
            return Response(
                {'message': 'Please verify your email with the OTP first.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = UserRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            user = serializer.save()
            verified_otp.delete()  # one verified OTP, one account
        _log_activity(request, user, 'login', 'User registered and logged in')
        return _session_response(user, 'Registration successful', status.HTTP_201_CREATED)


class UserLoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = str(request.data.get('email') or '').strip().lower()
        failures_key = f'login_failures:{email}:{client_ip(request)}'
        if cache.get(failures_key, 0) >= LOGIN_MAX_FAILURES:
            return _too_many('Too many failed sign-ins. Try again in 15 minutes or reset your password.')

        serializer = UserLoginSerializer(data=request.data)
        if not serializer.is_valid():
            hit_counter(failures_key, LOGIN_WINDOW_SECONDS)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        cache.delete(failures_key)
        user = serializer.validated_data['user']
        user.last_active = timezone.now()
        user.save(update_fields=['last_active'])
        _log_activity(request, user, 'login', 'User logged in')
        return _session_response(user, 'Login successful', status.HTTP_200_OK)


class UserLogoutView(APIView):
    """End this session on the server. The refresh token is the proof, so an
    expired access token does not stop anyone from signing out."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        try:
            RefreshToken(request.data.get('refresh')).blacklist()
        except TokenError:
            pass  # already expired or signed out: the session is over either way
        return Response({'message': 'Logout successful'})


class UserProfileView(RetrieveUpdateAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        if self.request.method == 'GET':
            return UserProfileSerializer
        return UserProfileUpdateSerializer

    def get_object(self):
        return self.request.user

    def update(self, request, *args, **kwargs):
        user = self.get_object()
        serializer = self.get_serializer(
            user, data=request.data, partial=kwargs.get('partial', False)
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        _log_activity(request, user, 'profile_updated', 'User updated their profile')
        return Response(UserProfileSerializer(user).data)


class ExtendedUserProfileView(RetrieveUpdateAPIView):
    serializer_class = ExtendedUserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return UserProfile.objects.get_or_create(user=self.request.user)[0]


class PasswordChangeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        end_all_sessions(request.user)
        _log_activity(request, request.user, 'profile_updated', 'User changed their password')
        return _session_response(
            request.user, 'Password changed. Other devices were signed out.', status.HTTP_200_OK
        )


class UserActivityView(ListAPIView):
    serializer_class = UserActivitySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return UserActivity.objects.filter(user=self.request.user)


class CurrentUserView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserProfileSerializer(request.user).data)


class UserListView(ListAPIView):
    """Accounts, for officials choosing an assignee. Not public."""

    serializer_class = PublicUserSerializer
    permission_classes = [IsOfficialOrAdmin]
    queryset = User.objects.filter(is_active=True).order_by('first_name', 'pk')
    filterset_fields = ['role', 'is_verified']
    search_fields = ['first_name', 'last_name']


class VerifyUserView(APIView):
    """An admin confirms that an official is who they say they are."""

    permission_classes = [IsPlatformAdmin]

    def post(self, request, user_id):
        user = get_object_or_404(User, pk=user_id)
        user.is_verified = True
        user.save(update_fields=['is_verified', 'updated_at'])
        _log_activity(
            request, request.user, 'profile_updated', f'Admin verified user {user.full_name}'
        )
        return Response({'message': f'User {user.full_name} verified successfully'})


def _otp_send_blocked(request, email, purpose):
    """Count this request and return a 429 response once a limit is passed."""
    if hit_counter(
        f'otp_send_ip:{client_ip(request)}', OTP_SEND_WINDOW_SECONDS
    ) > OTP_SEND_MAX_PER_IP:
        return _too_many('Too many OTP requests. Please wait before trying again.')
    if hit_counter(
        f'otp_send:{purpose}:{email.lower()}', OTP_SEND_WINDOW_SECONDS
    ) > OTP_SEND_MAX_PER_EMAIL:
        return _too_many('Too many OTP requests for this email. Please wait before trying again.')
    return None


def _check_otp(email, otp_code, purpose):
    """Return ``(verifier, None)`` for a right code, else ``(None, response)``.

    After five wrong guesses the code is destroyed, so it cannot be brute-forced.
    """
    locked_message = 'Too many failed verification attempts. Please request a new OTP.'
    key = f'otp_verify_attempts:{purpose}:{email.lower()}'
    if cache.get(key, 0) >= OTP_VERIFY_MAX_ATTEMPTS:
        return None, _too_many(locked_message)
    verifier = OTPVerifySerializer(
        data={'email': email, 'otp_code': otp_code, 'purpose': purpose}
    )
    if verifier.is_valid():
        cache.delete(key)
        return verifier, None
    if hit_counter(key, OTP_VERIFY_WINDOW_SECONDS) >= OTP_VERIFY_MAX_ATTEMPTS:
        OTPVerification.objects.filter(
            email__iexact=email, purpose=purpose, is_verified=False
        ).delete()
        return None, _too_many(locked_message)
    return None, Response(verifier.errors, status=status.HTTP_400_BAD_REQUEST)


def _send_code(email, purpose):
    issue_otp(email, purpose)
    cache.delete(f'otp_verify_attempts:{purpose}:{email.lower()}')


class SendOTPView(APIView):
    """Email a registration code. Password resets have their own endpoint."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = OTPEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']
        if User.objects.filter(email__iexact=email).exists():
            return Response(
                {'message': 'An account with this email already exists. Please sign in instead.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        blocked = _otp_send_blocked(request, email, 'registration')
        if blocked:
            return blocked
        _send_code(email, 'registration')
        return Response({'message': f'OTP sent to {email}', 'expires_in': '10 minutes'})


class VerifyOTPView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = str(request.data.get('email') or '').strip()
        verifier, problem = _check_otp(email, request.data.get('otp_code'), 'registration')
        if problem:
            return problem
        verifier.save()
        return Response({'message': 'OTP verified successfully', 'verified': True})


class PasswordResetRequestView(APIView):
    """Email a reset code. The answer never reveals whether an account exists."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = OTPEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']
        blocked = _otp_send_blocked(request, email, 'password_reset')
        if blocked:
            return blocked
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user:
            _send_code(user.email, 'password_reset')
        return Response(
            {'message': 'If an account uses this email, a reset code is on its way.'}
        )


class PasswordResetConfirmView(APIView):
    """Set a new password with the emailed code and sign out every device."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = PasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        verifier, problem = _check_otp(data['email'], data['otp_code'], 'password_reset')
        if problem:
            return problem
        user = User.objects.filter(email__iexact=data['email'], is_active=True).first()
        if user is None:
            return Response(
                {'message': 'Invalid OTP code.'}, status=status.HTTP_400_BAD_REQUEST
            )
        with transaction.atomic():
            verifier.validated_data['otp_instance'].delete()
            user.set_password(data['new_password'])
            user.save(update_fields=['password', 'updated_at'])
            end_all_sessions(user)
        _log_activity(request, user, 'profile_updated', 'User reset their password')
        return Response({'message': 'Password updated. Please sign in.'})

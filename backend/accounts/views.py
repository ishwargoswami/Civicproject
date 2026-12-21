from rest_framework import status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.generics import RetrieveUpdateAPIView, ListAPIView
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import login
from django.core.cache import cache
from django.utils import timezone
import logging

logger = logging.getLogger(__name__)

OTP_SEND_MAX_PER_EMAIL = 5
OTP_SEND_MAX_PER_IP = 20
OTP_SEND_WINDOW_SECONDS = 900
OTP_VERIFY_MAX_ATTEMPTS = 5
OTP_VERIFY_WINDOW_SECONDS = 600
from .models import User, UserProfile, UserActivity, OTPVerification
from .notification_models import NotificationPreference
from .serializers import (
    UserRegistrationSerializer, UserLoginSerializer, UserProfileSerializer,
    UserProfileUpdateSerializer, ExtendedUserProfileSerializer,
    UserActivitySerializer, PasswordChangeSerializer, PublicUserSerializer,
    OTPVerificationSerializer, OTPVerifySerializer, NotificationPreferenceSerializer
)


class UserRegistrationView(APIView):
    """User registration endpoint"""
    
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        # Registration must follow a verified email OTP; the OTP step is
        # not just a frontend gate that direct API calls can skip.
        email = (request.data.get('email') or '').strip()
        verified_otp = OTPVerification.objects.filter(
            email__iexact=email, purpose='registration', is_verified=True,
        ).order_by('-verified_at').first()
        if not verified_otp:
            return Response(
                {'message': 'Please verify your email with the OTP first.'},
                status=status.HTTP_400_BAD_REQUEST)
        serializer = UserRegistrationSerializer(data=request.data)
        if serializer.is_valid():
            try:
                user = serializer.save()
                verified_otp.delete()  # one verified OTP, one account
                
                # Generate JWT tokens
                refresh = RefreshToken.for_user(user)
                access = refresh.access_token
                
                # Try to log activity (optional)
                try:
                    UserActivity.objects.create(
                        user=user,
                        activity_type='login',
                        description='User registered and logged in',
                        ip_address=self.get_client_ip(request),
                        user_agent=request.META.get('HTTP_USER_AGENT', '')
                    )
                except Exception as e:
                    print(f"Warning: Could not log user activity: {e}")
                
                # Return basic user data
                user_data = {
                    'id': user.id,
                    'email': user.email,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'role': user.role,
                    'is_verified': bool(getattr(user, 'is_verified', False)),
                    'full_name': f"{user.first_name} {user.last_name}".strip()
                }
                
                return Response({
                    'user': user_data,
                    'token': str(access),
                    'refresh': str(refresh),
                    'message': 'Registration successful'
                }, status=status.HTTP_201_CREATED)
                
            except Exception:
                logger.exception("Registration error for email=%s", email)
                return Response({
                    'message': 'Registration failed due to server error'
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class UserLoginView(APIView):
    """User login endpoint"""
    
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        serializer = UserLoginSerializer(data=request.data)
        if serializer.is_valid():
            try:
                user = serializer.validated_data['user']
                
                # Update last active (optional)
                try:
                    user.last_active = timezone.now()
                    user.save()
                except Exception as e:
                    print(f"Warning: Could not update last_active: {e}")
                
                # Generate JWT tokens
                refresh = RefreshToken.for_user(user)
                access = refresh.access_token
                
                # Try to log activity (optional)
                try:
                    UserActivity.objects.create(
                        user=user,
                        activity_type='login',
                        description='User logged in',
                        ip_address=self.get_client_ip(request),
                        user_agent=request.META.get('HTTP_USER_AGENT', '')
                    )
                except Exception as e:
                    print(f"Warning: Could not log user activity: {e}")
                
                # Return basic user data
                user_data = {
                    'id': user.id,
                    'email': user.email,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'role': user.role,
                    'is_verified': bool(getattr(user, 'is_verified', False)),
                    'full_name': f"{user.first_name} {user.last_name}".strip()
                }
                
                return Response({
                    'user': user_data,
                    'token': str(access),
                    'refresh': str(refresh),
                    'message': 'Login successful'
                }, status=status.HTTP_200_OK)
                
            except Exception:
                logger.exception("Login error")
                return Response({
                    'message': 'Login failed due to server error'
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class UserLogoutView(APIView):
    """User logout endpoint"""
    
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        try:
            refresh_token = request.data.get('refresh')
            if refresh_token:
                token = RefreshToken(refresh_token)
                token.blacklist()
            
            # Log activity
            UserActivity.objects.create(
                user=request.user,
                activity_type='logout',
                description='User logged out'
            )
            
            return Response({'message': 'Logout successful'}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': 'Invalid token'}, status=status.HTTP_400_BAD_REQUEST)


class UserProfileView(RetrieveUpdateAPIView):
    """Get and update user profile"""
    
    permission_classes = [permissions.IsAuthenticated]
    
    def get_serializer_class(self):
        if self.request.method == 'GET':
            return UserProfileSerializer
        return UserProfileUpdateSerializer
    
    def get_object(self):
        return self.request.user
    
    def perform_update(self, serializer):
        serializer.save()
        
        # Log activity
        UserActivity.objects.create(
            user=self.request.user,
            activity_type='profile_updated',
            description='User updated their profile'
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        response_serializer = UserProfileSerializer(instance)
        return Response(response_serializer.data)


class ExtendedUserProfileView(RetrieveUpdateAPIView):
    """Get and update extended user profile"""
    
    serializer_class = ExtendedUserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_object(self):
        profile, created = UserProfile.objects.get_or_create(user=self.request.user)
        return profile


class PasswordChangeView(APIView):
    """Change user password"""
    
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            
            # Log activity
            UserActivity.objects.create(
                user=request.user,
                activity_type='profile_updated',
                description='User changed their password'
            )
            
            return Response({'message': 'Password changed successfully'}, status=status.HTTP_200_OK)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserActivityView(ListAPIView):
    """Get user activity history"""
    
    serializer_class = UserActivitySerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return UserActivity.objects.filter(user=self.request.user)


class PublicUserListView(ListAPIView):
    """Get list of public user profiles"""
    
    serializer_class = PublicUserSerializer
    permission_classes = [permissions.AllowAny]
    queryset = User.objects.filter(is_active=True)
    
    def get_queryset(self):
        queryset = super().get_queryset()
        role = self.request.query_params.get('role')
        if role:
            queryset = queryset.filter(role=role)
        return queryset


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def current_user(request):
    """Get current authenticated user"""
    serializer = UserProfileSerializer(request.user)
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def verify_user(request, user_id):
    """Verify a user (admin only)"""
    if not request.user.is_platform_admin:
        return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)
    
    try:
        user = User.objects.get(id=user_id)
        user.is_verified = True
        user.save()
        
        # Log activity
        UserActivity.objects.create(
            user=request.user,
            activity_type='profile_updated',
            description=f'Admin verified user {user.full_name}',
            metadata={'verified_user_id': user_id}
        )
        
        return Response({'message': f'User {user.full_name} verified successfully'})
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)


class SendOTPView(APIView):
    """Send OTP for verification"""
    permission_classes = [permissions.AllowAny]  # Allow unauthenticated access for registration OTP

    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR') or 'unknown'

    def _increment_counter(self, key, ttl):
        added = cache.add(key, 1, timeout=ttl)
        if added:
            return 1
        try:
            return cache.incr(key)
        except ValueError:
            cache.set(key, 1, timeout=ttl)
            return 1

    def post(self, request):
        # Reject duplicate accounts BEFORE sending an OTP, so citizens do
        # not waste a verification code only to learn the email exists.
        email = (request.data.get('email') or '').strip()
        purpose = (request.data.get('purpose') or 'registration').strip()
        if purpose == 'registration' and email:
            username = email.split('@')[0]
            if User.objects.filter(email__iexact=email).exists() or \
                    User.objects.filter(username__iexact=username).exists():
                return Response(
                    {'message': 'An account with this email already exists. '
                                'Please sign in instead.'},
                    status=status.HTTP_400_BAD_REQUEST)

        ip_key = f"otp_send_ip:{self._get_client_ip(request)}"
        if self._increment_counter(ip_key, OTP_SEND_WINDOW_SECONDS) > OTP_SEND_MAX_PER_IP:
            return Response(
                {'message': 'Too many OTP requests. Please wait before trying again.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        if email:
            email_key = f"otp_send:{purpose}:{email.lower()}"
            if self._increment_counter(email_key, OTP_SEND_WINDOW_SECONDS) > OTP_SEND_MAX_PER_EMAIL:
                return Response(
                    {'message': 'Too many OTP requests for this email. Please wait before trying again.'},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )

        serializer = OTPVerificationSerializer(data=request.data)
        if serializer.is_valid():
            otp = serializer.save()
            cache.delete(f"otp_verify_attempts:{purpose}:{email.lower()}")
            return Response({
                'message': f'OTP sent to {otp.email}',
                'expires_in': '10 minutes'
            }, status=status.HTTP_200_OK)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class VerifyOTPView(APIView):
    """Verify OTP code"""
    permission_classes = [permissions.AllowAny]  # Allow unauthenticated access for registration OTP verification

    def _increment_counter(self, key, ttl):
        added = cache.add(key, 1, timeout=ttl)
        if added:
            return 1
        try:
            return cache.incr(key)
        except ValueError:
            cache.set(key, 1, timeout=ttl)
            return 1

    def post(self, request):
        email = (request.data.get('email') or '').strip().lower()
        purpose = (request.data.get('purpose') or '').strip()
        attempt_key = f"otp_verify_attempts:{purpose}:{email}" if email and purpose else None

        if attempt_key and (cache.get(attempt_key, 0) >= OTP_VERIFY_MAX_ATTEMPTS):
            return Response(
                {'message': 'Too many failed verification attempts. Please request a new OTP.', 'verified': False},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        serializer = OTPVerifySerializer(data=request.data)
        if serializer.is_valid():
            otp_verified = serializer.save()
            if otp_verified:
                if attempt_key:
                    cache.delete(attempt_key)
                return Response({
                    'message': 'OTP verified successfully',
                    'verified': True
                }, status=status.HTTP_200_OK)
            return Response({
                'message': 'OTP verification failed',
                'verified': False
            }, status=status.HTTP_400_BAD_REQUEST)

        if attempt_key:
            attempts = self._increment_counter(attempt_key, OTP_VERIFY_WINDOW_SECONDS)
            if attempts >= OTP_VERIFY_MAX_ATTEMPTS:
                OTPVerification.objects.filter(
                    email__iexact=email,
                    purpose=purpose,
                    is_verified=False,
                ).delete()
                return Response(
                    {'message': 'Too many failed verification attempts. Please request a new OTP.', 'verified': False},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



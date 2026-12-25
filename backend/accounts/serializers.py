import io
import logging
import secrets
from PIL import Image
from django.core.files.base import ContentFile
from rest_framework import serializers
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from issues.uploads import validate_uploaded_image
from .models import User, UserProfile, UserActivity, OTPVerification

logger = logging.getLogger(__name__)


def unique_username(email):
    """Usernames are internal. Two people may share the part before the @."""
    base = email.split('@')[0][:120]
    if not User.objects.filter(username__iexact=base).exists():
        return base
    return f'{base}-{secrets.token_hex(4)}'


class UserRegistrationSerializer(serializers.ModelSerializer):
    """Serializer for user registration"""
    
    password = serializers.CharField(write_only=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True)
    
    class Meta:
        model = User
        fields = [
            'email', 'first_name', 'last_name', 'password',
            'password_confirm', 'role'
        ]
        extra_kwargs = {
            'role': {'required': False, 'default': 'citizen'},
        }
    
    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError("Passwords don't match.")
        return attrs
    
    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value
    
    def validate_role(self, value):
        if value != 'citizen':
            raise serializers.ValidationError(
                "Self-registration is restricted to citizen accounts."
            )
        return 'citizen'
    
    def create(self, validated_data):
        validated_data.pop('password_confirm')
        validated_data.pop('role', None)
        password = validated_data.pop('password')
        
        # Public registration always creates citizen accounts regardless of input
        user = User.objects.create_user(
            username=unique_username(validated_data['email']),
            email=validated_data['email'],
            first_name=validated_data['first_name'],
            last_name=validated_data['last_name'],
            password=password,
            role='citizen',
        )
        
        # Create user profile without leaking internal exceptions to the client
        try:
            UserProfile.objects.get_or_create(user=user)
        except Exception:
            logger.warning(
                "Optional profile creation failed during registration for user_id=%s",
                user.pk,
                exc_info=True,
            )
        
        return user


class UserLoginSerializer(serializers.Serializer):
    """Serializer for user login"""
    
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    
    def validate(self, attrs):
        email = attrs.get('email')
        password = attrs.get('password')
        
        if email and password:
            # Use email for authentication
            user = authenticate(username=email, password=password)
            if not user:
                raise serializers.ValidationError('Invalid credentials.')
            if not user.is_active:
                raise serializers.ValidationError('User account is disabled.')
            
            attrs['user'] = user
            return attrs
        else:
            raise serializers.ValidationError('Must include email and password.')


class UserProfileSerializer(serializers.ModelSerializer):
    """Serializer for user profile"""
    
    full_name = serializers.ReadOnlyField()
    is_citizen = serializers.ReadOnlyField()
    is_official = serializers.ReadOnlyField()
    is_platform_admin = serializers.ReadOnlyField()
    organization_name = serializers.CharField(
        source='organization.name', read_only=True, default=''
    )
    
    class Meta:
        model = User
        fields = [
            'office', 'organization_name', 'area_name',
            'id', 'email', 'username', 'first_name', 'last_name', 'full_name',
            'role', 'avatar', 'phone_number', 'address', 'bio', 'department_name',
            'position', 'is_verified', 'email_notifications', 'sms_notifications',
            'is_citizen', 'is_official', 'is_platform_admin', 'date_joined',
            'last_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['office', 'area_name', 'id', 'email', 'role', 'is_verified', 'date_joined', 'created_at', 'updated_at']


class UserProfileUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating user profile"""
    
    class Meta:
        model = User
        fields = [
            'first_name', 'last_name', 'avatar', 'phone_number', 'address', 
            'bio', 'email_notifications', 'sms_notifications'
        ]
    
    def validate_avatar(self, value):
        """Check the real image content, then store a small copy without metadata."""
        if not value:
            return value
        clean = validate_uploaded_image(value, field_name='avatar')
        with Image.open(clean) as img:
            img = img.convert('RGB')
            img.thumbnail((300, 300))
            buffer = io.BytesIO()
            img.save(buffer, format='JPEG', quality=85)
        return ContentFile(buffer.getvalue(), name=f'{secrets.token_hex(8)}.jpg')


class ExtendedUserProfileSerializer(serializers.ModelSerializer):
    """Serializer for extended user profile information"""
    
    class Meta:
        model = UserProfile
        fields = [
            'website', 'twitter', 'linkedin', 'github', 'timezone', 'language',
            'theme', 'show_email', 'show_phone', 'show_address'
        ]


class UserActivitySerializer(serializers.ModelSerializer):
    """Serializer for user activity"""
    
    user_name = serializers.CharField(source='user.full_name', read_only=True)
    
    class Meta:
        model = UserActivity
        fields = [
            'id', 'user', 'user_name', 'activity_type', 'description', 
            'metadata', 'created_at'
        ]
        read_only_fields = ['id', 'user', 'created_at']


class PasswordChangeSerializer(serializers.Serializer):
    """Serializer for password change"""
    
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, validators=[validate_password])
    new_password_confirm = serializers.CharField(write_only=True)
    
    def validate_current_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value
    
    def validate(self, attrs):
        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError("New passwords don't match.")
        return attrs
    
    def save(self):
        user = self.context['request'].user
        user.set_password(self.validated_data['new_password'])
        user.save()
        return user


class PublicUserSerializer(serializers.ModelSerializer):
    """Serializer for public user information (limited fields)"""
    
    full_name = serializers.ReadOnlyField()
    
    class Meta:
        model = User
        fields = ['id', 'full_name', 'avatar', 'role', 'is_verified', 'date_joined']


class OTPEmailSerializer(serializers.Serializer):
    email = serializers.EmailField()


class OTPVerifySerializer(serializers.Serializer):
    """Checks a code without using it up; call save() to do that."""
    
    email = serializers.EmailField()
    otp_code = serializers.CharField(max_length=6)
    purpose = serializers.CharField(max_length=20)
    
    def validate(self, attrs):
        email = attrs.get('email')
        otp_code = attrs.get('otp_code')
        purpose = attrs.get('purpose')
        
        try:
            otp = OTPVerification.objects.get(
                email__iexact=email,
                otp_code=otp_code,
                purpose=purpose,
                is_verified=False
            )
            
            if otp.is_expired():
                raise serializers.ValidationError("OTP has expired.")
            
            attrs['otp_instance'] = otp
            return attrs
            
        except OTPVerification.DoesNotExist:
            raise serializers.ValidationError("Invalid OTP code.")
    
    def save(self):
        otp = self.validated_data['otp_instance']
        return otp.verify()


class PasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp_code = serializers.CharField(max_length=6)
    new_password = serializers.CharField(write_only=True, validators=[validate_password])

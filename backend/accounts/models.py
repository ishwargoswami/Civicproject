from django.contrib.auth.models import AbstractUser
from django.db import models
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
import secrets
import string
from datetime import timedelta
from django.utils import timezone


class ServiceArea(models.Model):
    """The part of the map somebody is responsible for. Empty means everywhere."""

    area_name = models.CharField(max_length=120, blank=True)
    area_latitude = models.FloatField(
        null=True, blank=True, validators=[MinValueValidator(-90), MaxValueValidator(90)]
    )
    area_longitude = models.FloatField(
        null=True, blank=True, validators=[MinValueValidator(-180), MaxValueValidator(180)]
    )
    area_radius_km = models.PositiveSmallIntegerField(
        default=10, validators=[MinValueValidator(1), MaxValueValidator(100)]
    )

    class Meta:
        abstract = True


class Organization(ServiceArea):
    """A contractor, or a city team that does repairs itself."""

    KIND_CHOICES = [('contractor', 'Contractor'), ('city_team', 'City team')]

    name = models.CharField(max_length=150, unique=True)
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default='contractor')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'organizations'
        ordering = ['name']

    def __str__(self):
        return self.name


class User(ServiceArea, AbstractUser):
    """Custom user model with additional fields for civic platform"""
    
    ROLE_CHOICES = [
        ('citizen', 'Citizen'),
        ('official', 'Government Official'),
        ('contractor', 'Contractor or city team'),
        ('admin', 'Administrator'),
    ]
    
    # Basic Information
    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='citizen')
    
    # Use email as the username field
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username', 'first_name', 'last_name']
    
    # Profile Information
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True)
    phone_number = models.CharField(
        max_length=20,
        validators=[RegexValidator(
            regex=r'^\+\d{10,15}$',
            message="Phone number must be in format: +[country code][number] (e.g., +919725032474)"
        )],
        null=True,
        blank=True,
        help_text="Phone number with country code (e.g., +919725032474 or +14155551234)"
    )
    address = models.TextField(blank=True)
    bio = models.TextField(max_length=500, blank=True)
    
    # Verification and Status
    is_verified = models.BooleanField(default=False)
    verification_document = models.FileField(upload_to='verification/', null=True, blank=True)
    department_name = models.CharField(max_length=100, blank=True, help_text="For government officials")
    position = models.CharField(max_length=100, blank=True, help_text="For government officials")
    OFFICE_CHOICES = [
        ('representative', 'Elected representative'),
        ('officer', 'Municipal or panchayat officer'),
    ]
    office = models.CharField(
        max_length=20, choices=OFFICE_CHOICES, default='officer',
        help_text='For officials: which step of the chain they are',
    )
    organization = models.ForeignKey(
        Organization, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='members', help_text='For contractors and city teams',
    )
    
    # Settings
    email_notifications = models.BooleanField(default=True)
    sms_notifications = models.BooleanField(default=False)
    
    # Metadata for temporary data storage
    metadata = models.JSONField(default=dict, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_active = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'users'
        verbose_name = 'User'
        verbose_name_plural = 'Users'
    
    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.email})"
    
    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()
    
    @property
    def public_name(self):
        """What strangers see. Officials act publicly; citizens keep their surname."""
        if self.role != 'citizen':
            return self.full_name or 'Official'
        initial = f' {self.last_name[0]}.' if self.last_name else ''
        return f'{self.first_name or "Citizen"}{initial}'

    @property
    def is_citizen(self):
        return self.role == 'citizen'
    
    @property
    def is_official(self):
        return self.role == 'official'
    
    @property
    def is_platform_admin(self):
        return self.role == 'admin'
    

class JoinRequest(ServiceArea):
    """Somebody asking to work here as an official or for a contractor.

    An administrator checks the proof. Approving is the only thing that gives access.
    """

    KIND_CHOICES = User.OFFICE_CHOICES + Organization.KIND_CHOICES
    STATUS_CHOICES = [('waiting', 'Waiting'), ('approved', 'Approved'), ('rejected', 'Rejected')]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='join_requests')
    kind = models.CharField(max_length=20, choices=KIND_CHOICES)
    position = models.CharField(max_length=100, blank=True, default='')
    organization_name = models.CharField(
        max_length=150, help_text='The office of an official, or the name of the contractor'
    )
    # Words, never a document: uploads here can be opened by anyone with the address.
    proof = models.CharField(max_length=500)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='waiting')
    note = models.CharField(max_length=500, blank=True, default='')
    decided_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+'
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'join_requests'
        ordering = ['-created_at', '-pk']
        indexes = [models.Index(fields=['status', 'created_at'], name='join_request_queue_idx')]
        constraints = [
            models.UniqueConstraint(
                fields=['user'], condition=models.Q(status='waiting'),
                name='one_waiting_join_request',
            ),
        ]

    def __str__(self):
        return f'{self.organization_name}: {self.get_kind_display()} ({self.status})'

    @property
    def is_official(self):
        return self.kind in dict(User.OFFICE_CHOICES)


class UserProfile(models.Model):
    """Extended profile information for users"""
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    
    # Social Links
    website = models.URLField(blank=True)
    twitter = models.CharField(max_length=100, blank=True)
    linkedin = models.CharField(max_length=100, blank=True)
    github = models.CharField(max_length=100, blank=True)
    
    # Preferences
    timezone = models.CharField(max_length=50, default='UTC')
    language = models.CharField(max_length=10, default='en')
    theme = models.CharField(max_length=20, default='dark')
    
    # Statistics
    issues_reported = models.PositiveIntegerField(default=0)
    issues_resolved = models.PositiveIntegerField(default=0)
    forum_posts = models.PositiveIntegerField(default=0)
    events_attended = models.PositiveIntegerField(default=0)
    community_score = models.PositiveIntegerField(default=0)
    
    # Privacy Settings
    show_email = models.BooleanField(default=False)
    show_phone = models.BooleanField(default=False)
    show_address = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'user_profiles'
        verbose_name = 'User Profile'
        verbose_name_plural = 'User Profiles'
    
    def __str__(self):
        return f"Profile of {self.user.full_name}"


class UserActivity(models.Model):
    """Track user activity for analytics and engagement"""
    
    ACTIVITY_TYPES = [
        ('login', 'Login'),
        ('logout', 'Logout'),
        ('issue_created', 'Issue Created'),
        ('issue_updated', 'Issue Updated'),
        ('issue_voted', 'Issue Voted'),
        ('forum_post_created', 'Forum Post Created'),
        ('forum_comment', 'Forum Comment'),
        ('event_rsvp', 'Event RSVP'),
        ('event_attended', 'Event Attended'),
        ('profile_updated', 'Profile Updated'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='activities')
    activity_type = models.CharField(max_length=50, choices=ACTIVITY_TYPES)
    description = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'user_activities'
        verbose_name = 'User Activity'
        verbose_name_plural = 'User Activities'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.user.full_name} - {self.activity_type} at {self.created_at}"


class OTPVerification(models.Model):
    """Model to handle OTP verification for user registration and login"""
    
    PURPOSE_CHOICES = [
        ('registration', 'Registration'),
        ('password_reset', 'Password Reset'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='otp_verifications', null=True, blank=True)
    email = models.EmailField()
    otp_code = models.CharField(max_length=6)
    purpose = models.CharField(max_length=20, choices=PURPOSE_CHOICES)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField()
    
    class Meta:
        db_table = 'otp_verifications'
        verbose_name = 'OTP Verification'
        verbose_name_plural = 'OTP Verifications'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['email', 'otp_code', 'purpose']),
            models.Index(fields=['expires_at']),
        ]
    
    def save(self, *args, **kwargs):
        if not self.otp_code:
            self.otp_code = self.generate_otp()
        if not self.expires_at:
            self.expires_at = timezone.now() + timedelta(minutes=10)  # OTP expires in 10 minutes
        super().save(*args, **kwargs)
    
    @staticmethod
    def generate_otp():
        """Generate a cryptographically secure 6-digit OTP"""
        return ''.join(secrets.choice(string.digits) for _ in range(6))
    
    def is_expired(self):
        """Check if OTP has expired"""
        return timezone.now() > self.expires_at
    
    def verify(self):
        """Mark OTP as verified"""
        if not self.is_expired():
            self.is_verified = True
            self.verified_at = timezone.now()
            self.save()
            return True
        return False
    
    def __str__(self):
        return f"OTP for {self.email} ({self.purpose})"

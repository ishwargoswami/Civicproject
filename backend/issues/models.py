from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from accounts.models import Organization, User
import uuid

from .constants import OPEN_STATUSES, STATUS_CHOICES
from .identity import generate_tracking_code


class IssueCategory(models.Model):
    """Categories for organizing issues."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, blank=True)
    color = models.CharField(max_length=7, default='#3B82F6')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'issue_categories'
        verbose_name = 'Issue Category'
        verbose_name_plural = 'Issue Categories'
        ordering = ['name']

    def __str__(self):
        return self.name


class IssueQuerySet(models.QuerySet):
    def visible(self):
        """Issues the public may see (not hidden by a moderator)."""
        return self.filter(is_hidden=False)

    def open(self):
        return self.filter(status__in=OPEN_STATUSES)

    def located(self):
        """Issues with a real pin; (0, 0) is a legacy "unknown" marker."""
        return self.filter(
            latitude__isnull=False, longitude__isnull=False
        ).exclude(latitude=0, longitude=0)


class Issue(models.Model):
    """Main issue model for community problems."""

    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    ]

    STATUS_CHOICES = STATUS_CHOICES

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tracking_code = models.CharField(
        max_length=16, unique=True, default=generate_tracking_code, editable=False
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.ForeignKey(
        IssueCategory, on_delete=models.CASCADE, related_name='issues'
    )
    priority = models.CharField(
        max_length=20, choices=PRIORITY_CHOICES, default='medium'
    )
    # A reporter only suggests a priority. It moves nobody up a work queue
    # until an official agrees.
    priority_confirmed = models.BooleanField(default=False, editable=False)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='reported'
    )

    # Proof photos (before_photo optional at API level; after_photo uploaded on resolution)
    before_photo = models.ImageField(
        upload_to='issues/before/%Y/%m/%d/', null=True, blank=True
    )
    after_photo = models.ImageField(
        upload_to='issues/after/%Y/%m/%d/', null=True, blank=True
    )
    # Set by repair_photos.py; a hint for whoever checks the repair.
    after_photo_print = models.CharField(
        max_length=64, blank=True, default='', editable=False
    )
    after_photo_warning = models.CharField(
        max_length=20, blank=True, default='', editable=False,
        choices=[
            ('same_as_report', 'Same picture as in the report'),
            ('used_before', 'Already used for another repair'),
        ],
    )

    # Location Information (Postgres + SQLite compatible; no PostGIS dependency)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    accuracy_m = models.FloatField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0.0), MaxValueValidator(100000.0)],
    )
    area = models.CharField(max_length=200, blank=True, default='')
    address = models.CharField(max_length=500, blank=True, default='')

    # Reporter: an account, or a guest who holds the key behind guest_key_hash.
    # Public records outlive the account that filed them.
    reported_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reported_issues',
    )
    # Hash of the one-time key of the phone that sent this, so that sending the same
    # report again after a lost answer does not make a second one.
    submission_hash = models.CharField(max_length=64, null=True, unique=True, editable=False)
    guest_key_hash = models.CharField(
        max_length=64, blank=True, default='', editable=False
    )
    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_issues',
        limit_choices_to={'role__in': ['official', 'admin']},
    )

    # Accountability & SLA
    sla_due_at = models.DateTimeField(null=True, blank=True)
    official_token = models.CharField(max_length=120, blank=True, default='')

    # Stored totals so lists never count rows. Kept in step by signals.py.
    supporter_count = models.PositiveIntegerField(default=0, editable=False)
    comment_count = models.PositiveIntegerField(default=0, editable=False)

    # Set by a moderator; hidden issues disappear from every public view.
    is_hidden = models.BooleanField(default=False)

    # Metadata
    tags = models.JSONField(default=list, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    objects = IssueQuerySet.as_manager()

    class Meta:
        db_table = 'issues'
        verbose_name = 'Issue'
        verbose_name_plural = 'Issues'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['category']),
            models.Index(fields=['status']),
            models.Index(fields=['created_at']),
            models.Index(fields=['latitude', 'longitude']),
            models.Index(fields=['status', 'priority']),
            models.Index(fields=['category', 'status']),
            models.Index(fields=['reported_by', 'status']),
            models.Index(fields=['is_hidden', '-created_at'], name='issues_visible_recent_idx'),
            models.Index(fields=['assigned_to', 'status'], name='issues_assignee_status_idx'),
        ]

    def __str__(self):
        return f"{self.title} - {self.status}"

    @property
    def is_open(self):
        return self.status in OPEN_STATUSES

    @property
    def is_resolved(self):
        return self.status in ('resolved', 'closed')

    @property
    def coordinates(self):
        if self.latitude is not None and self.longitude is not None:
            lat = float(self.latitude)
            lng = float(self.longitude)
            if lat == 0.0 and lng == 0.0:
                return None
            return {
                'latitude': lat,
                'longitude': lng,
            }
        return None


class IssueSupport(models.Model):
    """Neighbour backing on an issue (one support per user per issue)."""

    issue = models.ForeignKey(
        Issue, on_delete=models.CASCADE, related_name='supports'
    )
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='issue_supports'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'issue_supports'
        verbose_name = 'Issue Support'
        verbose_name_plural = 'Issue Supports'
        unique_together = ['user', 'issue']
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user_id} supports {self.issue_id}"


class IssueStatusHistory(models.Model):
    """Immutable audit trail for every issue status transition."""

    issue = models.ForeignKey(
        Issue, on_delete=models.CASCADE, related_name='status_history'
    )
    from_status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, null=True, blank=True
    )
    to_status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='issue_status_changes',
    )
    note = models.TextField(blank=True, default='')
    # Said through the reporter's private link, so by nobody we have checked.
    via_link = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'issue_status_history'
        verbose_name = 'Issue Status History'
        verbose_name_plural = 'Issue Status Histories'
        ordering = ['created_at', 'id']

    def __str__(self):
        return f"{self.issue_id}: {self.from_status} -> {self.to_status}"


class IssueVerification(models.Model):
    """Citizen confirmation of whether a resolved issue was actually fixed."""

    issue = models.ForeignKey(
        Issue, on_delete=models.CASCADE, related_name='verifications'
    )
    # Empty when a guest reporter confirmed with their report key.
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='issue_verifications',
    )
    cycle = models.PositiveIntegerField(default=1)
    actually_fixed = models.BooleanField()
    photo = models.ImageField(
        upload_to='issues/verifications/%Y/%m/%d/', null=True, blank=True
    )
    note = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'issue_verifications'
        verbose_name = 'Issue Verification'
        verbose_name_plural = 'Issue Verifications'
        unique_together = ['issue', 'user', 'cycle']
        ordering = ['-created_at']

    def __str__(self):
        outcome = 'fixed' if self.actually_fixed else 'not fixed'
        return f"{self.user_id} verified {self.issue_id} ({outcome}, cycle {self.cycle})"


class IssueImage(models.Model):
    """Images attached to issues."""

    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='issues/%Y/%m/%d/')
    caption = models.CharField(max_length=200, blank=True)
    uploaded_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'issue_images'
        verbose_name = 'Issue Image'
        verbose_name_plural = 'Issue Images'
        ordering = ['created_at']

    def __str__(self):
        return f"Image for {self.issue.title}"


class IssueComment(models.Model):
    """Comments on issues."""

    issue = models.ForeignKey(
        Issue, on_delete=models.CASCADE, related_name='comments'
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField()
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='replies',
    )

    is_approved = models.BooleanField(default=True)
    is_flagged = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'issue_comments'
        verbose_name = 'Issue Comment'
        verbose_name_plural = 'Issue Comments'
        ordering = ['created_at']

    def __str__(self):
        return f"Comment by {self.user.get_full_name()} on {self.issue.title}"


class IssueTimeline(models.Model):
    """Work log for changes that are not status transitions (see IssueStatusHistory)."""

    EVENT_TYPES = [
        ('created', 'Issue Created'),
        ('status_changed', 'Status Changed'),
        ('assigned', 'Assigned to Official'),
        ('unassigned', 'Unassigned'),
        ('priority_changed', 'Priority Changed'),
        ('comment_added', 'Comment Added'),
        ('image_added', 'Image Added'),
        ('resolved', 'Issue Resolved'),
        ('reopened', 'Issue Reopened'),
        ('closed', 'Issue Closed'),
        ('delayed', 'Delay Explained'),
        ('reminded', 'Reminder Sent'),
    ]

    issue = models.ForeignKey(
        Issue, on_delete=models.CASCADE, related_name='timeline'
    )
    event_type = models.CharField(max_length=50, choices=EVENT_TYPES)
    description = models.TextField()
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'issue_timeline'
        verbose_name = 'Issue Timeline Event'
        verbose_name_plural = 'Issue Timeline Events'
        ordering = ['created_at']

    def __str__(self):
        return f"{self.issue.title} - {self.event_type}"


class IssueSubscription(models.Model):
    """User subscriptions to issue updates."""

    issue = models.ForeignKey(
        Issue, on_delete=models.CASCADE, related_name='subscriptions'
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    notify_comments = models.BooleanField(default=True)
    notify_status_changes = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'issue_subscriptions'
        verbose_name = 'Issue Subscription'
        verbose_name_plural = 'Issue Subscriptions'
        unique_together = ['issue', 'user']

    def __str__(self):
        return f"{self.user.get_full_name()} subscribed to {self.issue.title}"


class Handover(models.Model):
    """One turn in the chain: who has the issue, since when, and how it ended."""

    STEP_CHOICES = [
        ('representative', 'Ward representative'),
        ('officer', 'Municipal or panchayat officer'),
        ('contractor', 'Contractor or city team'),
    ]
    SOURCE_CHOICES = [('app', 'Done in the app'), ('reporter', 'Written down by the reporter')]
    OUTCOME_CHOICES = [
        ('forwarded', 'Forwarded'),
        ('finished', 'Finished'),
        ('sent_back', 'Sent back'),
    ]

    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, related_name='handovers')
    step = models.CharField(max_length=20, choices=STEP_CHOICES)
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default='app')
    user = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='handovers'
    )
    organization = models.ForeignKey(
        Organization, on_delete=models.SET_NULL, null=True, blank=True, related_name='handovers'
    )
    recorded_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+'
    )
    note = models.CharField(max_length=500, blank=True, default='')

    started_at = models.DateTimeField(default=timezone.now)
    target_at = models.DateTimeField(null=True, blank=True)
    delay_reason = models.CharField(max_length=500, blank=True, default='')
    expected_on = models.DateField(null=True, blank=True)
    reminder_count = models.PositiveSmallIntegerField(default=0)
    last_reminder_at = models.DateTimeField(null=True, blank=True)
    # Set by late_alerts.py, so each person is told once.
    holder_alerted_at = models.DateTimeField(null=True, blank=True)
    giver_alerted_at = models.DateTimeField(null=True, blank=True)

    ended_at = models.DateTimeField(null=True, blank=True)
    outcome = models.CharField(max_length=10, choices=OUTCOME_CHOICES, blank=True, default='')
    # A citizen checked this repair and it was not fixed.
    repair_failed = models.BooleanField(default=False)

    class Meta:
        db_table = 'issue_handovers'
        ordering = ['pk']
        constraints = [
            models.UniqueConstraint(
                fields=['issue'], condition=models.Q(ended_at__isnull=True),
                name='one_open_handover_per_issue',
            ),
        ]
        indexes = [
            models.Index(fields=['organization', 'ended_at'], name='handover_org_idx'),
            models.Index(fields=['user', 'ended_at'], name='handover_user_idx'),
            models.Index(
                fields=['target_at'], condition=models.Q(ended_at__isnull=True),
                name='handover_open_target_idx',
            ),
        ]

    def __str__(self):
        return f'{self.issue_id}: {self.holder_name}'

    @property
    def holder_name(self):
        if self.organization:
            return self.organization.name
        if self.user:
            return self.user.full_name
        return self.get_step_display()


class ReplyLink(models.Model):
    """A private address through which somebody without an account may answer.

    One for each issue: a new link replaces the old one. Only a hash of its key is kept.
    """

    issue = models.OneToOneField(Issue, on_delete=models.CASCADE, related_name='reply_link')
    key_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()

    class Meta:
        db_table = 'issue_reply_links'

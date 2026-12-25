"""Issue lifecycle: report, support, change status, verify the fix.

Every write that changes an issue goes through this module, so history rows and
notifications can never be skipped by a view.
"""
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from core.net import keyed_hash
from core.permissions import is_official_or_admin, is_platform_admin

from . import handovers, notify
from .categories import compute_sla_due_at, resolve_category
from .constants import MAX_NEARBY_CANDIDATES
from .geo import bounding_box, haversine_meters
from .identity import generate_guest_key
from .models import (
    Issue,
    IssueImage,
    IssueStatusHistory,
    IssueSubscription,
    IssueSupport,
    IssueTimeline,
    IssueVerification,
)
from .repair_photos import look_at_repair_photo


def lock(issue):
    """Serialise writers on one issue and pick up the latest committed row."""
    Issue.objects.select_for_update().filter(pk=issue.pk).first()
    issue.refresh_from_db()


def _already_sent(submission_hash, reported_by):
    """The report a phone sends for the second time, or None."""
    issue = Issue.objects.filter(submission_hash=submission_hash).first()
    if issue is None:
        return None
    if issue.reported_by_id != (reported_by.pk if reported_by else None):
        raise ValidationError('This report was already sent.')
    guest_key = ''
    if reported_by is None:
        # The first key never arrived and only its hash is stored, so make a new one.
        guest_key = generate_guest_key()
        Issue.objects.filter(pk=issue.pk).update(guest_key_hash=keyed_hash(guest_key))
    return issue, guest_key


def create_issue(*, submission_key='', reported_by, **details):
    """Create a report. Returns ``(issue, guest_key)``; the key is '' for accounts.
    The same ``submission_key`` never creates a second report."""
    if not submission_key:
        return _create_issue(reported_by=reported_by, **details)
    submission_hash = keyed_hash(submission_key)
    known = _already_sent(submission_hash, reported_by)
    if known:
        return known
    try:
        return _create_issue(
            reported_by=reported_by, submission_hash=submission_hash, **details)
    except IntegrityError:
        # Both copies arrived at the same moment and the other one was first.
        known = _already_sent(submission_hash, reported_by)
        if known:
            return known
        raise


@transaction.atomic
def _create_issue(*, reported_by, category, images=(), **fields):
    category = resolve_category(category)
    lat, lng = fields.get('latitude'), fields.get('longitude')
    if lat is not None and lng is not None and float(lat) == float(lng) == 0.0:
        fields.update(latitude=None, longitude=None, accuracy_m=None)

    guest_key = '' if reported_by else generate_guest_key()
    issue = Issue.objects.create(
        category=category,
        reported_by=reported_by,
        guest_key_hash=keyed_hash(guest_key) if guest_key else '',
        sla_due_at=compute_sla_due_at(category.slug),
        **fields,
    )
    for image in images:
        image.seek(0)
        IssueImage.objects.create(issue=issue, image=image, uploaded_by=reported_by)

    IssueStatusHistory.objects.create(
        issue=issue, to_status='reported', actor=reported_by, note='Issue reported'
    )
    if reported_by:
        IssueSubscription.objects.create(issue=issue, user=reported_by)
    return issue, guest_key


@transaction.atomic
def claim_guest_issue(issue, *, actor):
    """Move a guest report into the signed-in account that holds its key."""
    lock(issue)
    if issue.reported_by_id is not None:
        raise ValidationError('This report already belongs to an account.')
    if actor.user is None or not actor.is_reporter_of(issue):
        raise PermissionDenied('This device does not hold the key for this report.')
    issue.reported_by = actor.user
    issue.guest_key_hash = ''
    issue.save(update_fields=['reported_by', 'guest_key_hash', 'updated_at'])
    IssueSubscription.objects.get_or_create(issue=issue, user=actor.user)


@transaction.atomic
def transition_issue_status(
    issue, *, to_status, actor=None, note='', assigned_to=None,
    official_token=None, after_photo=None, tell=True, via_link=False,
):
    """Change status, always writing history. ``tell=False`` leaves the followers to
    the caller, for a step that is part of a larger change. ``via_link`` marks the
    word of somebody without an account, see reply_links.py."""
    if to_status not in dict(Issue.STATUS_CHOICES):
        raise ValidationError(
            f'Invalid status "{to_status}". '
            f'Choose one of: {", ".join(dict(Issue.STATUS_CHOICES))}.'
        )
    lock(issue)
    old_status = issue.status
    if old_status == to_status:
        raise ValidationError(f'This issue is already {issue.get_status_display().lower()}.')

    issue.status = to_status
    # Closing keeps the date of the fix itself, so fix times stay honest.
    if to_status == 'resolved' or (to_status == 'closed' and not issue.resolved_at):
        issue.resolved_at = timezone.now()
    elif to_status not in ('resolved', 'closed'):
        issue.resolved_at = None
    newly_assigned = assigned_to is not None and assigned_to.pk != issue.assigned_to_id
    if assigned_to is not None:
        issue.assigned_to = assigned_to
    if official_token is not None:
        issue.official_token = official_token
    if after_photo is not None:
        look_at_repair_photo(issue, after_photo)
        issue.after_photo = after_photo
    issue.save()

    history = IssueStatusHistory.objects.create(
        issue=issue,
        from_status=old_status,
        to_status=to_status,
        actor=actor,
        note=(note or '').strip(),
        via_link=via_link,
    )
    handovers.follow_status(issue, to_status, actor=actor)
    if assigned_to is not None and issue.is_open:
        handovers.give_to_official(issue, assigned_to, recorded_by=actor)
    if tell:
        notify.status_changed(
            issue, actor=actor, note=history.note, via_link=via_link,
            skip=assigned_to.pk if newly_assigned else None,
        )
    if newly_assigned:
        notify.assigned(issue, assignee=assigned_to, actor=actor)
    return history


def change_status_as_official(issue, *, user, to_status, **changes):
    """Officials may mark work resolved; only citizens or an admin close it."""
    if to_status == 'closed' and not is_platform_admin(user):
        raise PermissionDenied(
            'Mark the issue as resolved. It closes when the reporter confirms the fix.'
        )
    return transition_issue_status(issue, to_status=to_status, actor=user, **changes)


@transaction.atomic
def assign_issue(issue, *, assignee, actor, note=''):
    note = f'Now with {assignee.full_name}.' + (f' {note}' if note else '')
    if issue.status in ('reported', 'reopened'):
        transition_issue_status(
            issue, to_status='assigned', actor=actor, assigned_to=assignee, note=note
        )
    else:
        issue.assigned_to = assignee
        issue.save(update_fields=['assigned_to', 'updated_at'])
        if issue.is_open:
            handovers.give_to_official(issue, assignee, recorded_by=actor)
        record(issue, 'assigned', note, actor)
        notify.issue_changed(issue, actor=actor, message=note, skip=assignee.pk)
        notify.assigned(issue, assignee=assignee, actor=actor)


def change_priority(issue, *, priority, actor):
    """Officials confirm a priority. Reporters may only change their own guess."""
    if priority not in dict(Issue.PRIORITY_CHOICES):
        raise ValidationError('Invalid priority.')
    old = issue.priority
    confirms = is_official_or_admin(actor)
    if issue.priority_confirmed and not confirms:
        raise PermissionDenied('An official has already set the priority.')
    if old == priority:
        if confirms and not issue.priority_confirmed:
            issue.priority_confirmed = True
            issue.save(update_fields=['priority_confirmed', 'updated_at'])
        return
    with transaction.atomic():
        issue.priority = priority
        issue.priority_confirmed = confirms
        issue.save(update_fields=['priority', 'priority_confirmed', 'updated_at'])
        note = f'Priority changed from {old} to {priority}'
        record(issue, 'priority_changed', note, actor)
        notify.issue_changed(issue, actor=actor, message=note)


def set_official_reference(issue, *, reference, actor_user):
    """Store the city's own complaint number for this issue."""
    reference = (reference or '').strip()
    if len(reference) > 120:
        raise ValidationError('Complaint number must be 120 characters or fewer.')
    if reference == issue.official_token:
        return
    with transaction.atomic():
        issue.official_token = reference
        issue.save(update_fields=['official_token', 'updated_at'])
        if reference:
            notify.issue_changed(
                issue, actor=actor_user,
                message='This issue is now filed with the city under an official complaint number.',
            )


def record(issue, event_type, description, user):
    IssueTimeline.objects.create(
        issue=issue, event_type=event_type, description=description, user=user
    )


def support_issue(issue, user):
    """Back an issue once and follow its updates. Safe to repeat."""
    try:
        with transaction.atomic():
            _, created = IssueSupport.objects.get_or_create(issue=issue, user=user)
            IssueSubscription.objects.get_or_create(issue=issue, user=user)
    except IntegrityError:  # the same person tapped twice at once
        created = False
    issue.refresh_from_db(fields=['supporter_count'])
    return created, issue.supporter_count


def unsupport_issue(issue, user):
    """Withdraw only this user's support."""
    support = IssueSupport.objects.filter(issue=issue, user=user).first()
    if support:
        with transaction.atomic():
            support.delete()
            if issue.reported_by_id != user.pk:
                IssueSubscription.objects.filter(issue=issue, user=user).delete()
    issue.refresh_from_db(fields=['supporter_count'])
    return support is not None, issue.supporter_count


def resolution_cycle(issue):
    """How many times the issue has been marked resolved (at least 1)."""
    return max(1, issue.status_history.filter(to_status='resolved').count())


def verification_state(issue, actor):
    """What the current viewer may do about a claimed fix, and the tally so far."""
    if issue.status not in ('resolved', 'closed'):
        return {
            'can_verify': False, 'has_verified': False, 'fixed': 0, 'not_fixed': 0,
            'photo_warning': '',
        }
    votes = list(
        issue.verifications.filter(cycle=resolution_cycle(issue)).values_list(
            'user_id', 'actually_fixed'
        )
    )
    is_reporter = actor.is_reporter_of(issue)
    user_id = actor.user.pk if actor.user else None
    has_verified = any(voter == user_id for voter, _ in votes) and (
        user_id is not None or is_reporter
    )
    may_vote = is_reporter or (
        user_id is not None and issue.supports.filter(user_id=user_id).exists()
    )
    fixed = sum(1 for _, ok in votes if ok)
    return {
        'can_verify': issue.status == 'resolved' and may_vote and not has_verified,
        'has_verified': has_verified,
        'fixed': fixed,
        'not_fixed': len(votes) - fixed,
        'photo_warning': issue.after_photo_warning,
    }


@transaction.atomic
def verify_issue_resolution(issue, *, actor, actually_fixed, photo=None, note=''):
    """Record a citizen's answer to "is it really fixed?".

    - Only a resolved issue can be verified, once per person per resolution.
    - Only the reporter (account or guest key) or a supporter may answer.
    - "No" reopens the issue. "Yes" from the reporter closes it; "Yes" from a
      supporter is recorded and waits for the reporter.
    """
    lock(issue)
    if issue.status != 'resolved':
        raise ValidationError('Only resolved issues can be verified.')

    is_reporter = actor.is_reporter_of(issue)
    is_supporter = actor.user is not None and issue.supports.filter(user=actor.user).exists()
    if not (is_reporter or is_supporter):
        raise PermissionDenied(
            'Only the issue reporter or supporters can verify whether the fix worked.'
        )

    cycle = resolution_cycle(issue)
    if issue.verifications.filter(user=actor.user, cycle=cycle).exists():
        raise ValidationError('You have already verified this resolution.')

    note = (note or '').strip()
    verification = IssueVerification.objects.create(
        issue=issue,
        user=actor.user,
        cycle=cycle,
        actually_fixed=actually_fixed,
        photo=photo,
        note=note,
    )
    if not actually_fixed:
        transition_issue_status(
            issue, to_status='reopened', actor=actor.user,
            note=note or 'A citizen checked and it is not fixed.',
        )
    elif is_reporter:
        transition_issue_status(
            issue, to_status='closed', actor=actor.user,
            note=note or 'The reporter confirmed the fix.',
        )
    return verification


def find_nearby_issues(*, lat, lng, category, radius_m=200.0):
    """Open issues of one category within ``radius_m``, nearest first."""
    candidates = (
        Issue.objects.visible().open().located()
        .select_related('category', 'reported_by', 'assigned_to')
        .prefetch_related('images')
        .filter(category=category, **bounding_box(lat, lng, radius_m))
        .order_by('-created_at')[:MAX_NEARBY_CANDIDATES]
    )
    matches = []
    for issue in candidates:
        distance = haversine_meters(lat, lng, float(issue.latitude), float(issue.longitude))
        if distance <= radius_m:
            issue.distance_m = round(distance, 1)
            matches.append(issue)
    return sorted(matches, key=lambda item: item.distance_m)

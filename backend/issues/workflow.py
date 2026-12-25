"""Who may move an issue along the chain, and what happens when they do.

representative -> officer -> contractor or city staff -> the citizen checks.
Forwarding never clears a person's name from the record, and everyone who had
the issue can still remind whoever has it now.
"""
from datetime import datetime, time, timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from core.permissions import is_contractor, is_official_or_admin, is_platform_admin

from . import handovers, notify, services
from .models import Handover

REMINDER_GAP = timedelta(hours=24)
MAX_NOTE = 500
MAX_DELAY = timedelta(days=365)


def clean_note(text, *, required=''):
    text = str(text or '').strip()
    if required and not text:
        raise ValidationError(required)
    if len(text) > MAX_NOTE:
        raise ValidationError(f'Keep the note under {MAX_NOTE} characters.')
    return text


def _works_for(user, step):
    return bool(
        step and step.organization_id and is_contractor(user)
        and user.organization_id == step.organization_id
    )


def _holds(user, step):
    return bool(step and user and (step.user_id == user.pk or _works_for(user, step)))


def in_the_app(issue, step):
    """Somebody with a checked account is responsible, so nobody else speaks for them."""
    return bool(issue.assigned_to_id or (step and step.source == 'app'))


def _may_direct(user, issue, step):
    """Decide where the issue goes next."""
    if is_platform_admin(user):
        return True
    if not is_official_or_admin(user):
        return False
    if step and step.source == 'app' and step.user_id:
        return step.user_id == user.pk
    # A contractor has it: the official who is responsible stays in charge.
    return issue.assigned_to_id == user.pk


def _may_take(user, issue, step):
    held = issue.assigned_to_id or (step and step.source == 'app')
    return is_official_or_admin(user) and (not held or _may_direct(user, issue, step))


def _may_remind(user, issue, step):
    if not step or step.source != 'app' or _holds(user, step) or not user:
        return False
    if step.target_at is None or step.target_at >= timezone.now():
        return False
    if step.last_reminder_at and step.last_reminder_at > timezone.now() - REMINDER_GAP:
        return False
    return is_platform_admin(user) or (
        is_official_or_admin(user)
        and Handover.objects.filter(issue=issue, user=user, source='app').exists()
    )


def allowed_actions(issue, actor, step):
    """What this viewer may do now. The screens show only these."""
    user = actor.user
    is_open = issue.is_open
    on_app = bool(step and step.source == 'app')
    reporter = actor.is_reporter_of(issue)
    rules = {
        'take': is_open and _may_take(user, issue, step)
        and not (step and step.user_id == user.pk),
        'forward': is_open and on_app and _may_direct(user, issue, step),
        'give_work': is_open and on_app and _may_direct(user, issue, step)
        and _may_give_work(user),
        'start': issue.status in ('assigned', 'reopened') and _works_for(user, step),
        'finish': is_open and _works_for(user, step),
        'send_back': is_open and _works_for(user, step),
        'delay': is_open and on_app and _holds(user, step),
        'remind': is_open and _may_remind(user, issue, step),
        'record': is_open and reporter and not on_app,
        'reply_link': is_open and reporter and not in_the_app(issue, step),
        'mark_fixed': is_open and reporter,
    }
    return [name for name, allowed in rules.items() if allowed]


def _may_give_work(user):
    return is_platform_admin(user) or user.office == 'officer'


def check_may_assign(issue, user):
    """Stops one official from quietly taking an issue off another."""
    if not _may_take(user, issue, handovers.current_step(issue)):
        raise PermissionDenied('Another official has this issue. Ask them to forward it.')


def change_status(issue, *, user, to_status, assigned_to=None, **changes):
    """Direct status changes. Whoever acts on an issue nobody has becomes responsible."""
    check_may_assign(issue, user)
    if issue.assigned_to_id is None and assigned_to is None and not is_platform_admin(user):
        assigned_to = user
    return services.change_status_as_official(
        issue, user=user, to_status=to_status, assigned_to=assigned_to, **changes
    )


def _begin(issue, allowed, message):
    services.lock(issue)
    if not issue.is_open:
        raise ValidationError('This issue is not open any more.')
    step = handovers.current_step(issue)
    if not allowed(step):
        raise PermissionDenied(message)
    return step


@transaction.atomic
def forward_to_official(issue, *, user, official, note=''):
    _begin(issue, lambda step: step and _may_direct(user, issue, step),
           'Only whoever has the issue can forward it.')
    if official.pk == user.pk:
        raise ValidationError('Choose somebody else.')
    services.assign_issue(issue, assignee=official, actor=user, note=clean_note(note))


@transaction.atomic
def give_to_organization(issue, *, user, organization, note='', priority=None):
    _begin(issue, lambda step: step and _may_direct(user, issue, step) and _may_give_work(user),
           'Only the officer who has the issue can give out the work.')
    note = clean_note(note)
    if priority:
        services.change_priority(issue, priority=priority, actor=user)
    handovers.open_step(
        issue, step='contractor', organization=organization, recorded_by=user, note=note
    )
    message = f'The work was given to {organization.name}.'
    services.record(issue, 'assigned', message + (f' {note}' if note else ''), user)
    if issue.status != 'assigned':
        services.transition_issue_status(
            issue, to_status='assigned', actor=user, note=message, tell=False
        )
    notify.issue_changed(issue, actor=user, message=message)
    notify.work_given(issue, organization=organization, actor=user)


@transaction.atomic
def start_work(issue, *, user, note=''):
    step = _begin(issue, lambda step: _works_for(user, step),
                  'This work belongs to another organisation.')
    note = clean_note(note)
    place = handovers.queue_position(issue, step.organization_id)
    if place and place['position'] > 1 and not note:
        raise ValidationError(
            f'{place["position"] - 1} other jobs come first. Say why this one goes ahead.'
        )
    services.transition_issue_status(issue, to_status='in_progress', actor=user, note=note)


@transaction.atomic
def finish_work(issue, *, user, photo, note=''):
    _begin(issue, lambda step: _works_for(user, step),
           'This work belongs to another organisation.')
    if photo is None:
        raise ValidationError('Add a photo of the finished work.')
    services.transition_issue_status(
        issue, to_status='resolved', actor=user, note=clean_note(note), after_photo=photo
    )


@transaction.atomic
def send_back(issue, *, user, note):
    step = _begin(issue, lambda step: _works_for(user, step),
                  'This work belongs to another organisation.')
    note = clean_note(note, required='Say why you are sending it back.')
    message = f'{step.organization.name} sent it back: {note}'
    if issue.assigned_to:
        handovers.give_to_official(
            issue, issue.assigned_to, recorded_by=user, note=note, outcome='sent_back'
        )
    else:
        handovers.end_step(issue, 'sent_back')
    services.record(issue, 'unassigned', message, user)
    if issue.status == 'in_progress':
        services.transition_issue_status(
            issue, to_status='assigned', actor=user, note=message, tell=False
        )
    notify.issue_changed(issue, actor=user, message=message)


@transaction.atomic
def explain_delay(issue, *, user, reason, expected_on):
    """A public reason and a new date. The target itself does not move."""
    step = _begin(issue, lambda step: step and step.source == 'app' and _holds(user, step),
                  'Only whoever has the issue can explain a delay.')
    reason = clean_note(reason, required='Say what is holding this up.')
    today = timezone.localdate()
    if expected_on is None or not today < expected_on <= today + MAX_DELAY:
        raise ValidationError('Choose a new date within the next year.')
    step.delay_reason, step.expected_on = reason, expected_on
    step.holder_alerted_at = None  # tell them again if the new date passes too
    step.save(update_fields=['delay_reason', 'expected_on', 'holder_alerted_at'])
    message = f'Delayed until {expected_on:%d %b %Y}: {reason}'
    services.record(issue, 'delayed', message, user)
    notify.issue_changed(issue, actor=user, message=message)


@transaction.atomic
def remind(issue, *, user):
    step = _begin(issue, lambda step: _may_remind(user, issue, step),
                  'You can remind them once a day, after the target date.')
    step.reminder_count += 1
    step.last_reminder_at = timezone.now()
    step.save(update_fields=['reminder_count', 'last_reminder_at'])
    services.record(issue, 'reminded', f'Reminder sent to {step.holder_name}.', user)
    notify.reminder(issue, step=step, actor=user)


@transaction.atomic
def record_by_reporter(issue, *, actor, step, told_on, note=''):
    """The reporter says which office they told. Shown as their word, never scored."""
    current = _begin(issue, lambda current: actor.is_reporter_of(issue),
                     'Only the reporter can record this.')
    if current and current.source == 'app':
        raise ValidationError('An official is already handling this in the app.')
    if step not in dict(Handover.STEP_CHOICES):
        raise ValidationError('Choose which office has it.')
    reported_on = timezone.localdate(issue.created_at)
    if told_on is None or not reported_on <= told_on <= timezone.localdate():
        raise ValidationError('Choose a date between the report and today.')
    started_at = timezone.make_aware(datetime.combine(told_on, time(12)))
    if current and started_at < current.started_at:
        raise ValidationError('This cannot be earlier than the step before it.')
    new = handovers.open_step(
        issue, step=step, source='reporter', recorded_by=actor.user, note=clean_note(note),
        started_at=min(max(started_at, issue.created_at), timezone.now()),
    )
    notify.issue_changed(
        issue, actor=actor.user,
        message=f'According to the reporter, it is now with: {new.holder_name}.',
    )


@transaction.atomic
def mark_fixed_by_reporter(issue, *, actor, photo=None, note=''):
    """Repairs also happen when no official uses the app; the reporter can close."""
    _begin(issue, lambda step: actor.is_reporter_of(issue),
           'Only the reporter can say this is fixed.')
    services.transition_issue_status(
        issue, to_status='resolved', actor=actor.user, tell=False,
        note='The reporter found it repaired.',
    )
    return services.verify_issue_resolution(
        issue, actor=actor, actually_fixed=True, photo=photo, note=clean_note(note)
    )

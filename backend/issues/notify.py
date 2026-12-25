"""Turn issue events into notifications for the people who follow the issue."""
from notifications.services import send_notifications

from .models import IssueSubscription


def _members(organization):
    return set(organization.members.filter(is_active=True).values_list('pk', flat=True))


def _holders(step):
    return (_members(step.organization) if step.organization else {step.user_id}) - {None}


def _followers(issue, *, exclude):
    ids = set(
        IssueSubscription.objects.filter(
            issue=issue, notify_status_changes=True
        ).values_list('user_id', flat=True)
    )
    if issue.assigned_to_id:
        ids.add(issue.assigned_to_id)
    if exclude is not None:
        ids.discard(exclude.pk)
    return ids


def _send(issue, recipients, *, kind, title, message):
    send_notifications(
        recipients,
        kind=kind,
        title=title,
        message=message,
        issue_id=str(issue.pk),
    )


STATUS_MESSAGES = {
    'reported': 'The report is waiting to be picked up.',
    'assigned': 'It has been assigned to an official.',
    'in_progress': 'Work has started.',
    'resolved': 'Theek hua? It has been marked as fixed. Please check and confirm if it really is.',
    'reopened': 'It was reopened because the problem is still there.',
    'closed': 'The fix has been confirmed.',
}


def status_changed(issue, *, actor, note='', skip=None, via_link=False):
    """``skip`` is someone who is being told about this change separately."""
    message = STATUS_MESSAGES[issue.status]
    if note:
        message = f'{message} Note: {note}'
    if via_link:
        message = f'{message} This came through the private link, not from a verified official.'
    recipients = _followers(issue, exclude=actor) - {skip}
    # A failed repair goes back to the contractor, who does not follow the issue.
    holder = issue.handovers.filter(ended_at=None).select_related('organization').first()
    if holder and holder.organization:
        recipients |= _members(holder.organization) - {actor.pk if actor else None}
    _send(
        issue, recipients, kind='issue_update',
        title=f'{issue.get_status_display()}: {issue.title}', message=message,
    )


def issue_changed(issue, *, actor, message, skip=None):
    _send(
        issue, _followers(issue, exclude=actor) - {skip}, kind='issue_update',
        title=f'Update: {issue.title}', message=message,
    )


def assigned(issue, *, assignee, actor):
    if actor is not None and assignee.pk == actor.pk:
        return
    _send(
        issue, {assignee.pk}, kind='issue_assigned',
        title=f'Assigned to you: {issue.title}',
        message='You are now responsible for this issue.',
    )


def work_given(issue, *, organization, actor):
    _send(
        issue, _members(organization) - {actor.pk}, kind='issue_assigned',
        title=f'New job: {issue.title}',
        message=f'{organization.name} is now responsible for this repair.',
    )


def reminder(issue, *, step, actor):
    _send(
        issue, _holders(step) - {actor.pk}, kind='issue_assigned',
        title=f'Reminder: {issue.title}',
        message=f'The target date has passed and {issue.supporter_count} people support this.',
    )


def late_for_holder(issue, *, step):
    target = f'The target date was {step.target_at:%d %b %Y}'
    if step.expected_on:
        target += f', and your new date, {step.expected_on:%d %b %Y}, has passed too'
    _send(
        issue, _holders(step), kind='issue_assigned',
        title=f'Past the target date: {issue.title}',
        message=f'{target}. If something is holding it up, open it and explain the delay.',
    )


def late_for_giver(issue, *, step, giver):
    reason = f' Reason given: {step.delay_reason}' if step.delay_reason else ''
    _send(
        issue, {giver.pk}, kind='issue_assigned',
        title=f'Still not done: {issue.title}',
        message=f'{step.holder_name} has had this since {step.started_at:%d %b %Y}. '
                f'The target date was {step.target_at:%d %b %Y}.{reason}'
                ' Open it to send a reminder.',
    )


def comment_added(comment):
    """Comments reach the reporter, the official and whoever is being answered.

    Supporters are not told about every comment: on a popular issue that would
    be thousands of messages for each reply.
    """
    issue = comment.issue
    ids = {issue.reported_by_id, issue.assigned_to_id}
    if comment.parent_id:
        ids.add(comment.parent.user_id)
    ids -= {None, comment.user_id}
    muted = IssueSubscription.objects.filter(
        issue=issue, user_id__in=ids, notify_comments=False
    ).values_list('user_id', flat=True)
    blocked_by = comment.user.blocked_by.filter(
        blocker_id__in=ids
    ).values_list('blocker_id', flat=True)
    _send(
        issue, ids - set(muted) - set(blocked_by), kind='issue_comment',
        title=f'New comment: {issue.title}', message=comment.content[:200],
    )

"""Answers from people without an account, through a private link the reporter sends.

Anyone who has the link can answer, so an answer is always shown as unverified. It
can say that work started or finished, never close an issue, and it counts in nobody's
track record. Once a checked official has the issue, the link stops answering.
"""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from core.net import keyed_hash

from . import handovers, services, workflow
from .constants import REPLY_LINK_DAYS
from .identity import generate_guest_key
from .models import ReplyLink

REPLY_KEY_HEADER = 'X-Reply-Key'
ANSWERS = {'started': 'in_progress', 'done': 'resolved'}


@transaction.atomic
def create_link(issue, *, actor):
    """A new key for this issue. It is shown once; an older link stops working."""
    services.lock(issue)
    if not actor.is_reporter_of(issue):
        raise PermissionDenied('Only the reporter can make a private link.')
    if not issue.is_open:
        raise ValidationError('This issue is not open any more.')
    if workflow.in_the_app(issue, handovers.current_step(issue)):
        raise ValidationError('An official is already handling this in the app.')
    key = generate_guest_key()
    link, _ = ReplyLink.objects.update_or_create(issue=issue, defaults={
        'key_hash': keyed_hash(key),
        'expires_at': timezone.now() + timedelta(days=REPLY_LINK_DAYS),
    })
    return key, link


def cancel_link(issue, *, actor):
    if not actor.is_reporter_of(issue):
        raise PermissionDenied('Only the reporter can cancel the private link.')
    ReplyLink.objects.filter(issue=issue).delete()


def find_issue(key):
    link = ReplyLink.objects.select_related('issue').filter(
        key_hash=keyed_hash(key or ''), expires_at__gt=timezone.now(), issue__is_hidden=False,
    ).first()
    if link is None:
        raise NotFound('This link does not work any more. Ask whoever sent it for a new one.')
    return link.issue


def possible_answers(issue):
    if not issue.is_open or workflow.in_the_app(issue, handovers.current_step(issue)):
        return []
    return [name for name, status in ANSWERS.items() if status != issue.status]


@transaction.atomic
def give_answer(key, *, answer, photo=None, note=''):
    issue = find_issue(key)
    services.lock(issue)
    find_issue(key)  # it may have been cancelled while we waited for the lock
    if answer not in ANSWERS:
        raise ValidationError('Choose "started" or "done".')
    if answer not in possible_answers(issue):
        raise ValidationError('This answer is not possible any more. Load the page again.')
    if answer == 'done' and photo is None:
        raise ValidationError('Add a photo of the finished work.')
    services.transition_issue_status(
        issue, to_status=ANSWERS[answer], note=workflow.clean_note(note), via_link=True,
        after_photo=photo if answer == 'done' else None,
    )
    return issue

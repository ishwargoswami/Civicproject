"""How officials and contractors get access: they ask, an administrator decides."""
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from accounts.models import JoinRequest, Organization, User
from core.permissions import is_contractor, is_official_or_admin
from notifications.services import send_notifications

AREA_FIELDS = ('area_name', 'area_latitude', 'area_longitude', 'area_radius_km')


def ask_to_join(user, **details):
    if is_official_or_admin(user) or is_contractor(user):
        raise ValidationError('Your account already has access.')
    try:
        with transaction.atomic():
            request = JoinRequest.objects.create(user=user, **details)
    except IntegrityError:
        raise ValidationError('Your last request is still waiting for an answer.')
    send_notifications(
        User.objects.filter(
            Q(role='admin') | Q(is_staff=True) | Q(is_superuser=True)
        ).values_list('pk', flat=True),
        kind='system_announcement', path='/dashboard/admin',
        title='Somebody asks to join',
        message=f'{user.full_name}: {request.get_kind_display()}, {request.organization_name}.',
    )
    return request


def _give_access(request):
    user = request.user
    area = {name: getattr(request, name) for name in AREA_FIELDS}
    if request.is_official:
        user.role, user.office, user.organization = 'official', request.kind, None
        user.position, user.department_name = request.position, request.organization_name
        for name, value in area.items():
            setattr(user, name, value)
    else:
        organization = Organization.objects.filter(
            name__iexact=request.organization_name).first()
        if organization is None:
            organization = Organization.objects.create(
                name=request.organization_name, kind=request.kind, **area)
        elif not organization.is_active:
            raise ValidationError('This organisation is switched off. Switch it on first.')
        user.role, user.organization, user.position = (
            'contractor', organization, request.position)
    user.is_verified = True
    user.save(update_fields=[
        'role', 'office', 'organization', 'position', 'department_name', 'is_verified',
        'updated_at', *AREA_FIELDS,
    ])


@transaction.atomic
def decide(request_id, *, admin, approve, note=''):
    request = JoinRequest.objects.select_for_update(of=('self',)).select_related('user').get(
        pk=request_id)
    note = str(note or '').strip()[:500]
    if request.status != 'waiting':
        raise ValidationError('This request already has an answer.')
    if not approve and not note:
        raise ValidationError('Say why, so they know what to change.')
    if approve:
        if not request.user.is_active:
            raise ValidationError('This account is suspended.')
        if is_official_or_admin(request.user) or is_contractor(request.user):
            raise ValidationError('This account already has access.')
        _give_access(request)
    request.status = 'approved' if approve else 'rejected'
    request.note, request.decided_by, request.decided_at = note, admin, timezone.now()
    request.save()
    send_notifications(
        {request.user_id}, kind='account_verified', path='/join',
        title='You can start now' if approve else 'Your request was not accepted',
        message='Your account is approved. Your work page is in the menu.' if approve
        else f'Reason: {note} You can send a new request.',
    )
    return request

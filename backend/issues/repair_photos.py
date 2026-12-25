"""Compares a repair photo with older ones. It warns; people decide."""
from ai.photo_match import is_same_picture, photo_print

from .models import Issue

# Newest first; enough to notice a picture that is used again and again.
OLDER_REPAIRS = 2000
REPORT_PHOTOS = 6


def _report_photos(issue):
    if issue.before_photo:
        yield issue.before_photo
    for row in issue.images.order_by('pk')[:REPORT_PHOTOS]:
        yield row.image


def _print_of_stored(photo):
    try:
        with photo.open('rb') as file:
            return photo_print(file)
    except OSError:
        return ''


def look_at_repair_photo(issue, photo):
    """Set the print and the warning on ``issue``; the caller saves it."""
    issue.after_photo_print = new = photo_print(photo)
    issue.after_photo_warning = ''
    if not new:
        return
    if any(is_same_picture(new, _print_of_stored(old)) for old in _report_photos(issue)):
        issue.after_photo_warning = 'same_as_report'
        return
    older = (
        Issue.objects.exclude(pk=issue.pk).exclude(after_photo_print='')
        .order_by('-resolved_at').values_list('after_photo_print', flat=True)[:OLDER_REPAIRS]
    )
    if any(is_same_picture(new, other) for other in older):
        issue.after_photo_warning = 'used_before'

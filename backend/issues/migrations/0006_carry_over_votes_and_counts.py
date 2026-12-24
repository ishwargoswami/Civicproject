from django.db import migrations
from django.db.models import Count, Q

from issues.identity import generate_tracking_code

BATCH = 500


def carry_over(apps, schema_editor):
    """Votes become supports, reporters and supporters become followers, totals are stored."""
    Issue = apps.get_model('issues', 'Issue')
    Vote = apps.get_model('issues', 'IssueVote')
    Support = apps.get_model('issues', 'IssueSupport')
    Subscription = apps.get_model('issues', 'IssueSubscription')

    Support.objects.bulk_create(
        (Support(issue_id=v.issue_id, user_id=v.user_id) for v in Vote.objects.iterator()),
        batch_size=BATCH, ignore_conflicts=True,
    )
    Subscription.objects.bulk_create(
        (Subscription(issue_id=s.issue_id, user_id=s.user_id)
         for s in Support.objects.iterator()),
        batch_size=BATCH, ignore_conflicts=True,
    )

    Subscription.objects.bulk_create(
        (Subscription(issue_id=i.pk, user_id=i.reported_by_id)
         for i in Issue.objects.exclude(reported_by=None).iterator()),
        batch_size=BATCH, ignore_conflicts=True,
    )

    codes = set()
    pending = []
    fields = ['tracking_code', 'supporter_count', 'comment_count']
    issues = Issue.objects.annotate(
        n_support=Count('supports', distinct=True),
        n_comment=Count('comments', filter=Q(comments__is_approved=True), distinct=True),
    ).order_by()
    for issue in list(issues):
        code = generate_tracking_code()
        while code in codes:
            code = generate_tracking_code()
        codes.add(code)
        issue.tracking_code = code
        issue.supporter_count = issue.n_support
        issue.comment_count = issue.n_comment
        pending.append(issue)
    Issue.objects.bulk_update(pending, fields, batch_size=BATCH)


class Migration(migrations.Migration):
    dependencies = [('issues', '0005_guest_reports_and_counts')]
    operations = [migrations.RunPython(carry_over, migrations.RunPython.noop)]

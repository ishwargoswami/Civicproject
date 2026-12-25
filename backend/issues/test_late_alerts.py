"""Who hears that a target date has passed, and when."""
from datetime import timedelta
from io import StringIO

from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from notifications.models import Notification

from .late_alerts import send_late_alerts
from .models import Handover
from .test_handovers import Base


class LateAlertTests(Base):
    def late(self, issue, days, **extra):
        now = timezone.now()
        Handover.objects.filter(issue=issue, ended_at=None).update(
            target_at=now - timedelta(days=days), **extra)
        Notification.objects.all().delete()

    def told(self):
        people = sorted(Notification.objects.values_list('recipient__username', flat=True))
        Notification.objects.all().delete()
        return people

    def test_the_holder_first_and_the_giver_two_days_later(self):
        issue = self.with_abc()
        self.assertEqual(send_late_alerts(), 0)
        self.late(issue, 1)
        send_late_alerts()
        self.assertEqual(self.told(), ['worker'])
        send_late_alerts()
        self.assertEqual(self.told(), [])
        self.late(issue, 3)
        send_late_alerts()
        note = Notification.objects.get()
        self.assertEqual(note.recipient, self.officer)
        self.assertIn('ABC Works has had this since', note.message)
        self.told()
        self.assertEqual(send_late_alerts(), 0)

    def test_an_official_is_followed_up_by_the_one_who_forwarded_it(self):
        issue = self.issue()
        self.take(self.rep, issue)
        self.act(self.rep, issue, 'forward', official=self.officer.pk)
        self.late(issue, 3)
        send_late_alerts()
        self.assertEqual(self.told(), ['officer', 'rep'])

    def test_somebody_who_took_it_alone_has_no_giver(self):
        issue = self.issue()
        self.take(self.officer, issue)
        self.late(issue, 9)
        send_late_alerts()
        self.assertEqual(self.told(), ['officer'])
        self.assertEqual(send_late_alerts(), 0)

    def test_after_a_failed_repair_the_citizen_is_not_the_giver(self):
        issue = self.with_abc()
        from .test_handovers import photo
        self.act(self.worker, issue, 'finish', photo=photo())
        self.act(self.asha, issue, 'verify', actually_fixed=False)
        self.late(issue, 3)
        send_late_alerts()
        self.assertEqual(self.told(), ['officer', 'worker'])

    def test_explaining_a_delay_quiets_the_holder_but_not_the_giver(self):
        issue = self.with_abc()
        self.late(issue, 1)
        soon = timezone.localdate() + timedelta(days=5)
        self.act(self.worker, issue, 'delay', note='Rain', expected_on=soon.isoformat())
        self.late(issue, 3)
        send_late_alerts()
        self.assertIn('Rain', Notification.objects.get().message)
        self.assertEqual(self.told(), ['officer'])
        self.late(issue, 9, expected_on=timezone.localdate() - timedelta(days=1))
        send_late_alerts()
        self.assertEqual(self.told(), ['worker'])

    def test_finished_hidden_and_outside_work_stays_quiet(self):
        done, hidden, told = self.with_abc(), self.with_abc(), self.issue()
        for issue in (done, hidden):
            self.late(issue, 9)
        Handover.objects.filter(issue=done).update(ended_at=timezone.now())
        hidden.refresh_from_db()
        hidden.is_hidden = True
        hidden.save()
        Handover.objects.create(issue=told, step='officer', source='reporter',
                                target_at=timezone.now() - timedelta(days=9))
        self.assertEqual(send_late_alerts(), 0)

    def test_the_command_and_an_ordinary_visit_both_check(self):
        self.late(self.with_abc(), 1)
        out = StringIO()
        call_command('send_late_alerts', stdout=out)
        self.assertIn('Found 1', out.getvalue())
        self.late(self.with_abc(), 1)
        with override_settings(LATE_ALERT_EVERY_MINUTES=15):
            cache.clear()
            self.client.get('/api/issues/')
            self.assertEqual(self.told(), ['worker'])
            self.late(self.with_abc(), 1)
            self.client.get('/api/issues/')  # not again within the quarter of an hour
            self.assertEqual(self.told(), [])

"""Local area, the handover chain, the contractor's queue and the public record."""
import io
from datetime import timedelta

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import Organization
from notifications.models import Notification

from .models import Handover, Issue, IssueCategory
from .test_citizen_flow import make_user

MANDVI_KUTCH = (22.83, 69.35)
MANDVI_SURAT = (21.25, 73.30)
AHMEDABAD = (23.02, 72.57)


def photo():
    data = io.BytesIO()
    Image.effect_noise((320, 240), 60).convert('RGB').save(data, 'JPEG')
    return SimpleUploadedFile('done.jpg', data.getvalue(), 'image/jpeg')


def spot(place, accuracy=10):
    """Where the phone says it was when it took the photo."""
    return f'{place[0]},{place[1]},{accuracy}'


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.asha = make_user('asha')
        self.rep = make_user('rep', 'official', is_verified=True, office='representative')
        self.officer = make_user('officer', 'official', is_verified=True)
        self.other = make_user('other', 'official', is_verified=True)
        self.abc = Organization.objects.create(name='ABC Works')
        self.xyz = Organization.objects.create(name='XYZ Works')
        self.worker = make_user('worker', 'contractor', is_verified=True, organization=self.abc)
        self.rival = make_user('rival', 'contractor', is_verified=True, organization=self.xyz)

    def client_for(self, user=None, **headers):
        client = APIClient(**headers)
        if user:
            client.force_authenticate(user)
        return client

    def issue(self, place=AHMEDABAD, **extra):
        extra.setdefault('reported_by', self.asha)
        return Issue.objects.create(
            title='t', description='d', category=IssueCategory.objects.get(slug='garbage'),
            latitude=place and place[0], longitude=place and place[1], **extra)

    def act(self, user, issue, action, status=200, **data):
        kind = 'multipart' if 'photo' in data else 'json'
        if 'photo' in data:
            data.setdefault('photo_spot', spot((issue.latitude, issue.longitude)))
        res = self.client_for(user).post(f'/api/issues/{issue.pk}/{action}/', data, format=kind)
        self.assertEqual(res.status_code, status, res.data)
        return res.data

    def take(self, user, issue, status=200):
        res = self.client_for(user).post(f'/api/auth/officials/issues/{issue.pk}/assign/')
        self.assertEqual(res.status_code, status, res.data)

    def with_abc(self, **extra):
        issue = self.issue(**extra)
        self.take(self.officer, issue)
        self.act(self.officer, issue, 'forward', organization=self.abc.pk)
        return issue

    def actions(self, user, issue):
        return set(self.client_for(user).get(f'/api/issues/{issue.pk}/').data['actions'])


class LocalAreaTests(Base):
    def test_list_and_numbers_stay_in_the_area(self):
        here = self.issue(MANDVI_KUTCH)
        self.issue(MANDVI_SURAT)
        self.issue(AHMEDABAD)
        area = {'lat': MANDVI_KUTCH[0], 'lng': MANDVI_KUTCH[1], 'radius': 25}
        near = self.client.get('/api/issues/', area).data
        self.assertEqual([row['id'] for row in near['results']], [str(here.pk)])
        self.assertEqual(self.client.get('/api/issues/').data['count'], 3)
        self.assertEqual(self.client.get('/api/issues/stats/', area).data['total_issues'], 1)
        self.assertEqual(self.client.get('/api/issues/stats/').data['total_issues'], 3)

    def test_area_widens_only_when_there_is_little_to_show(self):
        point = {'lat': 22.83, 'lng': 69.35}
        self.assertEqual(
            self.client.get('/api/issues/around/', point).data, {'radius': 100, 'count': 0})
        cache.clear()
        for _ in range(5):
            self.issue((22.83, 69.55))  # about 20 km away
        self.assertEqual(
            self.client.get('/api/issues/around/', point).data, {'radius': 25, 'count': 5})

    def test_bad_place_is_a_clear_error(self):
        for bad in ({'lat': 'x', 'lng': 1}, {'lat': 95, 'lng': 1},
                    {'lat': 1, 'lng': 1, 'radius': 900}):
            for url in ('/api/issues/', '/api/issues/stats/', '/api/issues/records/'):
                self.assertEqual(self.client.get(url, bad).status_code, 400)
        self.assertEqual(self.client.get('/api/issues/around/').status_code, 400)

    def test_official_queue_and_options_follow_the_service_area(self):
        for person in (self.officer, self.other):
            person.area_latitude, person.area_longitude = MANDVI_KUTCH
        self.other.area_latitude, self.other.area_longitude = MANDVI_SURAT
        self.officer.save()
        self.other.save()
        self.abc.area_latitude, self.abc.area_longitude = MANDVI_SURAT
        self.abc.save()
        here = self.issue(MANDVI_KUTCH)
        self.issue(MANDVI_SURAT)
        client = self.client_for(self.officer)
        rows = client.get('/api/auth/officials/unassigned-issues/').data['results']
        self.assertEqual([row['id'] for row in rows], [str(here.pk)])
        self.assertEqual(
            client.get('/api/auth/officials/dashboard/stats/').data['unassigned'], 1)
        options = client.get(f'/api/auth/officials/issues/{here.pk}/handover-options/').data
        self.assertEqual([o['id'] for o in options['officials']], [self.rep.pk])
        self.assertEqual([o['id'] for o in options['organizations']], [self.xyz.pk])


class ChainTests(Base):
    def test_whole_chain_from_representative_to_confirmed(self):
        issue = self.issue()
        self.take(self.rep, issue)
        self.assertNotIn('give_work', self.actions(self.rep, issue))
        self.act(self.rep, issue, 'forward', status=403, organization=self.abc.pk)
        self.act(self.rep, issue, 'forward', official=self.officer.pk, note='Please repair')
        self.act(self.officer, issue, 'forward', organization=self.abc.pk)
        self.act(self.worker, issue, 'start')
        self.act(self.worker, issue, 'finish', status=400)
        done = self.act(self.worker, issue, 'finish', photo=photo())
        self.assertEqual(done['status'], 'resolved')
        self.assertTrue(done['after_photo'])
        self.assertEqual(
            [(s['step'], s['holder'], s['outcome']) for s in done['handovers']],
            [('representative', 'Rep Patel', 'forwarded'), ('officer', 'Officer Patel', 'forwarded'),
             ('contractor', 'ABC Works', 'finished')])
        self.assertIsNone(done['with_now'])
        self.act(self.asha, issue, 'verify', actually_fixed=True)
        issue.refresh_from_db()
        self.assertEqual(issue.status, 'closed')

    def test_failed_repair_returns_to_the_same_contractor(self):
        issue = self.with_abc()
        self.act(self.worker, issue, 'finish', photo=photo())
        Notification.objects.all().delete()
        self.act(self.asha, issue, 'verify', actually_fixed=False)
        first, second = Handover.objects.filter(organization=self.abc)
        self.assertTrue(first.repair_failed)
        self.assertIsNone(second.ended_at)
        self.assertTrue(Notification.objects.filter(recipient=self.worker).exists())

    def test_nobody_can_take_or_move_what_someone_else_has(self):
        issue = self.issue()
        self.take(self.officer, issue)
        self.take(self.other, issue, status=403)
        self.act(self.other, issue, 'forward', status=403, official=self.rep.pk)
        self.act(self.other, issue, 'update_status', status=403)
        self.act(self.asha, issue, 'forward', status=403, official=self.rep.pk)
        self.act(self.officer, issue, 'forward', organization=self.abc.pk)
        self.act(self.rival, issue, 'start', status=403)
        self.act(self.rival, issue, 'finish', status=403, photo=photo())
        self.act(self.officer, issue, 'forward', organization=self.xyz.pk)
        self.act(self.rival, issue, 'start')

    def test_unverified_or_inactive_contractor_can_do_nothing(self):
        issue = self.with_abc()
        self.worker.is_verified = False
        self.worker.save()
        self.act(self.worker, issue, 'start', status=403)
        self.assertEqual(
            self.client_for(self.worker).get('/api/auth/officials/jobs/').status_code, 403)

    def test_sent_back_needs_a_reason_and_returns_to_the_officer(self):
        issue = self.with_abc()
        self.act(self.worker, issue, 'start')
        self.act(self.worker, issue, 'send-back', status=400)
        data = self.act(self.worker, issue, 'send-back', note='Needs a road closure')
        self.assertEqual((data['with_now']['holder'], data['status']),
                         ('Officer Patel', 'assigned'))
        self.assertEqual(data['handovers'][-2]['outcome'], 'sent_back')

    def test_delay_is_public_and_does_not_move_the_target(self):
        issue = self.with_abc()
        target = Handover.objects.get(issue=issue, ended_at=None).target_at
        soon = (timezone.localdate() + timedelta(days=9)).isoformat()
        self.act(self.worker, issue, 'delay', status=400, note='Rain', expected_on='2020-01-01')
        self.act(self.worker, issue, 'delay', status=400, note='', expected_on=soon)
        self.act(self.rival, issue, 'delay', status=403, note='Rain', expected_on=soon)
        self.act(self.worker, issue, 'delay', note='Rain', expected_on=soon)
        step = APIClient().get(f'/api/issues/{issue.pk}/').data['with_now']
        self.assertEqual((step['delay_reason'], step['expected_on']), ('Rain', soon))
        self.assertEqual(Handover.objects.get(issue=issue, ended_at=None).target_at, target)

    def test_earlier_holders_may_remind_once_a_day_when_late(self):
        issue = self.with_abc()
        self.act(self.officer, issue, 'remind', status=403)
        Handover.objects.filter(issue=issue, ended_at=None).update(
            target_at=timezone.now() - timedelta(days=1))
        self.act(self.other, issue, 'remind', status=403)
        self.act(self.officer, issue, 'remind')
        self.act(self.officer, issue, 'remind', status=403)
        self.assertTrue(Notification.objects.filter(
            recipient=self.worker, title__startswith='Reminder').exists())


class WithoutOfficialsTests(Base):
    """The app must be useful before any office joins."""

    def report(self):
        res = APIClient().post('/api/issues/', {
            'title': 'Dark street', 'description': 'Lamp out', 'category': 'streetlight',
            'latitude': 23.02, 'longitude': 72.57}, format='json')
        return Issue.objects.get(pk=res.data['id']), self.client_for(
            HTTP_X_REPORT_KEY=res.data['guest_key'])

    def test_guest_records_who_was_told_and_it_never_counts(self):
        issue, guest = self.report()
        url = f'/api/issues/{issue.pk}/record-step/'
        today = timezone.localdate().isoformat()
        body = {'step': 'officer', 'told_on': today, 'note': 'At the front desk'}
        self.assertEqual(APIClient().post(url, body, format='json').status_code, 403)
        self.assertEqual(
            guest.post(url, {**body, 'told_on': '2020-01-01'}, format='json').status_code, 400)
        self.assertEqual(guest.post(url, {**body, 'step': 'x'}, format='json').status_code, 400)
        res = guest.post(url, body, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        step = res.data['with_now']
        self.assertEqual((step['source'], step['holder'], step['target_at']),
                         ('reporter', 'Municipal or panchayat officer', None))
        self.assertEqual(APIClient().get('/api/issues/records/').data['steps'], [])

        self.take(self.officer, issue)
        self.assertEqual(guest.post(url, body, format='json').status_code, 400)

    def test_reporter_closes_a_repaired_issue_with_a_confirmed_fix(self):
        issue, guest = self.report()
        self.assertEqual(
            APIClient().post(f'/api/issues/{issue.pk}/fixed/').status_code, 403)
        res = guest.post(f'/api/issues/{issue.pk}/fixed/', {'photo': photo(), 'photo_spot': spot(AHMEDABAD)})
        self.assertEqual((res.status_code, res.data['status']), (200, 'closed'), res.data)
        self.assertEqual(APIClient().get('/api/issues/stats/').data['confirmed_fixes'], 1)
        self.assertEqual(guest.post(f'/api/issues/{issue.pk}/fixed/').status_code, 400)


class QueueAndRecordTests(Base):
    def test_queue_is_danger_then_wait_then_support(self):
        newer = self.with_abc()
        old = self.with_abc()
        urgent = self.with_abc(priority='critical', priority_confirmed=True)
        popular = self.with_abc()
        Issue.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=5))
        Issue.objects.filter(pk=popular.pk).update(supporter_count=9)
        order = [str(i.pk) for i in (urgent, old, popular, newer)]
        jobs = self.client_for(self.worker).get('/api/auth/officials/jobs/').data['results']
        self.assertEqual([row['id'] for row in jobs], order)
        public = APIClient().get('/api/issues/', {'organization': self.abc.pk}).data['results']
        self.assertEqual([row['id'] for row in public], order)
        places = [APIClient().get(f'/api/issues/{pk}/').data['queue'] for pk in order]
        self.assertEqual(places, [{'position': n, 'total': 4} for n in (1, 2, 3, 4)])

        self.act(self.worker, newer, 'start', status=400)
        self.act(self.worker, newer, 'start', note='Same street as the first job')
        self.act(self.worker, urgent, 'start')

    def test_only_an_official_can_move_an_issue_up_the_queue(self):
        first = self.with_abc()
        pushy = self.issue(priority='critical')
        self.take(self.officer, pushy)
        self.act(self.officer, pushy, 'forward', organization=self.abc.pk)
        detail = f'/api/issues/{pushy.pk}/'
        self.assertEqual(APIClient().get(detail).data['queue']['position'], 2)

        reporter = self.client_for(self.asha)
        res = reporter.patch(detail, {'priority': 'high'}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(APIClient().get(detail).data['queue']['position'], 2)
        other = self.client_for(self.other)
        self.assertEqual(
            other.patch(detail, {'priority': 'critical'}, format='json').status_code, 403)

        # Agreeing with the reporter counts, even though nothing visible changes.
        self.client_for(self.officer).patch(detail, {'priority': 'high'}, format='json')
        self.assertEqual(APIClient().get(detail).data['queue']['position'], 1)
        res = reporter.patch(detail, {'priority': 'critical'}, format='json')
        self.assertEqual(res.status_code, 403)
        first.refresh_from_db()
        self.assertFalse(first.priority_confirmed)

    def test_equal_jobs_go_in_the_order_they_were_reported(self):
        day = timezone.now().replace(hour=6, minute=0)
        jobs = [self.with_abc() for _ in range(6)]
        for minute, job in enumerate(jobs):
            Issue.objects.filter(pk=job.pk).update(created_at=day.replace(minute=minute))
        places = [APIClient().get(f'/api/issues/{job.pk}/').data['queue']['position'] for job in jobs]
        self.assertEqual(places, [1, 2, 3, 4, 5, 6])
        queue = APIClient().get(f'/api/issues/?organization={self.abc.pk}').data['results']
        self.assertEqual([row['id'] for row in queue], [str(job.pk) for job in jobs])

    def test_giving_out_work_confirms_how_urgent_it_is(self):
        issue = self.issue()
        self.take(self.officer, issue)
        self.act(self.officer, issue, 'forward', organization=self.abc.pk, priority='critical')
        issue.refresh_from_db()
        self.assertEqual((issue.priority, issue.priority_confirmed), ('critical', True))

    def test_record_needs_enough_turns_and_counts_late_ones(self):
        now = timezone.now()

        def turn(days, **extra):
            Handover.objects.create(
                issue=self.issue(), step='contractor', organization=self.abc,
                started_at=now - timedelta(days=days), target_at=now - timedelta(days=days - 2),
                ended_at=now, outcome='finished', **extra)

        for days in (1, 1, 1, 6):
            turn(days)
        row = APIClient().get('/api/issues/records/').data['organizations'][0]
        self.assertEqual((row['done'], row['average_days']), (4, None))
        cache.clear()
        turn(6, repair_failed=True)
        self.with_abc()
        row = APIClient().get('/api/issues/records/').data['organizations'][0]
        self.assertEqual(
            (row['done'], row['waiting'], row['average_days'], row['on_time_percent'],
             row['repairs_failed']), (5, 1, 3.0, 60, 1))
        cache.clear()
        far = APIClient().get('/api/issues/records/', {'lat': 22.83, 'lng': 69.35}).data
        self.assertEqual(far['organizations'], [])

    def test_detail_queries_do_not_grow_with_the_queue(self):
        issue = self.with_abc()
        client = APIClient()
        with self.assertNumQueries(6):
            client.get(f'/api/issues/{issue.pk}/')
        for _ in range(6):
            self.with_abc()
        with self.assertNumQueries(6):
            client.get(f'/api/issues/{issue.pk}/')

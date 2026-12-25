"""Phase 1 core-loop tests for backend/issues.

Covers:
- Issue creation SLA + initial IssueStatusHistory row
- Reversible category/status migration smoke test
- IssueSupport uniqueness, idempotent repeat, and own-only unsupport
- Official-only status transitions + history audit trail
- Reporter/supporter fix verification (Yes closes for reporter, stays resolved for supporter, No reopens, non-resolved 400, repeat 400)
- Haversine nearby duplicate check + parameter validation
- Upload validation (bad file 400) and non-PII serializer guarantee
"""
import importlib
import io
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from .constants import SLA_DAYS_BY_CATEGORY
from .models import Issue, IssueCategory, IssueStatusHistory, IssueSupport, IssueVerification

User = get_user_model()


def _make_png_file(name='photo.png'):
    buf = io.BytesIO()
    Image.new('RGB', (10, 10), color=(255, 0, 0)).save(buf, format='PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


class CoreLoopIssueTests(TestCase):
    def setUp(self):
        self.media_dir = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(self.media_dir, ignore_errors=True))

        self.client = APIClient()
        self.citizen = User.objects.create_user(
            username='citizen1',
            email='citizen1@private.example.com',
            phone_number='+919876543210',
            password='test-pass-123',
            first_name='Asha',
            last_name='Patel',
            role='citizen',
        )
        self.supporter = User.objects.create_user(
            username='citizen2',
            email='citizen2@private.example.com',
            phone_number='+919811112222',
            password='test-pass-123',
            first_name='Ravi',
            last_name='Shah',
            role='citizen',
        )
        self.outsider = User.objects.create_user(
            username='outsider',
            email='outsider@private.example.com',
            password='test-pass-123',
            first_name='Neha',
            last_name='Mehta',
            role='citizen',
        )
        self.official = User.objects.create_user(
            username='official1',
            email='official1@private.example.com',
            password='test-pass-123',
            first_name='Ward',
            last_name='Officer',
            role='official',
            is_verified=True,
        )
        self.unverified_official = User.objects.create_user(
            username='official_unverified',
            email='unverified@private.example.com',
            password='test-pass-123',
            first_name='Pending',
            last_name='Officer',
            role='official',
            is_verified=False,
        )
        self.admin_user = User.objects.create_user(
            username='admin1',
            email='admin1@private.example.com',
            password='test-pass-123',
            first_name='Platform',
            last_name='Admin',
            role='admin',
            is_verified=False,
        )
        self.pothole_cat = IssueCategory.objects.get(slug='road_pothole')
        self.garbage_cat = IssueCategory.objects.get(slug='garbage')
        self.client.force_authenticate(self.citizen)

    def test_create_issue_sets_sla_and_initial_history_row(self):
        before = timezone.now()
        response = self.client.post(
            '/api/issues/',
            {
                'title': 'Pothole near sector 7',
                'description': 'Large pothole on the main road',
                'category': 'road_pothole',
                'priority': 'high',
                'area': 'Sector 7',
                'address': 'Sector 7, Gandhinagar',
                'latitude': '23.215600',
                'longitude': '72.636900',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['status'], 'reported')
        self.assertEqual(response.data['category'], 'road_pothole')
        self.assertEqual(response.data['supporter_count'], 0)

        issue = Issue.objects.get(pk=response.data['id'])
        expected_days = SLA_DAYS_BY_CATEGORY['road_pothole']
        self.assertIsNotNone(issue.sla_due_at)
        delta_days = (issue.sla_due_at - before).total_seconds() / 86400.0
        self.assertAlmostEqual(delta_days, expected_days, delta=0.1)

        history = list(IssueStatusHistory.objects.filter(issue=issue))
        self.assertEqual(len(history), 1)
        self.assertIsNone(history[0].from_status)
        self.assertEqual(history[0].to_status, 'reported')
        self.assertEqual(history[0].actor, self.citizen)

    def test_legacy_category_id_still_resolves_on_create_and_list(self):
        legacy_cat = IssueCategory.objects.create(
            name='Legacy Infra', slug='infrastructure', is_active=False
        )
        response = self.client.post(
            '/api/issues/',
            {
                'title': 'Broken curb',
                'description': 'Curb crumbled',
                'category': legacy_cat.id,
                'priority': 'medium',
                'address': 'Main Rd',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['category'], 'road_pothole')

        listing = self.client.get('/api/issues/')
        self.assertEqual(listing.status_code, 200)
        results = listing.data.get('results', listing.data)
        self.assertTrue(any(item['title'] == 'Broken curb' for item in results))

    def test_reporter_cannot_self_resolve_via_patch(self):
        issue = Issue.objects.create(
            title='Broken streetlight',
            description='Dark stretch',
            category=self.pothole_cat,
            address='Sector 7',
            reported_by=self.citizen,
        )
        response = self.client.patch(
            f'/api/issues/{issue.id}/', {'status': 'resolved'}, format='json'
        )
        self.assertEqual(response.status_code, 200)
        issue.refresh_from_db()
        self.assertEqual(issue.status, 'reported')

    def test_support_once_idempotent_and_unsupport_own_only(self):
        issue = Issue.objects.create(
            title='Overflowing bin',
            description='Smells bad',
            category=self.garbage_cat,
            address='Sector 4',
            reported_by=self.citizen,
        )

        # DB unique constraint check (savepoint so outer TestCase atomic block stays valid)
        IssueSupport.objects.create(issue=issue, user=self.citizen)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                IssueSupport.objects.create(issue=issue, user=self.citizen)

        # Second user supports via API + idempotent repeat
        self.client.force_authenticate(self.supporter)
        res1 = self.client.post(f'/api/issues/{issue.id}/support/')
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(res1.data['supporter_count'], 2)
        self.assertTrue(res1.data['supported'])

        res2 = self.client.post(f'/api/issues/{issue.id}/support/')
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(res2.data['supporter_count'], 2)
        self.assertFalse(res2.data['created'])

        # Anonymous can read supporter_count
        anon = APIClient()
        detail = anon.get(f'/api/issues/{issue.id}/')
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data['supporter_count'], 2)

        # Anonymous cannot support
        self.assertEqual(anon.post(f'/api/issues/{issue.id}/support/').status_code, 401)

        # Outsider unsupporting removes nothing
        self.client.force_authenticate(self.outsider)
        out_res = self.client.post(f'/api/issues/{issue.id}/unsupport/')
        self.assertEqual(out_res.status_code, 200)
        self.assertEqual(out_res.data['supporter_count'], 2)

        # Supporter removes only own support
        self.client.force_authenticate(self.supporter)
        del_res = self.client.delete(f'/api/issues/{issue.id}/support/')
        self.assertEqual(del_res.status_code, 200)
        self.assertEqual(del_res.data['supporter_count'], 1)
        self.assertTrue(
            IssueSupport.objects.filter(issue=issue, user=self.citizen).exists()
        )

    def test_official_only_transitions_and_ordered_timeline(self):
        create_res = self.client.post(
            '/api/issues/',
            {
                'title': 'Drain blocked',
                'description': 'Water pooling',
                'category': 'water_drainage',
                'address': 'Ward 2',
            },
            format='json',
        )
        issue_id = create_res.data['id']

        # Citizen cannot transition status
        forbidden = self.client.post(
            f'/api/issues/{issue_id}/update_status/',
            {'status': 'resolved'},
            format='json',
        )
        self.assertEqual(forbidden.status_code, 403)

        # Official assigns, starts, and resolves with official_token
        self.client.force_authenticate(self.official)
        r1 = self.client.post(
            f'/api/issues/{issue_id}/update_status/',
            {
                'status': 'assigned',
                'assigned_to': self.official.id,
                'official_token': 'AMC-2026-101',
                'note': 'Assigned to ward team',
            },
            format='json',
        )
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.data['issue']['official_token'], 'AMC-2026-101')

        r2 = self.client.post(
            f'/api/issues/{issue_id}/update_status/',
            {'status': 'resolved', 'note': 'Drain cleared'},
            format='json',
        )
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.data['status'], 'resolved')

        timeline_res = APIClient().get(f'/api/issues/{issue_id}/timeline/')
        self.assertEqual(timeline_res.status_code, 200)
        statuses = [row['to_status'] for row in timeline_res.data]
        self.assertEqual(statuses, ['reported', 'assigned', 'resolved'])
        self.assertIsNone(timeline_res.data[0]['from_status'])
        self.assertEqual(timeline_res.data[1]['from_status'], 'reported')
        self.assertEqual(timeline_res.data[2]['from_status'], 'assigned')

    def test_verification_flow_non_resolved_reopen_supporter_and_reporter_close(self):
        with override_settings(MEDIA_ROOT=self.media_dir):
            create_res = self.client.post(
                '/api/issues/',
                {
                    'title': 'Dark street',
                    'description': 'Pole lamp out',
                    'category': 'streetlight',
                    'address': 'Lane 9',
                },
                format='json',
            )
            issue_id = create_res.data['id']

            # Non-resolved verify -> 400
            bad = self.client.post(
                f'/api/issues/{issue_id}/verify/',
                {'actually_fixed': True},
                format='json',
            )
            self.assertEqual(bad.status_code, 400)

            # Second user becomes supporter
            self.client.force_authenticate(self.supporter)
            self.client.post(f'/api/issues/{issue_id}/support/')

            # Official resolves
            self.client.force_authenticate(self.official)
            self.client.post(
                f'/api/issues/{issue_id}/update_status/',
                {'status': 'resolved'},
                format='json',
            )

            # Outsider (neither reporter nor supporter) -> 403
            self.client.force_authenticate(self.outsider)
            outsider_res = self.client.post(
                f'/api/issues/{issue_id}/verify/',
                {'actually_fixed': True},
                format='json',
            )
            self.assertEqual(outsider_res.status_code, 403)

            # Supporter says Yes -> recorded, does NOT close alone
            self.client.force_authenticate(self.supporter)
            sup_yes = self.client.post(
                f'/api/issues/{issue_id}/verify/',
                {'actually_fixed': True, 'note': 'Looks lit'},
                format='json',
            )
            self.assertEqual(sup_yes.status_code, 200)
            self.assertEqual(sup_yes.data['status'], 'resolved')

            # Repeat in same resolution cycle -> 400
            sup_repeat = self.client.post(
                f'/api/issues/{issue_id}/verify/',
                {'actually_fixed': True},
                format='json',
            )
            self.assertEqual(sup_repeat.status_code, 400)

            # Reporter says No with photo -> reopens + history entry
            self.client.force_authenticate(self.citizen)
            rep_no = self.client.post(
                f'/api/issues/{issue_id}/verify/',
                {
                    'actually_fixed': 'false',
                    'note': 'Still dark at night',
                    'photo': _make_png_file('still-dark.png'),
                    'photo_spot': '23.2156,72.6369,10',
                },
                format='multipart',
            )
            self.assertEqual(rep_no.status_code, 200)
            self.assertEqual(rep_no.data['status'], 'reopened')

            # Official resolves again (cycle 2), reporter confirms Yes -> closed
            self.client.force_authenticate(self.official)
            self.client.post(
                f'/api/issues/{issue_id}/update_status/',
                {'status': 'resolved', 'note': 'Replaced ballast'},
                format='json',
            )
            self.client.force_authenticate(self.citizen)
            rep_yes = self.client.post(
                f'/api/issues/{issue_id}/verify/',
                {'actually_fixed': True, 'note': 'Working now'},
                format='json',
            )
            self.assertEqual(rep_yes.status_code, 200)
            self.assertEqual(rep_yes.data['status'], 'closed')
            self.assertEqual(
                IssueVerification.objects.filter(issue_id=issue_id).count(), 3
            )

    def test_nearby_duplicate_check_and_param_validation(self):
        # Reference point: 23.215600, 72.636900
        near = Issue.objects.create(
            title='Near pothole',
            description='50m away',
            category=self.pothole_cat,
            status='reported',
            latitude=23.216000,
            longitude=72.636900,
            address='Near spot',
            reported_by=self.citizen,
        )
        IssueSupport.objects.create(issue=near, user=self.supporter)

        # Far pothole (~1.1km away) -> excluded
        Issue.objects.create(
            title='Far pothole',
            description='1km away',
            category=self.pothole_cat,
            status='reported',
            latitude=23.226000,
            longitude=72.636900,
            address='Far spot',
            reported_by=self.citizen,
        )
        # Other category nearby -> excluded
        Issue.objects.create(
            title='Near garbage',
            description='Different category',
            category=self.garbage_cat,
            status='reported',
            latitude=23.215700,
            longitude=72.636900,
            address='Near spot',
            reported_by=self.citizen,
        )
        # Closed issue nearby -> excluded
        Issue.objects.create(
            title='Closed pothole',
            description='Already closed',
            category=self.pothole_cat,
            status='closed',
            latitude=23.215650,
            longitude=72.636900,
            address='Near spot',
            reported_by=self.citizen,
        )

        anon = APIClient()
        res = anon.get(
            '/api/issues/nearby/',
            {'lat': '23.2156', 'lng': '72.6369', 'category': 'road_pothole', 'radius_m': '200'},
        )
        self.assertEqual(res.status_code, 200)
        results = res.data.get('results', res.data)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['id'], str(near.id))
        self.assertEqual(results[0]['supporter_count'], 1)
        self.assertLessEqual(results[0]['distance_m'], 200.0)

        # Invalid/missing params -> 400
        self.assertEqual(anon.get('/api/issues/nearby/').status_code, 400)
        self.assertEqual(
            anon.get(
                '/api/issues/nearby/',
                {'lat': '999', 'lng': '72.6', 'category': 'road_pothole'},
            ).status_code,
            400,
        )
        self.assertEqual(
            anon.get(
                '/api/issues/nearby/',
                {'lat': '23.2', 'lng': '72.6', 'category': 'not_a_category'},
            ).status_code,
            400,
        )

    def test_upload_validation_and_no_private_user_data_exposed(self):
        with override_settings(MEDIA_ROOT=self.media_dir):
            bad_file = SimpleUploadedFile(
                'evil.txt', b'not an image', content_type='text/plain'
            )
            bad_res = self.client.post(
                '/api/issues/',
                {
                    'title': 'Bad upload',
                    'description': 'Should fail',
                    'category': 'garbage',
                    'images': [bad_file],
                },
                format='multipart',
            )
            self.assertEqual(bad_res.status_code, 400)

            good_res = self.client.post(
                '/api/issues/',
                {
                    'title': 'Good upload',
                    'description': 'Valid PNG',
                    'category': 'garbage',
                    'images': [_make_png_file('valid.png')],
                    'photo_spot': ['23.2156,72.6369,10'],
                    'latitude': 23.2156,
                    'longitude': 72.6369,
                },
                format='multipart',
            )
            self.assertEqual(good_res.status_code, 201)

        # Public listing + timeline must never expose user email or phone
        anon = APIClient()
        list_body = str(anon.get('/api/issues/').data)
        self.assertNotIn('citizen1@private.example.com', list_body)
        self.assertNotIn('+919876543210', list_body)

        issue_id = good_res.data['id']
        timeline_body = str(anon.get(f'/api/issues/{issue_id}/timeline/').data)
        self.assertNotIn('citizen1@private.example.com', timeline_body)
        self.assertNotIn('+919876543210', timeline_body)

    def test_category_and_status_migration_smoke(self):
        mig_module = importlib.import_module(
            'issues.migrations.0003_canonical_categories_and_status'
        )
        from django.apps import apps

        legacy_cat = IssueCategory.objects.create(
            name='Sanitation Legacy', slug='sanitation', is_active=True
        )
        legacy_issue = Issue.objects.create(
            title='Legacy garbage',
            description='Migrates to garbage',
            category=legacy_cat,
            status='open',
            address='Old ward',
            reported_by=self.citizen,
        )

        mig_module.forwards(apps, connection.schema_editor())
        legacy_issue.refresh_from_db()
        self.assertEqual(legacy_issue.category.slug, 'garbage')
        self.assertEqual(legacy_issue.status, 'reported')
        self.assertIsNotNone(legacy_issue.sla_due_at)

        mig_module.backwards(apps, connection.schema_editor())
        legacy_issue.refresh_from_db()
        self.assertEqual(legacy_issue.category_id, legacy_cat.id)
        self.assertEqual(legacy_issue.status, 'open')

        # Re-run forwards so DB remains in canonical state
        mig_module.forwards(apps, connection.schema_editor())

    def test_issue_list_has_no_n_plus_one_queries(self):
        for idx in range(6):
            issue = Issue.objects.create(
                title=f'Issue {idx}',
                description='Bulk check',
                category=self.pothole_cat,
                address='Sector 1',
                reported_by=self.citizen,
            )
            IssueSupport.objects.create(issue=issue, user=self.supporter)

        # Query count for list should stay constant/bounded (not scale per item)
        with self.assertNumQueries(4):
            res = self.client.get('/api/issues/')
            self.assertEqual(res.status_code, 200)

    def test_unverified_official_cannot_perform_official_actions(self):
        issue = Issue.objects.create(
            title='Drain overflow',
            description='Needs official action',
            category=self.pothole_cat,
            address='Sector 9',
            reported_by=self.citizen,
            status='reported',
        )

        # Unverified official is blocked from official transitions, patches, and dashboard endpoints
        self.client.force_authenticate(self.unverified_official)
        for target_status in ('assigned', 'resolved', 'reopened'):
            res = self.client.post(
                f'/api/issues/{issue.id}/update_status/',
                {'status': target_status},
                format='json',
            )
            self.assertEqual(res.status_code, 403)

        patch_res = self.client.patch(
            f'/api/issues/{issue.id}/',
            {'status': 'resolved'},
            format='json',
        )
        self.assertEqual(patch_res.status_code, 403)

        stats_res = self.client.get('/api/auth/officials/dashboard/stats/')
        self.assertEqual(stats_res.status_code, 403)

        # Verified official cannot assign an issue to an unverified official
        self.client.force_authenticate(self.official)
        bad_assign = self.client.post(
            f'/api/issues/{issue.id}/update_status/',
            {'status': 'assigned', 'assigned_to': self.unverified_official.id},
            format='json',
        )
        self.assertEqual(bad_assign.status_code, 400)

        # Verified official and admin can transition status
        ok_official = self.client.post(
            f'/api/issues/{issue.id}/update_status/',
            {'status': 'resolved', 'note': 'Fixed by verified official'},
            format='json',
        )
        self.assertEqual(ok_official.status_code, 200)

        self.client.force_authenticate(self.admin_user)
        ok_admin = self.client.post(
            f'/api/issues/{issue.id}/update_status/',
            {'status': 'reopened', 'note': 'Admin reopened for inspection'},
            format='json',
        )
        self.assertEqual(ok_admin.status_code, 200)

    def test_accuracy_m_stored_nullable_and_validated(self):
        self.client.force_authenticate(self.citizen)

        # GPS fix stores accuracy_m
        gps_res = self.client.post(
            '/api/issues/',
            {
                'title': 'GPS pothole',
                'description': 'Captured via high-accuracy GPS',
                'category': 'road_pothole',
                'latitude': 23.0225,
                'longitude': 72.5714,
                'accuracy_m': 12.5,
                'area': 'Navrangpura',
                'address': 'CG Road, Navrangpura',
            },
            format='json',
        )
        self.assertEqual(gps_res.status_code, 201, gps_res.content)
        self.assertEqual(gps_res.data['accuracy_m'], 12.5)
        self.assertEqual(gps_res.data['area'], 'Navrangpura')

        # Manual pin stores accuracy_m=None
        manual_res = self.client.post(
            '/api/issues/',
            {
                'title': 'Manual pin pothole',
                'description': 'Dropped manually on map',
                'category': 'road_pothole',
                'latitude': 23.0300,
                'longitude': 72.5800,
                'accuracy_m': None,
                'address': 'Ashram Road',
            },
            format='json',
        )
        self.assertEqual(manual_res.status_code, 201, manual_res.content)
        self.assertIsNone(manual_res.data['accuracy_m'])

        # Invalid accuracy values return 400
        for bad_accuracy in (-1.0, 150000.0, 'nan', 'inf'):
            bad_res = self.client.post(
                '/api/issues/',
                {
                    'title': 'Bad accuracy',
                    'description': 'Invalid accuracy',
                    'category': 'road_pothole',
                    'latitude': 23.0225,
                    'longitude': 72.5714,
                    'accuracy_m': bad_accuracy,
                    'address': 'CG Road',
                },
                format='json',
            )
            self.assertEqual(bad_res.status_code, 400)

        # Partial coordinate (latitude without longitude) returns 400
        partial_res = self.client.post(
            '/api/issues/',
            {
                'title': 'Partial coords',
                'description': 'Missing longitude',
                'category': 'road_pothole',
                'latitude': 23.0225,
                'address': 'CG Road',
            },
            format='json',
        )
        self.assertEqual(partial_res.status_code, 400)

        # GPS accuracy cannot be stored with null coordinates
        orphan_accuracy_res = self.client.post(
            '/api/issues/',
            {
                'title': 'Orphan accuracy',
                'description': 'Accuracy without coordinates',
                'category': 'road_pothole',
                'latitude': None,
                'longitude': None,
                'accuracy_m': 18.0,
                'address': 'CG Road',
            },
            format='json',
        )
        self.assertEqual(orphan_accuracy_res.status_code, 400)

    def test_zero_zero_normalized_and_single_axis_zero_preserved(self):
        self.client.force_authenticate(self.citizen)

        sentinel_res = self.client.post(
            '/api/issues/',
            {
                'title': 'Sentinel zero zero',
                'description': 'Legacy 0,0 payload should normalize to null',
                'category': 'road_pothole',
                'latitude': 0.0,
                'longitude': 0.0,
                'accuracy_m': 15.0,
                'address': 'Unknown',
            },
            format='json',
        )
        self.assertEqual(sentinel_res.status_code, 201, sentinel_res.content)
        self.assertIsNone(sentinel_res.data['latitude'])
        self.assertIsNone(sentinel_res.data['longitude'])
        self.assertIsNone(sentinel_res.data['accuracy_m'])
        self.assertIsNone(sentinel_res.data['coordinates'])

        equator_res = self.client.post(
            '/api/issues/',
            {
                'title': 'Equator point',
                'description': 'Valid latitude 0.0 with non-zero longitude',
                'category': 'road_pothole',
                'latitude': 0.0,
                'longitude': 72.5,
                'address': 'Equator Road',
            },
            format='json',
        )
        self.assertEqual(equator_res.status_code, 201, equator_res.content)
        self.assertEqual(
            equator_res.data['coordinates'],
            {'latitude': 0.0, 'longitude': 72.5},
        )

        meridian_res = self.client.post(
            '/api/issues/',
            {
                'title': 'Prime meridian point',
                'description': 'Valid longitude 0.0 with non-zero latitude',
                'category': 'road_pothole',
                'latitude': 23.2,
                'longitude': 0.0,
                'address': 'Meridian Avenue',
            },
            format='json',
        )
        self.assertEqual(meridian_res.status_code, 201, meridian_res.content)
        self.assertEqual(
            meridian_res.data['coordinates'],
            {'latitude': 23.2, 'longitude': 0.0},
        )

        nearby_eq = self.client.get(
            '/api/issues/nearby/?lat=0.0&lng=72.5&category=road_pothole&radius_m=500'
        )
        self.assertEqual(nearby_eq.status_code, 200)
        nearby_eq_items = (
            nearby_eq.data['results']
            if isinstance(nearby_eq.data, dict) and 'results' in nearby_eq.data
            else nearby_eq.data
        )
        self.assertEqual([item['title'] for item in nearby_eq_items], ['Equator point'])

        maps_res = self.client.get('/api/maps/data/?layers=issues')
        self.assertEqual(maps_res.status_code, 200)
        map_titles = {item['title'] for item in maps_res.data['issues']}
        self.assertIn('Equator point', map_titles)
        self.assertIn('Prime meridian point', map_titles)
        self.assertNotIn('Sentinel zero zero', map_titles)

    def test_null_and_legacy_zero_zero_excluded_from_nearby_and_maps(self):
        Issue.objects.create(
            title='No coords issue',
            description='Null coordinates',
            category=self.pothole_cat,
            reported_by=self.citizen,
            latitude=None,
            longitude=None,
        )
        legacy_zero = Issue.objects.create(
            title='Legacy zero-zero row',
            description='Legacy sentinel row in DB',
            category=self.pothole_cat,
            reported_by=self.citizen,
            latitude=0.0,
            longitude=0.0,
            accuracy_m=15.0,
        )
        self.assertIsNone(legacy_zero.coordinates)

        self.client.force_authenticate(self.citizen)
        detail_res = self.client.get(f'/api/issues/{legacy_zero.id}/')
        self.assertEqual(detail_res.status_code, 200)
        self.assertIsNone(detail_res.data['latitude'])
        self.assertIsNone(detail_res.data['longitude'])
        self.assertIsNone(detail_res.data['coordinates'])
        self.assertIsNone(detail_res.data['accuracy_m'])

        nearby_res = self.client.get(
            '/api/issues/nearby/?lat=0.0&lng=0.0&category=road_pothole&radius_m=5000'
        )
        self.assertEqual(nearby_res.status_code, 200)
        nearby_items = (
            nearby_res.data['results']
            if isinstance(nearby_res.data, dict) and 'results' in nearby_res.data
            else nearby_res.data
        )
        self.assertEqual(nearby_items, [])

        maps_res = self.client.get('/api/maps/data/?layers=issues')
        self.assertEqual(maps_res.status_code, 200)
        titles = {item['title'] for item in maps_res.data['issues']}
        self.assertNotIn('No coords issue', titles)
        self.assertNotIn('Legacy zero-zero row', titles)

    def test_map_search_matches_area_field(self):
        Issue.objects.create(
            title='Broken culvert',
            description='Waterlogging near crossing',
            category=self.pothole_cat,
            reported_by=self.citizen,
            latitude=23.0120,
            longitude=72.5620,
            area='Paldi',
            address='Street 4',
        )

        self.client.force_authenticate(self.citizen)
        maps_res = self.client.get('/api/maps/data/?layers=issues&search=Paldi')
        self.assertEqual(maps_res.status_code, 200)
        titles = [item['title'] for item in maps_res.data['issues']]
        self.assertEqual(titles, ['Broken culvert'])

import csv
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from ai.eval import run_full_evaluation
from ai.models import AIDecisionLog
from ai.providers import get_llm_provider
from ai.similarity import score_duplicate_candidates
from issues.models import Issue, IssueCategory, IssueSupport

User = get_user_model()


class PriorityPredictorTests(SimpleTestCase):
    def test_priority_seed_and_eval_csv_have_zero_text_overlap(self):
        from ai.priority import resolve_priority_seed_csv_path
        from ai.eval import resolve_priority_golden_eval_csv_path

        seed_path = resolve_priority_seed_csv_path()
        eval_path = resolve_priority_golden_eval_csv_path()
        self.assertIsNotNone(seed_path)
        self.assertIsNotNone(eval_path)
        self.assertTrue(Path(seed_path).exists())
        self.assertTrue(Path(eval_path).exists())

        with open(seed_path, encoding='utf-8') as f:
            seed_texts = {r['text'].strip().lower() for r in csv.DictReader(f)}
        with open(eval_path, encoding='utf-8') as f:
            eval_texts = {r['text'].strip().lower() for r in csv.DictReader(f)}
        self.assertEqual(seed_texts & eval_texts, set())

    def test_hybrid_priority_predictor_uses_text_cues_category_and_supporters(self):
        from ai.priority import get_priority_predictor

        predictor = get_priority_predictor()
        self.assertTrue(predictor.model_version.startswith('priority-hybrid'))

        critical_res = predictor.predict(
            text='Exposed live electrical wire sparking near school gate on wet road',
            category='streetlight',
            supporter_count=12,
        )
        self.assertEqual(critical_res['level'], 'critical')
        self.assertGreater(critical_res['confidence'], 0.5)
        self.assertTrue(len(critical_res['reasons']) >= 2)
        self.assertIn('probabilities', critical_res)

        low_res = predictor.predict(
            text='Faded white zebra crossing paint near quiet residential lane',
            category='road_pothole',
            supporter_count=0,
        )
        self.assertEqual(low_res['level'], 'low')

        # Support count escalation: same moderate issue with high backing escalates
        base_mod = predictor.predict(
            text='Single pothole near bus bay causing slow traffic',
            category='road_pothole',
            supporter_count=1,
        )
        backed_mod = predictor.predict(
            text='Single pothole near bus bay causing slow traffic',
            category='road_pothole',
            supporter_count=11,
        )
        order = {'low': 0, 'medium': 1, 'high': 2, 'critical': 3}
        self.assertGreater(order[backed_mod['level']], order[base_mod['level']])
        self.assertTrue(any('supporter' in r.lower() for r in backed_mod['reasons']))

    def test_priority_rules_fallback_works_without_sklearn(self):
        from ai.priority import PRIORITY_FALLBACK_VERSION, CivicPriorityPredictor

        fallback = CivicPriorityPredictor.__new__(CivicPriorityPredictor)
        fallback.model_version = PRIORITY_FALLBACK_VERSION
        fallback.pipeline = None
        fallback.feature_names = []

        res = fallback.predict(
            text='Open uncovered manhole causing cyclist injury near hospital',
            category='road_pothole',
            supporter_count=6,
        )
        self.assertEqual(res['model_version'], PRIORITY_FALLBACK_VERSION)
        self.assertIn(res['level'], ('high', 'critical'))
        self.assertTrue(len(res['reasons']) >= 1)


class SemanticDuplicateEnsembleTests(SimpleTestCase):
    def test_char_ngram_ensemble_catches_hinglish_spelling_variants_and_explains_reasons(self):
        candidates = [
            {
                'id': 'cand-1',
                'short_ref': 'Issue #cand-1',
                'title': 'Sargasan circle par bada gadda hai',
                'description': 'Barish mein paani bhara hai aur gadi fass rahi hai',
                'area': 'Sargasan Gandhinagar',
                'address': 'Sargasan Cross Road',
                'category': 'road_pothole',
                'category_label': 'Road & Pothole',
                'status': 'reported',
                'distance_m': 110.0,
                'supporter_count': 4,
            },
            {
                'id': 'cand-2',
                'short_ref': 'Issue #cand-2',
                'title': 'Sector 21 market mein kachro jama chhe',
                'description': 'Dustbin overflow thayu chhe badbu aave chhe',
                'area': 'Sector 21 Gandhinagar',
                'address': 'Sector 21 Market',
                'category': 'garbage',
                'category_label': 'Garbage',
                'status': 'reported',
                'distance_m': 180.0,
                'supporter_count': 2,
            },
        ]

        # Hinglish spelling variants: gaddha vs gadda, barish vs barish/baaris, pani vs paani
        matches = score_duplicate_candidates(
            query_text='Sargasan chauraha par bada gaddha aur pani bhara',
            candidates=candidates,
            predicted_category='road_pothole',
            top_k=3,
            min_score=0.08,
        )
        self.assertGreaterEqual(len(matches), 1)
        top = matches[0]
        self.assertEqual(top['id'], 'cand-1')
        self.assertIn('similarity_reasons', top)
        self.assertTrue(len(top['similarity_reasons']) >= 1)
        self.assertIn('word_similarity', top)
        self.assertIn('char_similarity', top)
        self.assertGreater(top['char_similarity'], 0.05)


class Phase2APIIntegrationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.citizen = User.objects.create_user(
            username='phase2citizen',
            email='phase2citizen@example.com',
            password='password123',
            first_name='Asha',
            last_name='Patel',
            role='citizen',
        )
        self.other_citizen = User.objects.create_user(
            username='othercitizen',
            email='othercitizen@example.com',
            password='password123',
            first_name='Ravi',
            last_name='Shah',
            role='citizen',
        )
        self.official = User.objects.create_user(
            username='phase2official',
            email='phase2official@example.com',
            password='password123',
            first_name='Meera',
            last_name='Desai',
            role='official',
            is_verified=True,
            department_name='GMC Solid Waste Management',
        )
        self.road_cat = IssueCategory.objects.get(slug='road_pothole')
        self.garbage_cat = IssueCategory.objects.get(slug='garbage')
        self.water_cat = IssueCategory.objects.get(slug='water_drainage')

    def test_suggest_report_includes_priority_and_duplicate_reasons_and_human_confirmation(self):
        existing = Issue.objects.create(
            title='Sargasan circle par bada gadda hai',
            description='Pani bhara hone se gaadi skid hoti hai',
            category=self.road_cat,
            status='reported',
            latitude=23.1950,
            longitude=72.6200,
            area='Sargasan Gandhinagar',
            reported_by=self.citizen,
        )
        self.client.force_authenticate(self.citizen)
        res = self.client.post(
            '/api/ai/suggest-report/',
            {
                'title': 'Sargasan circle par gaddha aur pani',
                'description': 'Exposed open manhole and deep gaddha causing accidents',
                'area': 'Sargasan Gandhinagar',
                'latitude': 23.1954,
                'longitude': 72.6203,
            },
            format='json',
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data['human_confirmation_required'])
        self.assertIn('priority', res.data)
        self.assertIn(res.data['priority']['level'], ('high', 'critical'))
        self.assertTrue(len(res.data['priority']['reasons']) >= 1)
        self.assertTrue(res.data['priority']['human_override_allowed'])

        self.assertTrue(len(res.data['duplicates']) >= 1)
        self.assertEqual(res.data['duplicates'][0]['id'], str(existing.id))
        self.assertTrue(len(res.data['duplicates'][0]['similarity_reasons']) >= 1)

        log = AIDecisionLog.objects.get(id=res.data['decision_log_id'])
        self.assertIn('priority', log.output_summary)

    def test_priority_hint_and_citizen_or_official_override(self):
        issue = Issue.objects.create(
            title='Overflowing garbage dump near school gate',
            description='Rotten medical waste and toxic smoke near children gate',
            category=self.garbage_cat,
            priority='low',
            status='reported',
            area='Sector 21 Gandhinagar',
            reported_by=self.citizen,
        )
        IssueSupport.objects.create(issue=issue, user=self.citizen)
        IssueSupport.objects.create(issue=issue, user=self.other_citizen)

        self.client.force_authenticate(self.citizen)
        hint_res = self.client.get(f'/api/ai/issues/{issue.id}/priority-hint/')
        self.assertEqual(hint_res.status_code, 200)
        self.assertEqual(hint_res.data['current_priority'], 'low')
        self.assertIn(hint_res.data['prediction']['level'], ('high', 'critical'))
        self.assertTrue(hint_res.data['overridden_from_ai'])

        # Reporter (citizen) can override priority via PATCH without changing status
        patch_res = self.client.patch(
            f'/api/issues/{issue.id}/',
            {'priority': 'high'},
            format='json',
        )
        self.assertEqual(patch_res.status_code, 200)
        issue.refresh_from_db()
        self.assertEqual(issue.priority, 'high')

        # Unrelated citizen cannot override someone else's issue priority
        self.client.force_authenticate(self.other_citizen)
        forbidden_res = self.client.patch(
            f'/api/issues/{issue.id}/',
            {'priority': 'low'},
            format='json',
        )
        self.assertEqual(forbidden_res.status_code, 403)

        # Verified official can override priority
        self.client.force_authenticate(self.official)
        official_patch = self.client.patch(
            f'/api/issues/{issue.id}/',
            {'priority': 'critical'},
            format='json',
        )
        self.assertEqual(official_patch.status_code, 200)
        issue.refresh_from_db()
        self.assertEqual(issue.priority, 'critical')

    def test_escalation_draft_generator_multilingual_and_never_invents_officer_or_token(self):
        issue = Issue.objects.create(
            title='Overflowing garbage bin near Sector 21 market',
            description='Waste piled up for 4 days outside market',
            category=self.garbage_cat,
            priority='high',
            status='reported',
            area='Sector 21 Gandhinagar',
            address='Near Sector 21 Bus Stand',
            sla_due_at=timezone.now() - timedelta(days=2),
            reported_by=self.citizen,
            official_token='',
            assigned_to=None,
        )
        IssueSupport.objects.create(issue=issue, user=self.citizen)
        IssueSupport.objects.create(issue=issue, user=self.other_citizen)

        # Anonymous blocked
        anon_res = self.client.post(f'/api/ai/issues/{issue.id}/escalation-draft/', {'language': 'en'}, format='json')
        self.assertEqual(anon_res.status_code, 401)

        self.client.force_authenticate(self.citizen)
        for lang, expected_phrase, expected_manual in (
            ('en', 'Gandhinagar Municipal Corporation', 'manual'),
            ('hi', 'गांधीनगर', 'स्वयं'),
            ('gu', 'ગાંધીનગર', 'જાતે'),
        ):
            res = self.client.post(
                f'/api/ai/issues/{issue.id}/escalation-draft/',
                {'language': lang},
                format='json',
            )
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.data['language'], lang)
            self.assertIn(f'Issue #{str(issue.id)[:8]}', res.data['body'])
            self.assertIn('2', res.data['body'])  # real supporter count
            self.assertIn(expected_phrase, res.data['body'])
            self.assertIsNone(res.data['facts_used']['official_token'])
            self.assertIsNone(res.data['facts_used']['assigned_to'])
            self.assertNotIn('Token #', res.data['body'])
            self.assertNotIn('Officer Sharma', res.data['body'])
            self.assertIn(expected_manual, res.data['disclaimer'].lower())

        # Invalid language returns 400
        bad_res = self.client.post(
            f'/api/ai/issues/{issue.id}/escalation-draft/',
            {'language': 'fr'},
            format='json',
        )
        self.assertEqual(bad_res.status_code, 400)

    def test_ai_insights_api_empty_state_and_real_db_aggregations(self):
        # Anonymous rejected
        self.assertEqual(self.client.get('/api/ai/insights/').status_code, 401)

        self.client.force_authenticate(self.citizen)
        empty_res = self.client.get('/api/ai/insights/')
        self.assertEqual(empty_res.status_code, 200)
        self.assertFalse(empty_res.data['has_data'])
        self.assertEqual(empty_res.data['summary']['total_issues'], 0)
        self.assertEqual(empty_res.data['locality_hotspots'], [])
        self.assertEqual(empty_res.data['sla_breach_risk']['at_risk_issues'], [])
        self.assertTrue(bool(empty_res.data['empty_state_message']))

        # Populate real DB issues
        breached_issue = Issue.objects.create(
            title='Blocked sewer in Navrangpura',
            description='Sewer overflowing',
            category=self.water_cat,
            priority='high',
            status='reported',
            area='Navrangpura',
            sla_due_at=timezone.now() - timedelta(hours=10),
            reported_by=self.citizen,
        )
        at_risk_issue = Issue.objects.create(
            title='Garbage pile in Navrangpura',
            description='Uncollected bin',
            category=self.garbage_cat,
            priority='medium',
            status='assigned',
            area='Navrangpura',
            sla_due_at=timezone.now() + timedelta(hours=8),
            reported_by=self.citizen,
        )
        IssueSupport.objects.create(issue=breached_issue, user=self.citizen)
        IssueSupport.objects.create(issue=breached_issue, user=self.other_citizen)

        cache.clear()  # results are reused for a minute
        full_res = self.client.get('/api/ai/insights/')
        self.assertEqual(full_res.status_code, 200)
        self.assertTrue(full_res.data['has_data'])
        self.assertEqual(full_res.data['summary']['total_issues'], 2)
        self.assertEqual(full_res.data['summary']['breached_sla_count'], 1)
        self.assertEqual(full_res.data['summary']['at_risk_sla_count'], 1)
        self.assertEqual(full_res.data['locality_hotspots'][0]['locality'], 'Navrangpura')
        self.assertEqual(full_res.data['locality_hotspots'][0]['open_count'], 2)
        self.assertEqual(
            full_res.data['sla_breach_risk']['at_risk_issues'][0]['id'],
            str(breached_issue.id),
        )
        self.assertEqual(
            full_res.data['sla_breach_risk']['at_risk_issues'][0]['risk_level'],
            'breached',
        )
        self.assertEqual(
            full_res.data['sla_breach_risk']['at_risk_issues'][1]['id'],
            str(at_risk_issue.id),
        )
        self.assertEqual(
            full_res.data['sla_breach_risk']['at_risk_issues'][1]['risk_level'],
            'high_risk',
        )

    def test_evaluation_report_includes_category_and_priority_metrics_and_llm_stays_off(self):
        with patch.dict('os.environ', {'AI_EXTERNAL_LLM_ENABLED': 'false'}):
            provider = get_llm_provider()
            self.assertFalse(provider.complete(system_prompt='s', user_prompt='u').used_external)

        results = run_full_evaluation()
        self.assertIn('classification', results)
        self.assertIn('priority', results)
        self.assertIn('per_priority', results['priority'])
        self.assertIn('confusion_matrix', results['priority'])
        self.assertGreaterEqual(results['priority']['accuracy'], 0.80)
        self.assertEqual(results['duplicates']['precision_at_3'], 1.0)
        self.assertGreaterEqual(results['duplicates']['cases'], 6)

import io
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase
from PIL import Image, ImageDraw
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from ai.classifier import CivicCategoryClassifier, FALLBACK_MODEL_VERSION, get_classifier, resolve_seed_csv_path
from ai.decision_log import hash_input_payload
from ai.eval import run_full_evaluation
from ai.language import detect_language, suggest_clean_text
from ai.models import AIDecisionLog
from ai.photo_quality import analyze_photo_quality, strip_exif_from_image_file
from ai.providers import get_llm_provider
from ai.routing import suggest_routing
from chatbot.models import ChatSession
from issues.constants import SLA_DAYS_BY_CATEGORY
from issues.models import Issue, IssueCategory, IssueSupport

User = get_user_model()


def _make_jpeg_bytes(*, width=640, height=480, color=(130, 130, 130), sharp=False, with_exif=False):
    img = Image.new('RGB', (width, height), color=color)
    if sharp:
        draw = ImageDraw.Draw(img)
        for x in range(0, width, 24):
            draw.line([(x, 0), (x, height)], fill=(255, 255, 255), width=3)
        for y in range(0, height, 24):
            draw.line([(0, y), (width, y)], fill=(15, 15, 15), width=3)

    buf = io.BytesIO()
    if with_exif:
        exif = Image.Exif()
        exif[0x010F] = 'TestPhoneMaker'  # Make tag
        exif[0x0110] = 'TestModelX'      # Model tag
        img.save(buf, format='JPEG', exif=exif.tobytes(), quality=90)
    else:
        img.save(buf, format='JPEG', quality=90)
    return buf.getvalue()


class AIClassifierAndLanguageTests(SimpleTestCase):
    def test_multilingual_predictions_and_hindi_garbage_and_pothole(self):
        clf = get_classifier()
        self.assertEqual(clf.model_version, 'tfidf-logreg-v1.0')

        hi_garbage = clf.predict('मोहल्ले में कचरा और कूड़ादान भरा पड़ा है, बदबू आ रही है')
        self.assertEqual(hi_garbage['category'], 'garbage')
        self.assertGreater(hi_garbage['confidence'], 0.45)

        pothole = clf.predict('Deep pothole near bus stop causing two-wheeler skids')
        self.assertEqual(pothole['category'], 'road_pothole')
        self.assertTrue(len(pothole['reasons']) >= 1)

        gu_water = clf.predict('ગટર ઉભરાઈ રહી છે અને રસ્તા પર પાણી ભરાયું છે')
        self.assertEqual(gu_water['category'], 'water_drainage')

        hinglish_light = clf.predict('Main road par streetlight band hai aur andhera hai')
        self.assertEqual(hinglish_light['category'], 'streetlight')

    def test_rules_fallback_when_sklearn_pipeline_missing(self):
        clf = CivicCategoryClassifier.__new__(CivicCategoryClassifier)
        clf.model_version = FALLBACK_MODEL_VERSION
        clf.pipeline = None
        clf.feature_names = []

        res = clf.predict('Overflowing garbage bin beside market')
        self.assertEqual(res['category'], 'garbage')
        self.assertEqual(res['model_version'], FALLBACK_MODEL_VERSION)
        self.assertLessEqual(res['confidence'], 0.85)

    def test_language_detection_and_conservative_cleanup(self):
        self.assertEqual(detect_language('मोहल्ले में कचरा पड़ा है'), 'hi')
        self.assertEqual(detect_language('રસ્તા પર મોટો ખાડો છે'), 'gu')
        self.assertEqual(detect_language('Main road par bada gadda hai'), 'hinglish')
        self.assertEqual(detect_language('Broken streetlight pole outside school gate'), 'en')

        cleaned = suggest_clean_text(title='', description='deep   pothole   outside   gate.  causes skids')
        self.assertEqual(cleaned['suggested_title'], 'Deep Pothole Outside Gate')
        self.assertNotIn('Municipal', cleaned['suggested_title'])


class AIPhotoRoutingAndProviderTests(SimpleTestCase):
    def test_photo_quality_warns_without_blocking_blurry_dark_lowres(self):
        blurry_dark = SimpleUploadedFile(
            'blur_dark.jpg',
            _make_jpeg_bytes(width=180, height=160, color=(12, 12, 12), sharp=False),
            content_type='image/jpeg',
        )
        res = analyze_photo_quality(blurry_dark)
        self.assertTrue(res['checked'])
        self.assertTrue(res['valid_file'])
        codes = {w['code'] for w in res['warnings']}
        self.assertIn('blurry', codes)
        self.assertIn('too_dark', codes)
        self.assertIn('low_resolution', codes)

        good = SimpleUploadedFile(
            'good.jpg',
            _make_jpeg_bytes(width=640, height=480, color=(140, 140, 140), sharp=True),
            content_type='image/jpeg',
        )
        good_res = analyze_photo_quality(good)
        self.assertTrue(good_res['valid_file'])
        self.assertEqual(good_res['warnings'], [])

    def test_exif_is_stripped_cleanly(self):
        raw_bytes = _make_jpeg_bytes(width=320, height=320, sharp=True, with_exif=True)
        with Image.open(io.BytesIO(raw_bytes)) as before_img:
            self.assertIn(0x010F, before_img.getexif().keys())

        uploaded = SimpleUploadedFile('camera.jpg', raw_bytes, content_type='image/jpeg')
        stripped = strip_exif_from_image_file(uploaded)
        stripped.seek(0)
        with Image.open(stripped) as after_img:
            self.assertEqual(len(after_img.getexif()), 0)

    def test_exif_strip_fails_closed_on_write_error(self):
        raw_bytes = _make_jpeg_bytes(width=320, height=320, sharp=True, with_exif=True)
        uploaded = SimpleUploadedFile('camera.jpg', raw_bytes, content_type='image/jpeg')
        with patch.object(Image.Image, 'save', side_effect=OSError('disk write failure')):
            with self.assertRaises(ValidationError):
                strip_exif_from_image_file(uploaded)

    def test_decompression_bomb_rejected_cleanly_without_500(self):
        png_bytes = _make_jpeg_bytes(width=120, height=120)
        bomb_file = SimpleUploadedFile('bomb.jpg', png_bytes, content_type='image/jpeg')
        with patch('ai.photo_quality.SAFE_MAX_IMAGE_PIXELS', 100):
            res = analyze_photo_quality(bomb_file)
            self.assertFalse(res['valid_file'])
            self.assertEqual(res['warnings'][0]['code'], 'dimensions_too_large')
            with self.assertRaises(ValidationError):
                strip_exif_from_image_file(bomb_file)

    def test_seed_csv_lives_inside_backend_ai_data_and_warmup_enforces_ml(self):
        seed_path = resolve_seed_csv_path()
        self.assertIsNotNone(seed_path)
        self.assertIn('ai', seed_path.parts)
        self.assertIn('data', seed_path.parts)
        self.assertTrue(seed_path.exists())

        fallback_clf = CivicCategoryClassifier.__new__(CivicCategoryClassifier)
        fallback_clf.model_version = FALLBACK_MODEL_VERSION
        fallback_clf.pipeline = None
        fallback_clf.feature_names = []
        with patch('ai.management.commands.evaluate_ai.get_classifier', return_value=fallback_clf):
            with self.assertRaises(CommandError):
                call_command('evaluate_ai', '--warmup-only')

    def test_routing_deterministic_gmc_amc_and_honest_null(self):
        gmc = suggest_routing(category='garbage', area='Sector 21 Gandhinagar')
        self.assertTrue(gmc['matched'])
        self.assertEqual(gmc['city'], 'Gandhinagar')
        self.assertIn('GMC', gmc['authority'])
        self.assertIsNotNone(gmc['source'])
        self.assertIsNotNone(gmc['checked_date'])

        amc = suggest_routing(category='road_pothole', area='Navrangpura', address='Ahmedabad')
        self.assertTrue(amc['matched'])
        self.assertEqual(amc['city'], 'Ahmedabad')
        self.assertIn('AMC', amc['authority'])

        unknown = suggest_routing(category='garbage', area='Indiranagar Bengaluru')
        self.assertFalse(unknown['matched'])
        self.assertIsNone(unknown['authority'])
        self.assertIsNone(unknown['department'])

    def test_llm_provider_defaults_disabled_with_zero_cost(self):
        with patch.dict('os.environ', {'AI_EXTERNAL_LLM_ENABLED': 'false'}):
            provider = get_llm_provider()
            res = provider.complete(system_prompt='sys', user_prompt='hello')
            self.assertFalse(res.used_external)
            self.assertEqual(res.estimated_cost_usd, 0.0)


class AIEndToEndIntegrationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='aicitizen',
            email='aicitizen@example.com',
            password='password123',
            first_name='Asha',
            last_name='Patel',
            role='citizen',
        )
        self.road_cat = IssueCategory.objects.get(slug='road_pothole')
        self.garbage_cat = IssueCategory.objects.get(slug='garbage')

    def test_suggest_report_validates_inputs_detects_duplicates_and_logs(self):
        # Guests may report, so they get suggestions too; nothing ties the log to them.
        anon_res = self.client.post('/api/ai/suggest-report/', {'title': 'Pothole'}, format='json')
        self.assertEqual(anon_res.status_code, 200)
        self.assertIsNone(AIDecisionLog.objects.get().user)

        self.client.force_authenticate(self.user)

        bad_res = self.client.post('/api/ai/suggest-report/', {'latitude': 23.2}, format='json')
        self.assertEqual(bad_res.status_code, 400)

        existing = Issue.objects.create(
            title='Deep pothole outside Sargasan cross road',
            description='Two wheelers skid on asphalt crater',
            category=self.road_cat,
            status='reported',
            latitude=23.1950,
            longitude=72.6200,
            area='Sargasan Gandhinagar',
            reported_by=self.user,
        )
        IssueSupport.objects.create(issue=existing, user=self.user)

        blurry = SimpleUploadedFile(
            'photo.jpg',
            _make_jpeg_bytes(width=180, height=180, color=(20, 20, 20), sharp=False, with_exif=True),
            content_type='image/jpeg',
        )
        res = self.client.post(
            '/api/ai/suggest-report/',
            {
                'title': 'Pothole outside Sargasan circle',
                'description': 'Asphalt crater slowing traffic at cross road',
                'area': 'Sargasan Gandhinagar',
                'latitude': 23.1955,
                'longitude': 72.6204,
                'photo': blurry,
            },
            format='multipart',
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['category']['slug'], 'road_pothole')
        self.assertTrue(len(res.data['duplicates']) >= 1)
        self.assertEqual(res.data['duplicates'][0]['id'], str(existing.id))
        self.assertEqual(res.data['duplicates'][0]['supporter_count'], 1)
        self.assertTrue(len(res.data['photo_quality']['warnings']) >= 1)
        self.assertEqual(res.data['routing']['city'], 'Gandhinagar')

        log_id = res.data['decision_log_id']
        log = AIDecisionLog.objects.get(id=log_id)
        self.assertNotIn('Sargasan', str(log.output_summary))
        expected_hash = hash_input_payload(
            'Pothole outside Sargasan circle',
            'Asphalt crater slowing traffic at cross road',
            'Sargasan Gandhinagar',
            '',
            23.1955,
            72.6204,
            blurry.size,
        )
        self.assertEqual(log.input_hash, expected_hash)
        self.assertIsNone(log.accepted)

        fb = self.client.post(f'/api/ai/decisions/{log_id}/feedback/', {'accepted': True}, format='json')
        self.assertEqual(fb.status_code, 200)
        log.refresh_from_db()
        self.assertTrue(log.accepted)

        # Cross-lingual check: Hindi garbage draft within 250m of an English garbage issue
        en_garbage = Issue.objects.create(
            title='Overflowing garbage bin near Kudasan market',
            description='Uncollected waste piling beside market gate',
            category=self.garbage_cat,
            status='reported',
            latitude=23.1800,
            longitude=72.6300,
            area='Kudasan Gandhinagar',
            reported_by=self.user,
        )
        cross_res = self.client.post(
            '/api/ai/suggest-report/',
            {
                'description': 'मोहल्ले में कचरा और कूड़ादान भरा पड़ा है बदबू आ रही है',
                'area': 'Kudasan Gandhinagar',
                'latitude': 23.1804,
                'longitude': 72.6304,
            },
            format='json',
        )
        self.assertEqual(cross_res.status_code, 200)
        self.assertEqual(cross_res.data['category']['slug'], 'garbage')
        self.assertTrue(any(d['id'] == str(en_garbage.id) for d in cross_res.data['duplicates']))

    def test_grounded_assistant_answers_my_issues_and_sla_from_real_db(self):
        Issue.objects.create(
            title='Overflowing garbage bin near Kudasan',
            description='Waste piled up outside gate',
            category=self.garbage_cat,
            status='reported',
            area='Kudasan Gandhinagar',
            reported_by=self.user,
        )
        self.client.force_authenticate(self.user)
        session = ChatSession.objects.create(user=self.user, session_id='grounded-chat-1')

        my_res = self.client.post(
            '/api/chatbot/message/send/',
            {'session_id': session.session_id, 'message': 'Show my issues status'},
            format='json',
        )
        self.assertEqual(my_res.status_code, 200)
        reply_text = my_res.data['bot_response']['message']
        self.assertIn('reported 1 issue', reply_text.lower())
        self.assertIn('reported: 1', reply_text.lower())
        self.assertIsNone(my_res.data['bot_response']['confidence'])

        # A new chat, so the question is about repairs in general.
        session = ChatSession.objects.create(user=self.user, session_id='grounded-chat-2')
        sla_res = self.client.post(
            '/api/chatbot/message/send/',
            {'session_id': session.session_id, 'message': 'What are the SLA days?'},
            format='json',
        )
        self.assertEqual(sla_res.status_code, 200)
        sla_text = sla_res.data['bot_response']['message']
        self.assertIn(f"{SLA_DAYS_BY_CATEGORY['garbage']} days", sla_text)
        self.assertIn(f"{SLA_DAYS_BY_CATEGORY['road_pothole']} days", sla_text)
        self.assertNotIn('48 hours', sla_text.lower())
        self.assertNotIn('points', sla_text.lower())

        hi_res = self.client.post(
            '/api/chatbot/message/send/',
            {'session_id': session.session_id, 'message': 'मेरी शिकायत का स्टेटस बताएं'},
            format='json',
        )
        self.assertEqual(hi_res.status_code, 200)
        self.assertEqual(hi_res.data['bot_response']['intent'], 'my_issues')

        # Coordinate validation on chatbot send_message
        bad_lat = self.client.post(
            '/api/chatbot/message/send/',
            {'session_id': session.session_id, 'message': 'nearby issues', 'latitude': 999, 'longitude': 72.6},
            format='json',
        )
        self.assertEqual(bad_lat.status_code, 400)
        partial_lat = self.client.post(
            '/api/chatbot/message/send/',
            {'session_id': session.session_id, 'message': 'nearby issues', 'latitude': 23.2},
            format='json',
        )
        self.assertEqual(partial_lat.status_code, 400)

    def test_chat_session_prevents_personal_data_leak_across_users_and_anon(self):
        Issue.objects.create(
            title='Secret personal issue title',
            description='Private report detail',
            category=self.road_cat,
            status='reported',
            reported_by=self.user,
        )
        victim_session = ChatSession.objects.create(user=self.user, session_id='victim-priv-session')

        anon_client = APIClient()
        send_anon = anon_client.post(
            '/api/chatbot/message/send/',
            {'session_id': victim_session.session_id, 'message': 'Show my issues status'},
            format='json',
        )
        self.assertEqual(send_anon.status_code, 403)
        hist_anon = anon_client.get(f'/api/chatbot/session/{victim_session.session_id}/history/')
        self.assertEqual(hist_anon.status_code, 403)

        other = User.objects.create_user(
            username='otherchat',
            email='otherchat@example.com',
            password='password123',
            first_name='Other',
            last_name='User',
            role='citizen',
        )
        other_client = APIClient()
        other_client.force_authenticate(other)
        send_other = other_client.post(
            '/api/chatbot/message/send/',
            {'session_id': victim_session.session_id, 'message': 'Show my issues status'},
            format='json',
        )
        self.assertEqual(send_other.status_code, 403)

        guest_session = ChatSession.objects.create(user=None, session_id='guest-priv-session')
        guest_res = anon_client.post(
            '/api/chatbot/message/send/',
            {'session_id': guest_session.session_id, 'message': 'Show my issues status'},
            format='json',
        )
        self.assertEqual(guest_res.status_code, 200)
        self.assertIn('sign in', guest_res.data['bot_response']['message'].lower())

    def test_decompression_bomb_returns_400_on_ai_and_issues_endpoints(self):
        self.client.force_authenticate(self.user)
        tiny_jpg = SimpleUploadedFile('bomb.jpg', _make_jpeg_bytes(width=100, height=100), content_type='image/jpeg')
        with patch('ai.photo_quality.SAFE_MAX_IMAGE_PIXELS', 50):
            ai_res = self.client.post(
                '/api/ai/suggest-report/',
                {'description': 'Pothole on main road', 'photo': tiny_jpg},
                format='multipart',
            )
            self.assertEqual(ai_res.status_code, 400)

            tiny_jpg.seek(0)
            issue_res = self.client.post(
                '/api/issues/',
                {
                    'title': 'Pothole test',
                    'description': 'Road pothole test',
                    'category': 'road_pothole',
                    'before_photo': tiny_jpg,
                },
                format='multipart',
            )
            self.assertEqual(issue_res.status_code, 400)

    def test_evaluation_suite_reproduces_metrics(self):
        results = run_full_evaluation()
        self.assertGreaterEqual(results['seed_count'], 240)
        self.assertGreaterEqual(results['eval_count'], 120)
        self.assertGreaterEqual(results['classification']['accuracy'], 0.85)
        self.assertEqual(results['duplicates']['precision_at_3'], 1.0)

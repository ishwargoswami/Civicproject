import importlib

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from accounts.gamification_models import UserCivicProfile
from chatbot.ai_engine import CivicChatbotAI
from chatbot.models import ChatMessage, ChatSession

User = get_user_model()


class ChatbotCopyTests(SimpleTestCase):
    def setUp(self):
        self.ai = CivicChatbotAI()

    def test_system_context_and_fallbacks_exclude_killed_claims(self):
        forbidden = [
            '48 hours',
            '10 points',
            '20 points',
            '15 points',
            '50 points',
            'civic levels',
            'community credits',
            '/dashboard/events',
            '/dashboard/forum',
            '/dashboard/transparency',
            'leaderboard',
        ]
        context = self.ai.get_system_context({'name': 'Asha', 'role': 'citizen'}).lower()
        for phrase in forbidden:
            self.assertNotIn(phrase, context)

        for intent in ('general', 'report_issue', 'track_issue', 'account'):
            text = self.ai._generate_fallback_response('help', intent).lower()
            for phrase in forbidden:
                self.assertNotIn(phrase, text)

        quick_urls = [
            item.get('url', '')
            for item in self.ai.get_quick_replies('general')
        ]
        self.assertIn('/dashboard/issues/new', quick_urls)
        self.assertNotIn('/dashboard/events', quick_urls)
        self.assertNotIn('/dashboard/forum', quick_urls)
        self.assertNotIn('/dashboard/transparency', quick_urls)


class ChatbotApiNoGamificationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.citizen = User.objects.create_user(
            username='chatcitizen',
            email='chatcitizen@example.com',
            password='test-pass-123',
            first_name='Asha',
            last_name='Patel',
            role='citizen',
        )
        self.civic_profile = UserCivicProfile.objects.create(
            user=self.citizen,
            total_points=42,
            community_credits=10,
        )
        self.client.force_authenticate(self.citizen)

    def test_chatbot_session_and_message_do_not_expose_or_award_points(self):
        start_res = self.client.post('/api/chatbot/session/start/', {}, format='json')
        self.assertEqual(start_res.status_code, 200)
        session_id = start_res.data['session_id']

        session = ChatSession.objects.get(session_id=session_id)
        for key in ('points', 'level', 'level_name', 'credits'):
            self.assertNotIn(key, session.user_metadata)
        self.assertNotIn('points', str(start_res.data).lower())
        self.assertNotIn('level', str(start_res.data).lower())

        msg_res = self.client.post(
            '/api/chatbot/message/send/',
            {'session_id': session_id, 'message': 'How do I report an issue?'},
            format='json',
        )
        self.assertEqual(msg_res.status_code, 200)
        self.civic_profile.refresh_from_db()
        self.assertEqual(self.civic_profile.total_points, 42)

    def test_chat_history_and_migration_filter_legacy_claims(self):
        session = ChatSession.objects.create(
            user=self.citizen,
            session_id='legacy-filter-session',
            user_metadata={'name': 'Asha', 'role': 'citizen'},
        )
        ChatMessage.objects.create(
            session=session,
            sender='bot',
            message='Report issues in 48 hours and earn 10 points on civic levels!',
        )
        ChatMessage.objects.create(
            session=session,
            sender='bot',
            message='Upload a photo and drop a pin so neighbours can support it.',
        )

        history_res = self.client.get('/api/chatbot/session/legacy-filter-session/history/')
        self.assertEqual(history_res.status_code, 200)
        messages = history_res.data['messages']
        self.assertEqual(len(messages), 1)
        self.assertIn('drop a pin', messages[0]['message'])

        mig_module = importlib.import_module(
            'chatbot.migrations.0002_prune_legacy_claim_messages'
        )
        mig_module.prune_legacy_claim_messages(apps, connection.schema_editor())
        remaining = list(
            ChatMessage.objects.filter(session=session).values_list('message', flat=True)
        )
        self.assertEqual(len(remaining), 1)
        self.assertNotIn('48 hours', remaining[0])
        self.assertNotIn('points', remaining[0])

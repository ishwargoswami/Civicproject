import importlib

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from rest_framework.test import APIClient

from chatbot.models import ChatMessage, ChatSession

User = get_user_model()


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
        self.client.force_authenticate(self.citizen)

    def test_chatbot_session_and_message_do_not_mention_points(self):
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
        self.assertNotIn('points', str(msg_res.data).lower())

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

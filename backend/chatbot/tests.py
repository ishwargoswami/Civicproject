from django.test import SimpleTestCase

from chatbot.ai_engine import CivicChatbotAI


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
